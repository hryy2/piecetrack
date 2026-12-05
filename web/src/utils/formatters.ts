import { CurrencyConfig, DateFormat, PeriodConfig, RateEntry, RecognitionRow, WorkerProfile } from '../types';

/**
 * Format monetary values strictly according to active currency configuration.
 */
export function formatCurrency(amount: number | undefined | null, config: CurrencyConfig): string {
  const safeAmount = typeof amount === 'number' && !isNaN(amount) ? amount : 0;

  const fixed = safeAmount.toLocaleString('en-US', {
    minimumFractionDigits: config.decimals,
    maximumFractionDigits: config.decimals,
  });

  return `${config.symbol}${fixed}`;
}

/**
 * Format dates according to active workshop configuration: DD/MM, MM/DD, or YYYY-MM-DD.
 */
export function formatDate(dateString: string | undefined | null, format: DateFormat): string {
  if (!dateString) return '—';

  const parts = dateString.split(/[-/T]/);
  if (parts.length < 3) return dateString;

  const [year, month, day] = parts;
  const padDay = day.padStart(2, '0');
  const padMonth = month.padStart(2, '0');

  switch (format) {
    case 'DD/MM':
      return `${padDay}/${padMonth}`;
    case 'MM/DD':
      return `${padMonth}/${padDay}`;
    case 'YYYY-MM-DD':
      return `${year}-${padMonth}-${padDay}`;
    default:
      return `${padDay}/${padMonth}`;
  }
}

/**
 * Generate period title dynamically based on cadence
 */
export function getPeriodTitle(config: PeriodConfig): string {
  if (config.customTitle && config.cadence === 'custom') {
    return config.customTitle;
  }

  switch (config.cadence) {
    case 'monthly':
      return `${config.monthName} payout`;
    case 'weekly':
      return `Week of ${formatShortDate(config.startDate)}`;
    case 'fortnightly':
      return `${formatShortDate(config.startDate)} – ${formatShortDate(config.endDate)}`;
    case 'custom':
      return `${formatShortDate(config.startDate)} – ${formatShortDate(config.endDate)}`;
  }
}

function formatShortDate(isoDate: string): string {
  if (!isoDate) return '';
  const d = new Date(isoDate);
  if (isNaN(d.getTime())) return isoDate;
  const day = d.getDate();
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return `${day} ${months[d.getMonth()]}`;
}

/**
 * Default model confidence threshold: 0.80 (80%).
 */
export const DEFAULT_CONFIDENCE_THRESHOLD = 0.80;

export function isLowConfidence(
  confidence: number | undefined,
  threshold: number = DEFAULT_CONFIDENCE_THRESHOLD
): boolean {
  if (typeof confidence !== 'number') return false;
  return confidence < threshold;
}

/**
 * 这一格要不要人看 —— 两个来源,**哪个说要就是要**。
 *
 * 1. 界面自己的置信度阈值
 * 2. 服务端随每一行返回的 `reviewFields`
 *
 * 之前只看第一条,服务端的判断在 client.ts 里定义了类型却没人用过。
 * 于是出现了这种事:颜色账上月份那一列,厂里只在最上面写一次,下面空着。
 * 空格子的置信度是 **1.0** —— 「我确定这格是空的」,这句本身没说错 ——
 * 可整行因此没有日期。服务端把它标成 needsReview,界面按置信度一算
 * 1.0 > 阈值,把它显示成一行干净的、不用核的记录。
 *
 * 少报比多报危险得多:多标一行,人多看一眼;少标一行,错的工钱直接发出去。
 */
export function fieldNeedsReview(
  row: RecognitionRow,
  key: string,
  threshold?: number
): boolean {
  const served = row as RecognitionRow & { reviewFields?: string[] };
  // 人已经改过这一格了,就不必再催人看第二遍。
  if (row.fields[key]?.isEdited) return false;
  if (served.reviewFields?.includes(key)) return true;
  return isLowConfidence(row.fields[key]?.confidence, threshold);
}

