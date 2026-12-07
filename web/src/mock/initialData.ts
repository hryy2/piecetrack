import {
  CurrencyConfig,
  DateFormat,
  FieldDefinition,
  Glossary,
  HistoryPeriod,
  PeriodConfig,
  RateEntry,
  ScannedPage,
  WorkerProfile,
} from '../types';
import { demoFieldDefs, demoGlossary, demoRateTable, demoScannedPages } from './demoPages';

/** 演示站的页:**真流水线跑出来的**,只是提前跑好存成了文件。
 *
 *  `npm run build:demo` 时 VITE_DEMO=1,首页就加载这三页;平常开发不受影响,
 *  还是连本地服务。生成办法见 demo/build_demo.py —— 金额按示例工价表算,
 *  而且只收没有单价列的颜色账:产品账的照片第六列写着真工价,
 *  **贴到公网等于把厂里的工价表发出去**。
 */
const demoMode = import.meta.env.VITE_DEMO === '1';

export const initialCurrency: CurrencyConfig = {
  code: 'CNY',
  symbol: '¥',
  decimals: 2,
};

export const initialDateFormat: DateFormat = 'DD/MM';

// 演示那三页纸上写的都是 3 月,周期要对上:账页只写月和日,年份从周期来,
// 对不上的话跨年规则会把整页推到去年(demo/build_demo.py 里也是这个月份)。
export const initialPeriod: PeriodConfig = demoMode
  ? { cadence: 'monthly', monthName: 'March', year: 2026,
      startDate: '2026-03-01', endDate: '2026-03-31', dueDate: '10 Apr 2026' }
  : { cadence: 'monthly', monthName: 'August', year: 2026,
      startDate: '2026-08-01', endDate: '2026-08-31', dueDate: '10 Aug 2026' };

/**
 * 字段定义。**真正的那一份在后端**(`adapter.field_defs`,按版式生成),
 * 服务一答就把这里整个换掉;演示站没有服务,所以直接带上生成好的那份。
 *
 * 下面这个数组只剩一个用处:本地开发时服务还没应答的那一两秒。
 *
 * ⚠️ 这里原来手打了一份颜色下拉表,和 `adapter.COLOR_EN` 重复。
 * 平常被服务端覆盖,所以两边不一致**看不出来** —— 把「蓝」的译名从
 * Navy 改成 Blue 时差点漏掉它,接着改「米」「咖」又得再同步一遍。
 * 同一份事实两个出处,正是教训六:连着两次手动同步,就该删掉一处,
 * 而不是再写一行注释提醒自己。颜色选项现在只从后端来。
 */
export const initialFieldDefinitions: FieldDefinition[] = demoMode ? demoFieldDefs : [
  {
    id: 'f_date',
    name: 'Date',
    key: 'date',
    type: 'date',
    isRateKey: false,
    category: 'recognition',
    required: true,
    helpText: 'Date of production entry on notebook line',
  },
  {
    id: 'f_item',
    name: 'Item',
    key: 'item',
    type: 'text',
    isRateKey: true,
    category: 'recognition',
    required: true,
    helpText: 'Craft piece or article name (Primary rate key)',
  },
  {
    id: 'f_colour',
    name: 'Colour',
    key: 'colour',
    type: 'select',
    // 颜色列表**不在这里写**(见本文件顶上那段)。服务端答之前下拉框是空的,
    // 那一两秒里空着,好过摆一份随时会和后端走散的旧表。
    options: [],
    isRateKey: false,
    category: 'recognition',
    required: false,
    helpText: 'Colour written on the colour ledger (does not affect the rate)',
  },
  {
    id: 'f_qty',
    name: 'Qty',
    key: 'qty',
    type: 'number',
    isRateKey: false,
    category: 'recognition',
    required: true,
    helpText: 'Piece tally / number completed',
  },
  {
    id: 'f_unit',
    name: 'Unit',
    key: 'unit',
    type: 'select',
    // 毛垫只有这三种:方垫、长条垫、一套(两方加一条)。
    // pair / roll / box 是脚手架编的,工价表里查不到。
    options: ['square pad', 'long pad', 'set'],
    isRateKey: true,
    category: 'recognition',
    required: true,
    helpText: 'Measurement unit (Participates in piece rate lookup)',
  },
  {
    id: 'f_batch',
    name: 'Material batch',
    key: 'batch',
    type: 'text',
    isRateKey: false,
    category: 'note',
    required: false,
    helpText: 'Workshop roll or fabric dye lot (manual input, not on photo)',
  },
  {
    id: 'f_qc',
    name: 'QC remarks',
    key: 'qc',
    type: 'text',
    isRateKey: false,
    category: 'note',
    required: false,
    helpText: 'Workshop supervisor remarks (manual input, not on photo)',
  },
];

