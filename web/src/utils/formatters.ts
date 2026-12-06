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
  const f = row.fields[key];
  // 人看过了就不必再催第二遍 —— 改了算看过,认可了也算看过。
  //
  // 「认可」以前没有这个概念,于是想让一个问号消失只有一条路:
  // 点进编辑框再点出来,**当成一次没改动的编辑**。两下点击,没有任何
  // 提示说该这么做,而且和手滑点一下分不开 —— 一个决定钱的记号,
  // 不该靠一次意外的点击清掉。现在认可是一个明说的动作。
  if (f?.isEdited || f?.confirmed) return false;
  if (served.reviewFields?.includes(key)) return true;
  return isLowConfidence(f?.confidence, threshold);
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
/**
 * 查价的键:**账上原本的中文优先**,没有才退回显示值。
 *
 * 以前一律拿 `value` 查。`value` 是服务端按界面语言译过的显示名,
 * 而工价表也是同一个函数译的 —— 两边碰巧一致,所以一直没出事。
 * 人一动手改就不一致了:他手里是中文的纸,写进去的是中文,
 * 而表上挂的是英文,**整行立刻变成「没有工价」**。
 *
 * 种子数据和手工加的行没有 `raw`,只有英文,所以下面比的时候
 * 两种键都认(`itemRaw` 或 `item`)—— 这不是宽容,是因为确实存在
 * 两种形状的行,而中英文名不会互相撞上。
 */
const key = (f: { value?: string | number; raw?: string } | undefined) =>
  String(f?.raw ?? f?.value ?? '').trim().toLowerCase();

/**
 * 这一行是多少件。账上数量是用 `+` 连起来写的(`26+26+16`),不是一个数。
 *
 * 以前这里是 `Number(fields.qty.value)`,对 `26+26+16` 得 NaN。一直没出事,
 * 是因为服务端算好的金额在前面就返回了,这段代码只有种子数据会走到,
 * 而种子数据的 qty 本来就是数字。人一改行、金额要重算,它立刻就暴露:
 * 改一个颜色(根本不影响价钱),金额变成「数量读不出来」。
 *
 * 服务端那边 `数量` 已经加好了,所以字段本身解不开时退回用它。
 */
function readQty(row: RecognitionRow): number | null {
  const s = String(row.fields['qty']?.value ?? '').trim();
  if (s) {
    const parts = s.split('+').map(x => Number(x.trim()));
    if (parts.length > 0 && parts.every(n => Number.isFinite(n))) {
      return parts.reduce((a, b) => a + b, 0);
    }
  }
  const served = (row as RecognitionRow & { qty?: number | null }).qty;
  return typeof served === 'number' && Number.isFinite(served) ? served : null;
}

export function matchRate(row: RecognitionRow, rateTable: RateEntry[]): RateEntry | undefined {
  const itemVal = key(row.fields['item']);
  const sizeVal = key(row.fields['size']);
  const unitVal = key(row.fields['unit']);
  const colourVal = key(row.fields['colour']);
  if (!itemVal) return undefined;

  const norm = (a: string | undefined) => (a ?? '').trim().toLowerCase();
  /** 这一行的键和工价表这一条对得上吗:没译过的和译过的,哪个对上都算。 */
  const hit = (raw: string | undefined, shown: string | undefined, want: string) =>
    norm(raw) === want || norm(shown) === want;

  const isItem = (r: RateEntry, want: string) => hit(r.itemRaw, r.item, want);
  const isSecond = (r: RateEntry, want: string) => hit(r.unitRaw, r.unit, want);

  // Colour never sets the price on its own, but an explicit colour row wins if one exists.
  if (colourVal) {
    const m = rateTable.find(
      r => isItem(r, itemVal) && isSecond(r, unitVal) && norm(r.colour) === colourVal
    );
    if (m) return m;
  }
  // 下面这两步是 `rates.rate_of` 的同一个顺序,照搬,不要自己发明一套:
  //   1. RATE[(品类, 规格 or "")]  —— 规格为空就是「这个品类不分规格」
  //   2. 查不到再 RATE_UNIT[(品类, 单位)]
  // 服务端算工资走的是它,界面上人改完之后重算走的是这里。
  // 两边顺序不一样,就会出现「服务端有价、界面说没价」这种只在改过的行上
  // 才冒出来的差异 —— 查起来要命。
  //
  // ⚠️ 第 1 步里「规格为空」以前查的是 `r.unit === ''`,**永远不成立**:
  // 服务端把空规格显示成「—」(空着不好看),于是保温桶这种不分规格的
  // 品类在前端一条都匹配不上。`unitRaw` 装的才是真的空字符串。
  // 种子数据没有 `unitRaw`,所以退回看 `unit` —— 不能只看 unitRaw,
  // 那样每一条种子行都会被当成「没有第二个键」。
  const noSecond = (r: RateEntry) => (r.unitRaw ?? r.unit ?? '').trim() === '';
  const byFirstKey = rateTable.find(r =>
    isItem(r, itemVal) && (sizeVal ? isSecond(r, sizeVal) : noSecond(r))
  );
  if (byFirstKey) return byFirstKey;

  if (unitVal) return rateTable.find(r => isItem(r, itemVal) && isSecond(r, unitVal));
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
  // ⚠️ 人改过这一行,服务端那个金额就**作废**了。
  //
  // 服务端的金额是照**它读出来的那些字**算的。人把品类或单位改掉之后,
  // 那个数字描述的是一行已经不存在的记录 —— 而界面照旧显示它,
  // 一声不响。实测:把单位从「套」改成「条」,金额仍是 ¥66.00,
  // 正确值 ¥24.75。改一格字,钱不动,没有任何提示。
  //
  // 改完按本地工价表重算。那张表就是服务端发来的同一张(`/api/config`),
  // 不是第二份真相;算不出来就返回 null 转人工,不会悄悄给个价。
  const edited = Object.values(row.fields).some(f => f?.isEdited);
  if (!edited && served.amount !== undefined) {
    return served.amount === null
      ? { rate: null, amount: null, unpriced: true, reason: served.explain ?? 'Not priced by the rate card' }
      : { rate: served.rate ?? null, amount: served.amount, unpriced: false };
  }

  const matched = matchRate(row, rateTable);
  if (!matched) {
    return { rate: null, amount: null, unpriced: true, reason: 'No rate for this item and size' };
  }
  const qtyVal = readQty(row);
  if (qtyVal === null) {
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
