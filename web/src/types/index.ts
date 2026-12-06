export type CurrencyCode = 'CNY' | 'NZD' | 'USD' | 'EUR' | 'GBP' | 'AUD' | 'CAD';

export interface CurrencyConfig {
  code: CurrencyCode;
  symbol: string;
  decimals: number;
}

export type DateFormat = 'DD/MM' | 'MM/DD' | 'YYYY-MM-DD';

export type PeriodCadence = 'monthly' | 'fortnightly' | 'weekly' | 'custom';

export interface PeriodConfig {
  cadence: PeriodCadence;
  monthName: string;
  year: number;
  startDate: string;
  endDate: string;
  dueDate: string;
  customTitle?: string;
}

export type FieldType = 'date' | 'select' | 'number' | 'text';
export type FieldCategory = 'recognition' | 'note';

export interface FieldDefinition {
  id: string;
  name: string;
  key: string;
  type: FieldType;
  options?: string[];
  isRateKey: boolean;
  category: FieldCategory;
  required: boolean;
  helpText?: string;
}

export interface RateEntry {
  id: string;
  /** 显示名(服务端按 lang 译过)。只给人看,**不要拿它查价**。 */
  item: string;
  /** 显示名。产品账里这一槽装的是规格,不是单位。只给人看。 */
  unit: string;
  /**
   * 查价用的键:账本上原本的中文,没译过。
   *
   * 以前查价拿的是 `item`/`unit` 这两个**显示名**,只因为识别结果
   * 和工价表是同一个函数译的,两边碰巧一致才对得上。人一动手改,
   * 写进去的是账上的中文,显示名那条路立刻断:整行变成「没有工价」。
   */
  itemRaw?: string;
  unitRaw?: string;
  rate: number;
  colour?: string;
  description?: string;
}

/**
 * 中文 → 界面显示名,服务端 `/api/config` 发来。
 *
 * 译文是中文的**函数**,不是和中文并列的另一份数据。前端手里有这张表,
 * 人改完中文才能当场把底下那行小字一起算出来。
 */
export type Glossary = Record<string, Record<string, string>>;

export interface BoundingBox {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface FieldConfidenceValue {
  /** 显示用的值。服务端按 lang 译过:中文账本要英文界面时,这里是英文。 */
  value: string | number;
  /**
   * 账本上原本写的那个词,**没经过翻译**。
   *
   * 服务端一直在发它,界面以前连类型都没声明,直接丢掉。对账那一屏要的
   * 就是它 —— 那一屏存在的唯一理由是拿屏幕跟纸对,中间插一层翻译,
   * 等于让人每看一行多做一次心算。
   */
  raw?: string;
  /**
   * 这一格从哪来。`'page'` = **不是从照片上读出来的**,是整页推出来的。
   *
   * 颜色账没有品类列(整本都是同一样东西),品类由工价表反推:哪个品类
   * 按单位定价而不按规格定价,只有一个就是它。推得有道理,但它顶着
   * confidence 1.0 显示在「照片识别·置信度已核」那一列底下 —— 照片上
   * 压根没有这个字。服务端老实标了 source,界面得把它标出来。
   */
  source?: 'page';
  /**
   * 模型对这一格的把握。整页推出来的那一格没读过照片,别拿它当读出来的。
   *
   * ⚠️ **人的任何动作都不许改这个数。** 它是一次测量,不是一个状态。
   * 人看过、同意了,不等于模型当时更有把握;那是另外一件事,记在
   * `confirmed` 里。以前确认一格会把它刷成 1.0,整页批准会把**整页**
   * 刷成 1.0 —— 刷完之后,「模型读对了」和「人改对了」就再也分不开,
   * 而这恰恰是风险-覆盖那套分析唯一的依据。
   * (同一个毛病这个项目犯过三次:读空返回 1.0、Add row 预填 1.0、
   * 还有这里。都是拿一句主张盖掉一次测量。)
   */
  confidence: number;
  /** 人改过这一格,`value`/`raw` 是人写的。模型原来的把握仍在 `confidence`。 */
  isEdited?: boolean;
  /** 人看过并且认可模型读的,一个字没改。 */
  confirmed?: boolean;
  /**
   * 怎么认可的:`'cell'` = 单独点了这一格;`'page'` = 整页签字时一起带过的。
   *
   * 两者分开记,因为分量不一样:逐格点是真看了这一格,整页签字是
   * 「这一页我通读过」。统计自动通过率的时候,把后者当成前者会虚报。
   */
  confirmedVia?: 'cell' | 'page';
}

export interface RecognitionRow {
  rowId: string;
  lineLabel?: string; // e.g., '3a', '3b', '3c' for rows split from a single notebook line
  splitGroupId?: string; // shared ID linking rows split from the same source line
  isFirstInSplitGroup?: boolean; // shows 'split from one line' tag
  dimensions?: string; // e.g., '80 × 1.9 m' (informational only, never used in pricing)
  qtyBreakdown?: string; // e.g., '26 + 26 + 16' shown on Qty hover
  boundingBox: BoundingBox;
  fields: {
    [key: string]: FieldConfidenceValue;
  };
  notes?: {
    [key: string]: string;
  };
}

export interface ScannedPage {
  pageId: string;
  workerId: string;
  workerName: string;
  /** Empty on the seed sample page: there is no photograph behind it. */
  imageUrl: string;
  /**
   * Seed data shipped with the app so the interface is not blank before the
   * first scan. Never set on a page that came back from the service — the
   * interface marks these so nobody reads them as recognition output.
   */
  sample?: boolean;
  status: 'flagged' | 'approved';
  scannedAt: string;
  notebookLabel?: string;
  rows: RecognitionRow[];
}

export type WorkerStatus = 'not_in' | 'to_check' | 'ready' | 'paid';

export interface WorkerProfile {
  id: string;
  name: string; // Display name (e.g. Worker A)
  code: string; // Reference label (e.g. Worker A)
  avatarColor: string;
  active: boolean; // Active / Inactive
  paid: boolean;
  paidAt?: string;
  joinedDate: string; // YYYY-MM-DD
  role?: string;
}

export interface Worker extends WorkerProfile {
  // All derived dynamically from ScannedPage[] + RateEntry[]
  status: WorkerStatus;
  flaggedPagesCount: number;
  approvedPagesCount: number;
  totalPages: number;
  outputByUnit: Record<string, number>;
  totalAmount: number;
}

export interface HistoryWorkerEntry {
  date: string;
  item: string;
  colour: string;
  qty: number;
  unit: string;
  rate: number;
  amount: number;
}

export interface HistoryWorkerSummary {
  workerId: string;
  displayName: string;
  referenceLabel: string;
  pagesCount: number;
  entries: HistoryWorkerEntry[];
  totalAmount: number;
}

export interface HistoryPeriod {
  id: string;
  title: string;
  dateRange: string;
  startDate: string;
  endDate: string;
  workersSubmitted: number;
  totalWorkers: number;
  totalAmount: number;
  status: 'paid' | 'closed';
  payoutDate: string;
  workerSummaries: HistoryWorkerSummary[];
}

export type AppView =
  | 'home'
  | 'review'
  | 'workers'
  | 'worker-detail'
  | 'scan'
  | 'history'
  | 'settings';