/**
 * 整行要不要人看,一句话:**任何一格要人看,这行定不了价,或者这行被判成作废。**
 *
 * 作废的行原来是**不用核**的 —— 判成作废就不发钱,直接跳过。那是把一个
 * 必然会出错的判断做成了静默的:划线是手画的,歪、淡、有时只划半行,
 * 检测误判一行,就是有人干了活、悄悄少拿一笔。
 * 现在误判的代价是「多看一眼」,不是「少发一笔工钱」。
 */
export function rowNeedsReview(row: RecognitionRow, threshold?: number): boolean {
  const served = row as RecognitionRow & { amount?: number | null; void?: boolean };
  if (served.void) return true;
  if (served.amount === null) return true;
  return Object.keys(row.fields).some(key => fieldNeedsReview(row, key, threshold));
}

/**
 * Match a row with the workshop's piece rate table.
 * Primary key is the combination of rate-participating fields (Item + Unit + optional Colour).
 */
/**
 * Find the rate card row for a scanned row. Exact matches only.
 *
 * There used to be a fallback here: if (item, unit) matched nothing, it returned the first
 * rate row with the same item. That silently prices an unknown size at some other size's
 * rate — and a size the rate card does not list is exactly the case a person has to look at,
 * because changing a size changes somebody's pay. It now returns undefined and the row is
 * marked unpriced.
 */
export function matchRate(row: RecognitionRow, rateTable: RateEntry[]): RateEntry | undefined {
  const itemVal = String(row.fields['item']?.value || '').trim().toLowerCase();
  const sizeVal = String(row.fields['size']?.value || '').trim().toLowerCase();
  const unitVal = String(row.fields['unit']?.value || '').trim().toLowerCase();
  const colourVal = String(row.fields['colour']?.value || '').trim().toLowerCase();
  if (!itemVal) return undefined;

  const eq = (a: string | undefined, b: string) => (a ?? '').trim().toLowerCase() === b;

  // Colour never sets the price on its own, but an explicit colour row wins if one exists.
  if (colourVal) {
    const m = rateTable.find(r => eq(r.item, itemVal) && eq(r.unit, unitVal) && eq(r.colour, colourVal));
    if (m) return m;
  }
  // The second key is a size on the product ledger and a unit on the colour ledger.
  // The service puts whichever applies in `unit`; see rateKeyName in /api/config.
  const second = sizeVal || unitVal;
  const m = rateTable.find(r => eq(r.item, itemVal) && eq(r.unit, second));
  if (m) return m;

  // A product that genuinely has no second key (its rate row carries an empty one).
  if (!second) return rateTable.find(r => eq(r.item, itemVal) && (r.unit ?? '').trim() === '');
  return undefined;
}

/**
 * Calculate amount for a row based on matched rate (dimensions never enter calculation).
 */
/**
 * What a row is worth.
 *
 * `rate` and `amount` are null when the rate card cannot price the row — **not zero**.
 * Zero is a number, and a row quietly worth zero disappears into a total that nobody can
 * see is short. Null forces the caller to decide what to show, and the reviewer sees it.
 *
 * A row the service already priced carries its own `rate`/`amount`, computed against the
 * single rate card the wages are actually paid from. Those win. The local calculation is
 * the fallback for rows that never went through the service (seed data, manual entry).
 */
export function calculateRowAmount(row: RecognitionRow, rateTable: RateEntry[]): {
  rate: number | null;
  amount: number | null;
  matchedRate?: RateEntry;
  unpriced: boolean;
  reason?: string;
} {
  const served = row as RecognitionRow & {
    rate?: number | null; amount?: number | null; explain?: string; void?: boolean;
  };
  if (served.void) {
    return { rate: null, amount: null, unpriced: true, reason: 'Struck out on the page' };
  }
  if (served.amount !== undefined) {
    return served.amount === null
      ? { rate: null, amount: null, unpriced: true, reason: served.explain ?? 'Not priced by the rate card' }
      : { rate: served.rate ?? null, amount: served.amount, unpriced: false };
  }

  const matched = matchRate(row, rateTable);
  if (!matched) {
    return { rate: null, amount: null, unpriced: true, reason: 'No rate for this item and size' };
  }
  const qtyVal = Number(row.fields['qty']?.value);
  if (!Number.isFinite(qtyVal)) {
    return { rate: matched.rate, amount: null, matchedRate: matched, unpriced: true,
             reason: 'Quantity not readable' };
  }
  return {
    rate: matched.rate,
    amount: Number((qtyVal * matched.rate).toFixed(4)),
    matchedRate: matched,
    unpriced: false,
  };
}