/**
 * 离线兜底的工价表。
 *
 * 正常情况下这张表**不会被用到** —— 应用一启动就去 `/api/config` 把服务端
 * 的工价表拉下来覆盖掉(见 AppContext)。只有识别服务没起的时候才退回这里,
 * 好让别人 clone 下来不开后端也能看见界面长什么样。
 *
 * 所以这里的数字照抄 `e2e/rates.example.csv`:**那本身就是编的示例价**,
 * 厂里的真价在 rates.csv 里,不进仓库。两边保持一致是为了避免出现
 * 「界面显示一个价、服务按另一个价算钱」这种最难查的毛病。
 */
export const initialRateTable: RateEntry[] = demoMode ? demoRateTable : [
  // ---- 产品账(6 列):单价 = 品类 × 规格 ----
  { id: 'rate_mm_70', item: 'Moisture mat', unit: '70×190', rate: 0.5, description: '防潮垫 70×190' },
  { id: 'rate_mm_80', item: 'Moisture mat', unit: '80×190', rate: 0.5, description: '防潮垫 80×190' },
  { id: 'rate_mm_90', item: 'Moisture mat', unit: '90×190', rate: 0.6, description: '防潮垫 90×190' },
  { id: 'rate_mm_100', item: 'Moisture mat', unit: '100×190', rate: 0.6, description: '防潮垫 100×190' },
  { id: 'rate_mm_110', item: 'Moisture mat', unit: '110×200', rate: 0.7, description: '防潮垫 110×200' },
  { id: 'rate_mm_120', item: 'Moisture mat', unit: '120×200', rate: 0.7, description: '防潮垫 120×200' },
  { id: 'rate_mm_150', item: 'Moisture mat', unit: '150×220', rate: 0.9, description: '防潮垫 150×220' },
  { id: 'rate_sg_002', item: 'Snow guard', unit: '002', rate: 1.2, description: '雪挡 002' },
  { id: 'rate_sg_003', item: 'Snow guard', unit: '003', rate: 1.2, description: '雪挡 003' },
  { id: 'rate_dc_s', item: 'Dog cover', unit: 'S', rate: 1.5, description: '狗罩 S' },
  { id: 'rate_dc_m', item: 'Dog cover', unit: 'M', rate: 2.5, description: '狗罩 M' },
  { id: 'rate_dc_l', item: 'Dog cover', unit: 'L', rate: 3.5, description: '狗罩 L' },
  { id: 'rate_dc_x', item: 'Dog cover', unit: 'X', rate: 5, description: '狗罩 X' },
  { id: 'rate_ib', item: 'Insulated bucket', unit: '', rate: 1, description: '保温桶' },
  // ---- 颜色账(5 列):单价 = 品类 × 单位,和颜色无关 ----
  // 毛垫 = 汽车坐垫。前排主副驾各一个方垫,后排连在一起是长条垫。
  // 两个方垫 + 一条长垫 = 一套。
  { id: 'rate_cp_sq', item: 'Car seat pad', unit: 'square pad', rate: 0.3, description: '毛垫 方' },
  { id: 'rate_cp_lg', item: 'Car seat pad', unit: 'long pad', rate: 0.6, description: '毛垫 条' },
  { id: 'rate_cp_set', item: 'Car seat pad', unit: 'set', rate: 1.2, description: '毛垫 套' },
];

