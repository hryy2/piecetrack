import React, { createContext, useContext, useState, useMemo, useEffect } from 'react';
import {
  AppView,
  CurrencyConfig,
  DateFormat,
  FieldDefinition,
  Glossary,
  HistoryPeriod,
  PeriodConfig,
  RateEntry,
  RecognitionRow,
  ScannedPage,
  Worker,
  WorkerProfile,
  WorkerStatus,
} from '../types';
import {
  initialCurrency,
  initialDateFormat,
  initialFieldDefinitions,
  initialGlossary,
  initialHistoryPeriods,
  initialPeriod,
  initialRateTable,
  initialScannedPages,
  initialWorkers,
} from '../mock/initialData';
import { getConfig, toRateEntries } from '../api/client';
import {
  aggregateOutputByUnit,
  calculateRowAmount,
  DEFAULT_CONFIDENCE_THRESHOLD,
  formatWorkerLabel,
  fieldNeedsReview,
  rowNeedsReview,
} from '../utils/formatters';

interface NewWorkerInput {
  name: string;
  code: string;
  role?: string;
  joinedDate: string;
  active: boolean;
}

interface UpdateWorkerInput {
  name: string;
  code: string;
  role?: string;
  joinedDate: string;
  active: boolean;
}

type WorkerDetailOrigin = 'home' | 'workers';

interface AppContextType {
  // Navigation
  activeView: AppView;
  setActiveView: (view: AppView) => void;
  selectedWorkerId: string | null;
  setSelectedWorkerId: (id: string | null) => void;
  workerDetailOrigin: WorkerDetailOrigin;
  selectedPageId: string | null;
  setSelectedPageId: (id: string | null) => void;
  activeRowId: string | null;
  setActiveRowId: (id: string | null) => void;
  openWorkerDetail: (workerId: string, origin?: WorkerDetailOrigin) => void;
  openReviewPage: (pageId?: string) => void;

  // Configurations
  currency: CurrencyConfig;
  updateCurrency: (config: Partial<CurrencyConfig>) => void;
  dateFormat: DateFormat;
  updateDateFormat: (format: DateFormat) => void;
  period: PeriodConfig;
  updatePeriod: (config: Partial<PeriodConfig>) => void;
  fieldDefinitions: FieldDefinition[];
  updateFieldDefinitions: (fields: FieldDefinition[]) => void;
  addFieldDefinition: (field: Omit<FieldDefinition, 'id'>) => void;
  deleteFieldDefinition: (id: string) => void;
  rateTable: RateEntry[];
  updateRateTable: (rates: RateEntry[]) => void;
  addRateEntry: (entry: Omit<RateEntry, 'id'>) => void;
  deleteRateEntry: (id: string) => void;
  ocrLanguage: 'en' | 'zh';
  setOcrLanguage: (lang: 'en' | 'zh') => void;
  confidenceThreshold: number;
  updateConfidenceThreshold: (threshold: number) => void;

  // Derived & Single-Source Data
  workers: Worker[];
  activeWorkers: Worker[];
  pages: ScannedPage[];
  historyPeriods: HistoryPeriod[];

  // Worker CRUD & History Checks
  addWorker: (input: NewWorkerInput) => WorkerProfile;
  updateWorker: (workerId: string, input: UpdateWorkerInput) => void;
  deleteWorker: (workerId: string) => boolean;
  hasSettlementHistory: (workerId: string) => boolean;

  // Operations
  approvePage: (pageId: string) => void;
  updateRowField: (pageId: string, rowId: string, fieldKey: string, newValue: string | number) => void;
  /** 人看过这一格、认可模型读的。不改值,也不改置信度。 */
  confirmRowField: (pageId: string, rowId: string, fieldKey: string) => void;
  updateRowNote: (pageId: string, rowId: string, noteKey: string, val: string) => void;
  addRow: (pageId: string) => void;
  deleteRow: (pageId: string, rowId: string) => void;
  toggleWorkerPaid: (workerId: string) => void;
  addNewScannedUpload: (workerId: string, notebookLabel: string, rows?: RecognitionRow[], imageUrl?: string) => string;