/**
 * Format unit-grouped output quantities without ever summing across different units.
 * Example: { set: 50, pc: 30 } -> "50 set · 30 pc"
 */
export function formatOutputByUnit(outputByUnit: Record<string, number> | undefined): string {
  if (!outputByUnit) return '—';
  const parts = Object.entries(outputByUnit)
    .filter(([, qty]) => qty > 0)
    .map(([unit, qty]) => `${qty} ${unit}`);
  return parts.length > 0 ? parts.join(' · ') : '—';
}

/**
 * Aggregate entries by unit without mixing incompatible units.
 */
export function aggregateOutputByUnit(entries: Array<{ unit: string; qty: number }>): Record<string, number> {
  const map: Record<string, number> = {};
  entries.forEach(entry => {
    const unit = (entry.unit || 'pc').trim();
    const qty = Number(entry.qty) || 0;
    if (qty > 0) {
      map[unit] = (map[unit] || 0) + qty;
    }
  });
  return map;
}

/**
 * Display worker label cleanly:
 * - If display name and reference label match (e.g., both "Worker A"), return "Worker A" (no parentheses).
 * - If distinct, return "Display Name (Reference Label)" e.g. "Chen Liu (Worker C)".
 */
export function formatWorkerLabel(displayName: string, referenceLabel?: string): string {
  const dn = (displayName || '').trim();
  const ref = (referenceLabel || '').trim();
  if (!ref || dn.toLowerCase() === ref.toLowerCase()) {
    return dn || ref;
  }
  return `${dn} (${ref})`;
}

/**
 * Get short initials for avatar circle
 */
export function getWorkerInitials(displayName: string, referenceLabel?: string): string {
  const target = (displayName || referenceLabel || 'W').trim();
  const workerMatch = target.match(/^Worker\s+([A-Z0-9]+)$/i);
  if (workerMatch) {
    return workerMatch[1].toUpperCase().slice(0, 2);
  }
  const initials = target
    .split(/\s+/)
    .map(part => part[0])
    .join('')
    .toUpperCase()
    .slice(0, 2);
  return initials || 'W';
}

/**
 * Find next available alphabetical Reference label ("Worker A" .. "Worker Z")
 */
export function getNextReferenceLabel(workers: WorkerProfile[]): string {
  const usedLetters = new Set<string>();
  workers.forEach(w => {
    const match = w.code.trim().match(/^Worker\s+([A-Z]+)$/i);
    if (match) {
      usedLetters.add(match[1].toUpperCase());
    }
  });

  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
  for (let i = 0; i < alphabet.length; i++) {
    const letter = alphabet[i];
    if (!usedLetters.has(letter)) {
      return `Worker ${letter}`;
    }
  }
  return `Worker ${workers.length + 1}`;
}

/**
 * RFC 4180 CSV cell escaping
 */
export function escapeCsvCell(value: string | number | undefined | null): string {
  const str = value === undefined || value === null ? '' : String(value);
  if (/[",\r\n]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

/**
 * Build UTF-8 BOM CSV Blob and trigger browser download so Windows Chinese Excel opens cleanly without mojibake
 */
export function downloadUtf8BomCsv(rows: Array<Array<string | number>>, filename: string): void {
  const csvText = rows
    .map(row => row.map(cell => escapeCsvCell(cell)).join(','))
    .join('\r\n');

  const blob = new Blob(['\uFEFF' + csvText], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.setAttribute('href', url);
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
