/**
 * Client for the PieceTrack recognition service (e2e/api.py).
 *
 * The service never pretends to have read a page it could not read. A scan comes back
 * as one of four outcomes and the interface has to handle all four — showing a confident
 * table of numbers for a photograph that was too blurry to read is the failure this whole
 * project is built to avoid.
 */

import type { RecognitionRow, RateEntry, Glossary } from '../types';

export const API_BASE =
  (import.meta.env.VITE_API_BASE as string | undefined) ?? 'http://localhost:8077';

export interface PhotoQuality {
  清晰度: number;
  纸面亮度: number;
  建议: string[];
}

/** A row as the service returns it. Extends RecognitionRow with what the rate card said. */
export interface ServerRow extends RecognitionRow {
  /** Whole row struck out on the page. Not paid, but must stay visible. */
  void?: boolean;
  needsReview?: boolean;
  /** Which field keys the service is unsure about. */
  reviewFields?: string[];
  qty?: number | null;
  /** From the rate card — null when the card cannot price this row. */
  rate?: number | null;
  amount?: number | null;
  /** Why it could not be priced, in words, for the reviewer. */
  explain?: string;
}

export interface ServerPage {
  pageId: string;
  workerId: string;
  workerName: string;
  notebookLabel: string;
  imageUrl: string;
  /**
   * Which ledger this page is, by name.
   *
   * It used to be a column count. Two of the ledgers have five columns -
   * the colour one, and a product one written without its rate column -
   * so a count cannot tell them apart. Their column names can.
   */
  layout?: { key: string; label: string };
  layoutColumns?: string[];
  status: 'flagged' | 'approved';
  scannedAt: string;
  rows: ServerRow[];
  total: number;
  autoPassed: number;
  needsReview: number;
  unconfirmedRates?: string[];
  notice?: string | null;
}

export interface LedgerOption {
  key: string;
  /** What the workshop calls this book, in the requested language. */
  label: string;
  /** What it records, in a few words — so nobody has to count columns. */
  note: string;
  columns: string[];
}

export type ScanResult =
  /** Photograph is not good enough to read. Ask for another one; do not show numbers. */
  | { status: 'retake'; photo: PhotoQuality; message: string }
  /** Two ledger formats exist and the service will not guess which this is. */
  | {
      status: 'ask_schema';
      photo: PhotoQuality;
      message: string;
      /** Ledgers to choose between, named, with what each one records. */
      options: LedgerOption[];
    }
  /**
   * The first row does not read as either ledger's column names, so this is
   * probably not one of the printed sheets at all - an old free-form notebook,
   * or something else photographed by mistake. Asking which ledger it is would
   * be the wrong question: whichever the person picked, the page still would
   * not read.
   */
  | { status: 'not_a_sheet'; photo: PhotoQuality; message: string }
  /** Layout recognised, table could not be cut. */
  | { status: 'failed'; photo: PhotoQuality; layout?: string; message: string }
  | {
      status: 'ok';
      photo: PhotoQuality;
      layout: string;
      page: ServerPage;
      fieldDefinitions: unknown[];
      elapsedSec: number;
    };

export interface ScanOptions {
  workerId: string;
  workerName: string;
  /** The pay period's year. The ledger does not carry one. */
  year?: number;
  /** The pay period's month, so a December page filed in January gets last year. */
  periodMonth?: number;
  /** A layout key such as 'product'. Only after an ask_schema — otherwise let the service decide. */
  schema?: string;
  /** Page-level product, for the ledger that records colour but not product. */
  item?: string;
  lang?: 'zh' | 'en';
}

function qs(opts: ScanOptions): string {
  const p = new URLSearchParams();
  p.set('workerId', opts.workerId);
  p.set('workerName', opts.workerName);
  if (opts.year) p.set('year', String(opts.year));
  if (opts.periodMonth) p.set('periodMonth', String(opts.periodMonth));
  if (opts.schema) p.set('schema', opts.schema);
  if (opts.item) p.set('item', opts.item);
  p.set('lang', opts.lang ?? 'en');
  return p.toString();
}

export async function scanPage(file: File, opts: ScanOptions): Promise<ScanResult> {
  const body = new FormData();
  body.append('file', file);
  const res = await fetch(`${API_BASE}/api/scan?${qs(opts)}`, { method: 'POST', body });
  if (!res.ok) {
    const detail = await res.text().catch(() => '');
    throw new Error(`Recognition service returned ${res.status}. ${detail.slice(0, 200)}`);
  }
  return (await res.json()) as ScanResult;
}

export interface ServiceConfig {
  currency: { code: string; symbol: string; decimals: number };
  dateFormat: string;
  fieldDefinitions: unknown[];
  rateTable: Array<{
    id: string;
    item: string;
    itemRaw: string;
    unit: string;
    /** The second pricing key, untranslated — what the ledger actually says. */
    unitRaw: string;
    /** 'size' or 'unit' — which key this row is actually keyed on. */
    rateKeyName: string;
    rate: number;
    confirmed: boolean;
    description?: string;
  }>;
  rateKeyNote: string;
  /** Chinese -> display name, per field. See adapter.glossary. */
  glossary: Glossary;
  unconfirmedRates: number;
}

/**
 * The rate card, from the service.
 *
 * Load this instead of shipping a second copy in the interface. Two rate tables drift,
 * and the one that drifts is the one nobody is looking at when wages come out wrong.
 */
export async function getConfig(schema: string = 'product', lang: 'zh' | 'en' = 'en'): Promise<ServiceConfig> {
  const res = await fetch(`${API_BASE}/api/config?schema=${schema}&lang=${lang}`);
  if (!res.ok) throw new Error(`Config request failed: ${res.status}`);
  return (await res.json()) as ServiceConfig;
}

/** Map the service's rate card onto the interface's RateEntry shape. */
export function toRateEntries(cfg: ServiceConfig): RateEntry[] {
  return cfg.rateTable.map(r => ({
    id: r.id,
    item: r.item,
    unit: r.unit,
    // 查价用这两个,不用上面那两个显示名 —— 见 RateEntry.itemRaw。
    itemRaw: r.itemRaw,
    unitRaw: r.unitRaw,
    rate: r.rate,
    description: r.confirmed ? r.description : `${r.description ?? ''} (rate not yet confirmed)`.trim(),
  }));
}

export async function health(): Promise<{ ok: boolean; model: string; rates: string; ratesAreExample: boolean }> {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error(`Service not reachable: ${res.status}`);
  return await res.json();
}

/** Absolute URL for an image the service stored for a scan. */
export function imageUrl(path: string): string {
  return path.startsWith('http') ? path : `${API_BASE}${path}`;
}