/**
 * 中文 → 界面显示名。平常由 `/api/config` 发来,这里只是**服务没起时**的底。
 *
 * 演示站是静态的,永远等不到那个请求,所以它必须自带一份 —— 否则人在
 * 演示站上改一格,底下那行英文小字就消失了(算不出译名),而查价又因为
 * 键是中文、表上是英文而落空,整行变成「没有工价」。
 * 平常开发连着本地服务,这里给空的就行:服务一答就被换掉。
 */
export const initialGlossary: Glossary = demoMode ? demoGlossary : {};

/**
 * 示例页 —— **不是真识别结果**。
 *
 * 原来这里躺着 13 页种子数据,每页都配着一张生成的装饰照片,行里写着
 * Canvas tote / Quilted pouch / Linen strap 这些厂里根本没有的品类。
 * 界面首页据此算出 ¥4,016.90 的"本期工资",看着像真的。那是在替这个
 * 项目吹牛:数字不是模型读出来的,也没人能把它讲清楚。
 *
 * 现在只留一页,用来让人不开后端也能看见 Review 页长什么样:
 *   - 品类、单位、单价都来自示例工价表,不再出现不存在的产品
 *   - 没有照片。真识别出来的页会显示工人拍的那张;示例页显示一块占位板,
 *     上面写明它是示例
 *   - `sample: true`,界面上明确标出来
 *
 * 真要看识别效果,扫一张账本页 —— 那才是模型的输出。
 */
export const initialScannedPages: ScannedPage[] = demoMode ? demoScannedPages : [
  {
    pageId: 'p_sample',
    workerId: 'w_a',
    workerName: 'Worker A',
    notebookLabel: 'Sample page — not a real scan',
    imageUrl: '',
    sample: true,
    status: 'flagged',
    scannedAt: '2026-08-04 09:15',
    rows: [
      {
        // 读得干净的一行:四格都高置信度,直接进可结算
        rowId: 'r_s1',
        lineLabel: '1',
        boundingBox: { x: 0.08, y: 0.20, w: 0.84, h: 0.07 },
        fields: {
          date: { value: '2026-08-01', confidence: 0.97 },
          item: { value: 'Car seat pad', confidence: 0.99 },
          colour: { value: 'Grey', confidence: 0.95 },
          qty: { value: 48, confidence: 0.96 },
          unit: { value: 'set', confidence: 0.94 },
        },
        notes: { batch: '', qc: '' },
      },
      {
        // 数量没把握:0.58 低于阈值,这一格会被标出来等人核
        rowId: 'r_s2',
        lineLabel: '2',
        boundingBox: { x: 0.08, y: 0.29, w: 0.84, h: 0.07 },
        fields: {
          date: { value: '2026-08-01', confidence: 0.93 },
          item: { value: 'Car seat pad', confidence: 0.99 },
          colour: { value: 'Coffee brown', confidence: 0.71 },
          qty: { value: 70, confidence: 0.58 },
          unit: { value: 'long pad', confidence: 0.92 },
        },
        notes: { batch: '', qc: '' },
      },
      {
        // 单位读不出来 -> 查不到工价 -> 转人工,不能按别的单位凑一个价出来
        rowId: 'r_s3',
        lineLabel: '3',
        boundingBox: { x: 0.08, y: 0.38, w: 0.84, h: 0.07 },
        fields: {
          date: { value: '2026-08-02', confidence: 0.91 },
          item: { value: 'Car seat pad', confidence: 0.98 },
          colour: { value: 'Black', confidence: 0.88 },
          qty: { value: 34, confidence: 0.9 },
          unit: { value: '', confidence: 0.0 },
        },
        notes: { batch: '', qc: '' },
      },
      {
        rowId: 'r_s4',
        lineLabel: '4',
        boundingBox: { x: 0.08, y: 0.47, w: 0.84, h: 0.07 },
        fields: {
          date: { value: '2026-08-02', confidence: 0.96 },
          item: { value: 'Car seat pad', confidence: 0.99 },
          colour: { value: 'Pink', confidence: 0.83 },
          qty: { value: 26, confidence: 0.93 },
          unit: { value: 'square pad', confidence: 0.9 },
        },
        notes: { batch: '', qc: '' },
      },
    ],
  },
];
export const initialWorkers: WorkerProfile[] = [
  // 三个占位工人,对应下面那期示例历史。名字本来就是 Worker A/B/C ——
  // 真名不能进仓库(账本第一页上有工人真名,.gitignore 挡着照片也是为这个)。
  {
    id: 'w_a',
    name: 'Worker A',
    code: 'Worker A',
    avatarColor: 'bg-[var(--brand-600)] text-white',
    active: true,
    paid: false,
    joinedDate: '2024-03-10',
  },
  {
    id: 'w_b',
    name: 'Worker B',
    code: 'Worker B',
    avatarColor: 'bg-[var(--brand-600)] text-white',
    active: true,
    paid: false,
    joinedDate: '2024-05-14',
  },
  {
    id: 'w_c',
    name: 'Worker C',
    code: 'Worker C',
    avatarColor: 'bg-[var(--brand-600)] text-white',
    active: true,
    paid: false,
    joinedDate: '2024-01-08',
  },
];
/**
 * 历史期 —— 同样是**示例**,不是真结算记录。
 *
 * 原来这里有 394 行,记着 Canvas tote、Quilted pouch、Linen strap、
 * Seam binding 这些厂里不存在的产品,配着 3.50、2.20、1.80 这些
 * 工价表里查不到的单价。面试的人翻到 History 页,看见的是一个
 * 并不存在的作坊的半年流水。
 *
 * 现在缩成一期、三个人、八行,品类和单价全部来自示例工价表,
 * 每行 amount = qty × rate,期总额 = 各人之和,算得上账。
 */