  // Computations (all derived from single source of truth)
  runningTotal: number;
  stillToPay: number;
  totalPagesCount: number;
  flaggedPagesCount: number;
  submittedWorkersCount: number;
  readyWorkersCount: number;
  paidWorkersCount: number;
  flaggedPages: ScannedPage[];
  activePage: ScannedPage | undefined;
  activeWorker: Worker | undefined;
}

const AVATAR_PALETTE = [
  'bg-[var(--brand-600)] text-white',
];

const AppContext = createContext<AppContextType | undefined>(undefined);

function deriveWorkerFromPages(
  profile: WorkerProfile,
  pages: ScannedPage[],
  rateTable: RateEntry[]
): Worker {
  const workerPages = pages.filter(p => p.workerId === profile.id);
  let unpricedRows = 0;
  const totalPages = workerPages.length;
  const flaggedPagesCount = workerPages.filter(p => p.status === 'flagged').length;
  const approvedPagesCount = workerPages.filter(p => p.status === 'approved').length;

  let totalAmount = 0;
  const rawEntries: Array<{ unit: string; qty: number }> = [];

  workerPages.forEach(page => {
    page.rows.forEach(row => {
      const qty = Number(row.fields['qty']?.value) || 0;
      const unit = String(row.fields['unit']?.value || 'pc');
      rawEntries.push({ unit, qty });
      const { amount } = calculateRowAmount(row, rateTable);
      // 算不出来的行不计入合计,也不当成 0 —— 它要被人看见,
      // 而不是默默让这个工人少拿钱(deriveWorkerFromPages 的调用方
      // 会把 unpricedRows 显示出来)。
      if (amount !== null) totalAmount += amount;
      else unpricedRows += 1;
    });
  });

  const roundedAmount = Number(totalAmount.toFixed(4));

  let status: WorkerStatus;
  if (totalPages === 0) {
    status = 'not_in';
  } else if (flaggedPagesCount > 0) {
    status = 'to_check';
  } else if (profile.paid && roundedAmount > 0 && approvedPagesCount > 0) {
    status = 'paid';
  } else {
    status = 'ready';
  }

  return {
    ...profile,
    status,
    totalPages,
    flaggedPagesCount,
    approvedPagesCount,
    outputByUnit: aggregateOutputByUnit(rawEntries),
    totalAmount: roundedAmount,
  };
}

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  // Navigation
  const [activeView, setActiveView] = useState<AppView>('home');
  const [selectedWorkerId, setSelectedWorkerId] = useState<string | null>(null);
  const [workerDetailOrigin, setWorkerDetailOrigin] = useState<WorkerDetailOrigin>('workers');
  const [selectedPageId, setSelectedPageId] = useState<string | null>('p_0031');
  const [activeRowId, setActiveRowId] = useState<string | null>('r_2');

  // Configs
  const [currency, setCurrency] = useState<CurrencyConfig>(initialCurrency);
  const [dateFormat, setDateFormat] = useState<DateFormat>(initialDateFormat);
  const [period, setPeriod] = useState<PeriodConfig>(initialPeriod);
  const [fieldDefinitions, setFieldDefinitions] = useState<FieldDefinition[]>(initialFieldDefinitions);
  const [rateTable, setRateTable] = useState<RateEntry[]>(initialRateTable);
  /**
   * 中文 → 界面显示名,服务端发来(`/api/config`)。
   *
   * 服务没起、或者静态演示站没有后端时它是空的:查不到就原样显示,
   * 不编一个译名出来。宁可少一行小字,也不要显示一个服务端其实不认的词。
   */
  const [glossary, setGlossary] = useState<Glossary>(initialGlossary);
  const [ocrLanguage, setOcrLanguage] = useState<'en' | 'zh'>('zh');
  const [confidenceThreshold, setConfidenceThreshold] = useState<number>(DEFAULT_CONFIDENCE_THRESHOLD);

  /**
   * 工价表以**识别服务**为准,不以界面里的那份为准。
   *
   * 这之前 `rateTable` 一直是 `initialRateTable`,从来没人去服务端取过
   * ——`toRateEntries` 写好了却没地方调用。于是 Settings 里显示一张价目表,
   * 结算时服务按另一张算钱,两张对不上也没人看得出来。工钱算错最难查的
   * 就是这种:**两处真相**,而出错的那处恰恰没人盯着。
   *
   * 服务没起就退回示例表(克隆下来不开后端也能看见界面),
   * 但那张表的数字和 rates.example.csv 是同一份,不会凭空多出个价来。
   */
  useEffect(() => {
    // 静态演示站没有后端,别去敲它(同 Sidebar 里那条):
    // 请求必然失败,控制台留下 ERR_CONNECTION_REFUSED,看着像坏了。
    if (import.meta.env.VITE_DEMO === '1' && !import.meta.env.VITE_API_BASE) return;
    let cancelled = false;
    getConfig('product', 'en')
      .then(cfg => {
        if (cancelled) return;
        setRateTable(toRateEntries(cfg));
        setGlossary(cfg.glossary ?? {});
      })
      .catch(() => { /* 服务没起:留着示例表,ScanStatusNotice 会告诉用户连不上 */ });
    return () => { cancelled = true; };
  }, []);

  // Single Source of Truth State: workerProfiles + scanned pages + historyPeriods
  const [workerProfiles, setWorkerProfiles] = useState<WorkerProfile[]>(initialWorkers);
  const [pages, setPages] = useState<ScannedPage[]>(initialScannedPages);
  const [historyPeriods] = useState<HistoryPeriod[]>(initialHistoryPeriods);

  // Derived Workers
  const workers = useMemo(() => {
    return workerProfiles.map(profile => deriveWorkerFromPages(profile, pages, rateTable));
  }, [workerProfiles, pages, rateTable]);

  const activeWorkers = useMemo(() => {
    return workers.filter(w => w.active);
  }, [workers]);

  const activeWorkerIds = useMemo(() => {
    return new Set(activeWorkers.map(w => w.id));
  }, [activeWorkers]);

  const flaggedPages = useMemo(() => {
    return pages.filter(p => p.status === 'flagged' && activeWorkerIds.has(p.workerId));
  }, [pages, activeWorkerIds]);

  const flaggedPagesCount = flaggedPages.length;

  const totalPagesCount = useMemo(() => {
    return activeWorkers.reduce((sum, w) => sum + w.totalPages, 0);
  }, [activeWorkers]);

  const runningTotal = useMemo(() => {
    const sum = activeWorkers.reduce((total, w) => total + w.totalAmount, 0);
    return Number(sum.toFixed(4));
  }, [activeWorkers]);

  // Remaining unpaid total across active workers
  const stillToPay = useMemo(() => {
    const sum = activeWorkers
      .filter(w => w.status !== 'paid')
      .reduce((total, w) => total + w.totalAmount, 0);
    return Number(sum.toFixed(4));
  }, [activeWorkers]);

  const submittedWorkersCount = useMemo(() => {
    return activeWorkers.filter(w => w.status !== 'not_in').length;
  }, [activeWorkers]);

  const readyWorkersCount = useMemo(() => {
    return activeWorkers.filter(w => w.status === 'ready').length;
  }, [activeWorkers]);

  const paidWorkersCount = useMemo(() => {
    return activeWorkers.filter(w => w.status === 'paid').length;
  }, [activeWorkers]);

  const activePage = useMemo(() => {
    return pages.find(p => p.pageId === selectedPageId) || pages[0];
  }, [pages, selectedPageId]);

  const activeWorker = useMemo(() => {
    if (selectedWorkerId) {
      return workers.find(w => w.id === selectedWorkerId);
    }
    if (activePage) {
      return workers.find(w => w.id === activePage.workerId);
    }
    return workers[0];
  }, [workers, selectedWorkerId, activePage]);

  // Update confidence threshold & re-evaluate page statuses against new threshold
  const updateConfidenceThreshold = (newThreshold: number) => {
    const clamped = Math.min(0.95, Math.max(0.50, Number(newThreshold.toFixed(2))));
    setConfidenceThreshold(clamped);
    setPages(prev =>
      prev.map(p => {
        const hasLow = p.rows.some(row => rowNeedsReview(row, clamped));
        return {
          ...p,
          status: hasLow ? ('flagged' as const) : ('approved' as const),
        };
      })
    );
  };

  // Worker CRUD & History Check
  const hasSettlementHistory = (workerId: string): boolean => {
    const inHistory = historyPeriods.some(hp =>
      hp.workerSummaries.some(ws => ws.workerId === workerId)
    );
    const inCurrentPages = pages.some(p => p.workerId === workerId);
    return inHistory || inCurrentPages;
  };

  const addWorker = (input: NewWorkerInput): WorkerProfile => {
    const newId = `w_${Date.now().toString(36)}`;
    const colorClass = AVATAR_PALETTE[workerProfiles.length % AVATAR_PALETTE.length];
    const newProfile: WorkerProfile = {
      id: newId,
      name: input.name.trim(),
      code: input.code.trim(),
      role: input.role?.trim() || undefined,
      joinedDate: input.joinedDate,
      active: input.active,
      avatarColor: colorClass,
      paid: false,
    };
    setWorkerProfiles(prev => [...prev, newProfile]);
    return newProfile;
  };

  const updateWorker = (workerId: string, input: UpdateWorkerInput) => {
    const cleanName = input.name.trim();
    const cleanCode = input.code.trim();
    const label = formatWorkerLabel(cleanName, cleanCode);

    setWorkerProfiles(prev =>
      prev.map(w => {
        if (w.id !== workerId) return w;
        return {
          ...w,
          name: cleanName,
          code: cleanCode,
          role: input.role?.trim() || undefined,
          joinedDate: input.joinedDate,
          active: input.active,
        };
      })
    );

    setPages(prev =>
      prev.map(p => (p.workerId === workerId ? { ...p, workerName: label } : p))
    );
  };

  const deleteWorker = (workerId: string): boolean => {
    if (hasSettlementHistory(workerId)) {
      return false;
    }
    setWorkerProfiles(prev => prev.filter(w => w.id !== workerId));
    if (selectedWorkerId === workerId) {
      setSelectedWorkerId(null);
    }
    return true;
  };

  // Helpers
  const openWorkerDetail = (workerId: string, origin: WorkerDetailOrigin = 'workers') => {
    setSelectedWorkerId(workerId);
    setWorkerDetailOrigin(origin);
    setActiveView('worker-detail');
  };

  const openReviewPage = (pageId?: string) => {
    if (pageId) {
      setSelectedPageId(pageId);
    } else if (flaggedPages.length > 0) {
      setSelectedPageId(flaggedPages[0].pageId);
    } else if (pages.length > 0) {
      setSelectedPageId(pages[0].pageId);
    }
    setActiveView('review');
  };

  const approvePage = (pageId: string) => {
    const updatedPages: ScannedPage[] = pages.map(p => {
      if (p.pageId === pageId) {
        // 整页签字 = 「这一页我通读过」。还没单独处理的格子一并认可,
        // 但**标成 `'page'`**:那是通读带过的,不是逐格看过的。
        //
        // ⚠️ 以前这里是 `{...v, confidence: 1.0}` —— 把**整页每一格**的
        // 置信度刷成 1.0。那不是「人核过了」,那是把模型的测量全抹了:
        // 一页签完,谁也说不出模型原来在哪几格没把握、后来对不对。
        // 偏偏整个风险-覆盖分析就是靠这个数。而且刷完之后那些问号
        // **还在**(问号看的是「要不要复核」,不是置信度),
        // 所以它连自己想干的事都没干成。
        //
        // **只认可被标出来的那些格子。** 自动通过的格子不该多出一条
        // 「人认可过」的记录 —— 没有人逐格看过它们,记上就是替人说话。
        // 这样一来 `confirmed` 的含义是精确的:**人处理掉的标记**,
        // 而自动通过的格子保持原样,统计的时候两类分得干干净净。
        const verifiedRows = p.rows.map(r => ({
          ...r,
          fields: Object.fromEntries(
            Object.entries(r.fields).map(([k, v]) =>
              fieldNeedsReview(r, k, confidenceThreshold)
                ? [k, { ...v, confirmed: true, confirmedVia: 'page' as const }]
                : [k, v]
            )
          ),
        }));
        return {
          ...p,
          status: 'approved' as const,
          rows: verifiedRows,
        };
      }
      return p;
    });

    setPages(updatedPages);

    const remainingFlagged = updatedPages.filter(
      p => p.status === 'flagged' && activeWorkerIds.has(p.workerId)
    );
    if (remainingFlagged.length > 0) {
      setSelectedPageId(remainingFlagged[0].pageId);
      if (remainingFlagged[0].rows.length > 0) {
        setActiveRowId(remainingFlagged[0].rows[0].rowId);
      }
    } else {
      setActiveView('home');
    }
  };

  const updateRowField = (
    pageId: string,
    rowId: string,
    fieldKey: string,
    newValue: string | number
  ) => {
    setPages(prev =>
      prev.map(p => {
        if (p.pageId !== pageId) return p;

        const updatedRows = p.rows.map(r => {
          if (r.rowId !== rowId) return r;
          // 人在对账屏上看到的、改的,都是**账上原本的中文** —— 他手里
          // 拿的是中文的纸。所以写进 `raw`,英文那行当场由词汇表算出来。
          //
          // 以前这里只写 `value`,`raw` 整个丢掉。后果有两层:
          //   · 底下那行英文小字直接消失,改完就再也对不上了
          //   · 查价拿的是 `value`,而人写进去的是中文 —— 整行「没有工价」
          // 根子是把译文当成了和原文并列的另一份数据。
          // **译文是原文的函数**:只存原文,译文算出来。
          const typed = String(newValue);
          const shown = glossary[fieldKey]?.[typed] ?? typed;
          const prev = r.fields[fieldKey];
          return {
            ...r,
            fields: {
              ...r.fields,
              [fieldKey]: {
                ...prev,
                value: typeof newValue === 'number' ? newValue : shown,
                raw: typed,
                // ⚠️ 模型原来的把握**原样留着**,不刷成 1.0。
                // 人改对了一格,不代表模型当时有把握 —— 恰恰相反,
                // 那是模型读错的证据。刷成 1.0 等于把这个证据抹掉,
                // 而风险-覆盖那套分析就是靠它活的。
                confidence: prev?.confidence ?? 0,
                isEdited: true,
                confirmed: false,
                confirmedVia: undefined,
              },
            },
          };
        });

        const hasLow = updatedRows.some(row => rowNeedsReview(row, confidenceThreshold));

        return {
          ...p,
          status: hasLow ? ('flagged' as const) : ('approved' as const),
          rows: updatedRows,
        };
      })
    );
  };

  /**
   * 人看了这一格,认可模型读的,一个字没改。
   *
   * 这件事以前没有名字。想让一个问号消失,只能点进编辑框再点出来 ——
   * 那会走 `updateRowField`,**记成一次编辑**,还顺手把置信度刷成 1.0。
   * 于是「模型读对了」被存成了「人改过」,两件完全相反的事存成了同一样。
   *
   * 现在它是一个明说的动作,而且**一个字都不改**:值不动,`confidence`
   * 不动(那是模型的测量,不是人的意见),只多记一条「有人看过并认可」。
   */
  const confirmRowField = (pageId: string, rowId: string, fieldKey: string) => {
    setPages(prev =>
      prev.map(p => {
        if (p.pageId !== pageId) return p;
        const updatedRows = p.rows.map(r => {
          if (r.rowId !== rowId) return r;
          const f = r.fields[fieldKey];
          if (!f) return r;
          return {
            ...r,
            fields: { ...r.fields, [fieldKey]: { ...f, confirmed: true, confirmedVia: 'cell' as const } },
          };
        });
        const hasLow = updatedRows.some(row => rowNeedsReview(row, confidenceThreshold));
        return { ...p, status: hasLow ? ('flagged' as const) : ('approved' as const), rows: updatedRows };
      })
    );
  };

  const updateRowNote = (
    pageId: string,
    rowId: string,
    noteKey: string,
    val: string
  ) => {
    setPages(prev =>
      prev.map(p => {
        if (p.pageId !== pageId) return p;
        return {
          ...p,
          rows: p.rows.map(r => {
            if (r.rowId !== rowId) return r;
            return {
              ...r,
              notes: {
                ...r.notes,
                [noteKey]: val,
              },
            };
          }),
        };
      })
    );
  };

  const addRow = (pageId: string) => {
    const newRowId = `r_${Date.now()}`;
    const newRow: RecognitionRow = {
      rowId: newRowId,
      boundingBox: { x: 0.08, y: 0.62, w: 0.84, h: 0.08 },
      // 人手加的行:空着,置信度 0,并且标成 isEdited。
      // 原来这里预填了「防潮垫 黑 10 pc」且 confidence 全给 1.0 ——
      // 那是在拿**人填的东西冒充模型读出来的东西**,而且是最高分的那种。
      // 自动通过率是按置信度统计的,这样加一行就等于往里掺一个满分样本。
      fields: {
        date: { value: '', confidence: 0, isEdited: true },
        item: { value: '', confidence: 0, isEdited: true },
        colour: { value: '', confidence: 0, isEdited: true },
        qty: { value: '', confidence: 0, isEdited: true },
        unit: { value: '', confidence: 0, isEdited: true },
      },
      notes: {
        batch: '',
        qc: '',
      },
    };

    setPages(prev =>
      prev.map(p => (p.pageId === pageId ? { ...p, rows: [...p.rows, newRow] } : p))
    );
    setActiveRowId(newRowId);
  };

  const deleteRow = (pageId: string, rowId: string) => {
    setPages(prev =>
      prev.map(p => {
        if (p.pageId !== pageId) return p;
        const filtered = p.rows.filter(r => r.rowId !== rowId);
        const hasLow = filtered.some(row => rowNeedsReview(row, confidenceThreshold));
        return {
          ...p,
          status: hasLow ? ('flagged' as const) : ('approved' as const),
          rows: filtered,
        };
      })
    );
  };

  const toggleWorkerPaid = (workerId: string) => {
    const derived = workers.find(w => w.id === workerId);
    if (!derived) return;

    if (!derived.paid && (derived.totalAmount <= 0 || derived.approvedPagesCount === 0)) {
      return;
    }

    setWorkerProfiles(prev =>
      prev.map(w => {
        if (w.id !== workerId) return w;
        const willBePaid = !w.paid;
        return {
          ...w,
          paid: willBePaid,
          paidAt: willBePaid ? new Date().toISOString().replace('T', ' ').slice(0, 16) : undefined,
        };
      })
    );
  };

  const updateCurrency = (config: Partial<CurrencyConfig>) => {
    setCurrency(prev => ({ ...prev, ...config }));
  };

  const updateDateFormat = (format: DateFormat) => {
    setDateFormat(format);
  };

  const updatePeriod = (config: Partial<PeriodConfig>) => {
    setPeriod(prev => ({ ...prev, ...config }));
  };

  const updateFieldDefinitions = (fields: FieldDefinition[]) => {
    setFieldDefinitions(fields);
  };

  const addFieldDefinition = (field: Omit<FieldDefinition, 'id'>) => {
    const newDef: FieldDefinition = {
      ...field,
      id: `f_${Date.now()}`,
    };
    setFieldDefinitions(prev => [...prev, newDef]);
  };

  const deleteFieldDefinition = (id: string) => {
    setFieldDefinitions(prev => prev.filter(f => f.id !== id));
  };

  const updateRateTable = (rates: RateEntry[]) => {
    setRateTable(rates);
  };

  const addRateEntry = (entry: Omit<RateEntry, 'id'>) => {
    const newEntry: RateEntry = {
      ...entry,
      id: `rate_${Date.now()}`,
    };
    setRateTable(prev => [...prev, newEntry]);
  };

  const deleteRateEntry = (id: string) => {
    setRateTable(prev => prev.filter(r => r.id !== id));
  };

  const addNewScannedUpload = (
    workerId: string,
    notebookLabel: string,
    customRows?: RecognitionRow[],
    scannedImageUrl?: string
  ): string => {
    const newPageId = `p_${Date.now().toString().slice(-4)}`;
    const profile = workerProfiles.find(w => w.id === workerId);
    const workerName = profile ? formatWorkerLabel(profile.name, profile.code) : 'Worker';

    // 没有识别结果就是没有,**不拿编好的两行顶上**。
    // 原来这里在 customRows 缺席时塞进「防潮垫 75 pc / Quilted pouch 40 pc」,
    // 还带着 0.95 的置信度 —— 识别一旦失败,界面上反而会多出两行看着
    // 挺像样的假账。现在落到这里就是一页空的,人一眼看得出不对。
    const defaultRows: RecognitionRow[] = customRows || [];

    const hasLow = defaultRows.some(r => rowNeedsReview(r, confidenceThreshold));

    const newPage: ScannedPage = {
      pageId: newPageId,
      workerId,
      workerName,
      notebookLabel: notebookLabel || `${workerName} - new scan`,
      imageUrl: scannedImageUrl || '',
      status: hasLow ? 'flagged' : 'approved',
      scannedAt: new Date().toISOString().replace('T', ' ').slice(0, 16),
      rows: defaultRows,
    };

    setPages(prev => [newPage, ...prev]);
    if (hasLow) {
      setWorkerProfiles(prev =>
        prev.map(w => (w.id === workerId ? { ...w, paid: false, paidAt: undefined } : w))
      );
    }
    setSelectedPageId(newPageId);
    if (defaultRows.length > 0) {
      setActiveRowId(defaultRows[0].rowId);
    }
    setActiveView('review');

    return newPageId;
  };

  return (
    <AppContext.Provider
      value={{
        activeView,
        setActiveView,
        selectedWorkerId,
        setSelectedWorkerId,
        workerDetailOrigin,
        selectedPageId,
        setSelectedPageId,
        activeRowId,
        setActiveRowId,
        openWorkerDetail,
        openReviewPage,

        currency,
        updateCurrency,
        dateFormat,
        updateDateFormat,
        period,
        updatePeriod,
        fieldDefinitions,
        updateFieldDefinitions,
        addFieldDefinition,
        deleteFieldDefinition,
        rateTable,
        updateRateTable,
        addRateEntry,
        deleteRateEntry,
        ocrLanguage,
        setOcrLanguage,
        confidenceThreshold,
        updateConfidenceThreshold,

        workers,
        activeWorkers,
        pages,
        historyPeriods,

        addWorker,
        updateWorker,
        deleteWorker,
        hasSettlementHistory,

        approvePage,
        updateRowField,
        confirmRowField,
        updateRowNote,
        addRow,
        deleteRow,
        toggleWorkerPaid,
        addNewScannedUpload,

        runningTotal,
        stillToPay,
        totalPagesCount,
        flaggedPagesCount,
        submittedWorkersCount,
        readyWorkersCount,
        paidWorkersCount,
        flaggedPages,
        activePage,
        activeWorker,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useApp = () => {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error('useApp must be used within an AppProvider');
  }
  return context;
};