export const initialHistoryPeriods: HistoryPeriod[] = [
  {
    id: 'hist_2026_07',
    title: 'July payout (sample)',
    dateRange: '01 Jul – 31 Jul 2026',
    startDate: '2026-07-01',
    endDate: '2026-07-31',
    workersSubmitted: 3,
    totalWorkers: 3,
    totalAmount: 535.3,
    status: 'paid',
    payoutDate: '2026-08-05',
    workerSummaries: [
      {
        workerId: 'w_a',
        displayName: 'Worker A',
        referenceLabel: 'Worker A',
        pagesCount: 3,
        entries: [
          { date: '2026-07-03', item: 'Car seat pad', colour: 'Grey', qty: 52, unit: 'set', rate: 1.2, amount: 62.4 },
          { date: '2026-07-11', item: 'Car seat pad', colour: 'Black', qty: 120, unit: 'square pad', rate: 0.3, amount: 36.0 },
          { date: '2026-07-24', item: 'Car seat pad', colour: 'Coffee brown', qty: 64, unit: 'long pad', rate: 0.6, amount: 38.4 },
        ],
        totalAmount: 136.8,
      },
      {
        workerId: 'w_b',
        displayName: 'Worker B',
        referenceLabel: 'Worker B',
        pagesCount: 3,
        entries: [
          { date: '2026-07-05', item: 'Moisture mat', colour: '', qty: 180, unit: '80×190', rate: 0.5, amount: 90.0 },
          { date: '2026-07-16', item: 'Dog cover', colour: '', qty: 35, unit: 'M', rate: 2.5, amount: 87.5 },
          { date: '2026-07-27', item: 'Snow guard', colour: '', qty: 48, unit: '003', rate: 1.2, amount: 57.6 },
        ],
        totalAmount: 235.1,
      },
      {
        workerId: 'w_c',
        displayName: 'Worker C',
        referenceLabel: 'Worker C',
        pagesCount: 2,
        entries: [
          { date: '2026-07-08', item: 'Moisture mat', colour: '', qty: 96, unit: '150×220', rate: 0.9, amount: 86.4 },
          { date: '2026-07-21', item: 'Dog cover', colour: '', qty: 22, unit: 'L', rate: 3.5, amount: 77.0 },
        ],
        totalAmount: 163.4,
      },
    ],
  },
];