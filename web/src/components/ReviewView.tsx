import React, { useState, useRef, useMemo } from 'react';
import {
  ZoomIn,
  ZoomOut,
  RotateCcw,
  CheckCircle2,
  Plus,
  Trash2,
  ChevronLeft,
  ChevronRight,
  Info,
  SlidersHorizontal,
  Camera,
  PenLine,
  Monitor,
  Check,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import {
  calculateRowAmount,
  fieldNeedsReview,
  formatCurrency,
  formatDate,
  isLowConfidence,
  rowNeedsReview,
} from '../utils/formatters';

export const ReviewView: React.FC = () => {
  const {
    activePage,
    pages,
    selectedPageId,
    setSelectedPageId,
    activeRowId,
    setActiveRowId,
    approvePage,
    updateRowField,
    confirmRowField,
    updateRowNote,
    addRow,
    deleteRow,
    currency,
    dateFormat,
    rateTable,
    confidenceThreshold,
    flaggedPages,
    setActiveView,
  } = useApp();

  // Zoom & Pan state for the scanned notebook image
  const [zoomLevel, setZoomLevel] = useState<number>(1);
  const [showNotesColumn, setShowNotesColumn] = useState<boolean>(false);
  const [activeEditingCell, setActiveEditingCell] = useState<{
    rowId: string;
    fieldKey: string;
  } | null>(null);

  const containerRef = useRef<HTMLDivElement>(null);

  const handleZoomIn = () => setZoomLevel(prev => Math.min(prev + 0.25, 2.5));
  const handleZoomOut = () => setZoomLevel(prev => Math.max(prev - 0.25, 0.75));
  const handleResetZoom = () => setZoomLevel(1);

  if (!activePage) {
    return (
      <div className="flex-1 flex items-center justify-center bg-[var(--surface-page)] p-4">
        <div className="text-center p-8 bg-white border border-neutral-200 rounded-xl max-w-sm w-full">
          <CheckCircle2 className="w-10 h-10 text-[var(--brand-600)] mx-auto mb-3" />
          <h2 className="text-base font-semibold text-neutral-900">
            No pages awaiting review
          </h2>
          <p className="text-xs text-neutral-500 mt-1">
            All submitted notebook pages have been approved.
          </p>
          <button
            onClick={() => setActiveView('home')}
            className="mt-4 px-4 py-2.5 min-h-[44px] text-xs font-medium text-white bg-[var(--brand-600)] hover:bg-[var(--brand-700)] rounded-lg"
          >
            Return to This period
          </button>
        </div>
      </div>
    );
  }

  // Calculate page total
  const pageTotal = useMemo(() => {
    return activePage.rows.reduce((sum, row) => {
      const { amount } = calculateRowAmount(row, rateTable);
      // 算不出钱的行不计入页合计 —— 它不是 0,是「还不知道」
      return sum + (amount ?? 0);
    }, 0);
  }, [activePage.rows, rateTable]);

  // Count low-confidence rows on this page
  const flaggedRowsCount = activePage.rows.filter(row =>
    rowNeedsReview(row, confidenceThreshold)
  ).length;

  /**
   * 这一页还剩几格没处理 —— 既没改、也没认可,而机器标了要人看。
   *
   * 按**格**数,不按行数:一行里有五格,其中一格存疑和五格全存疑
   * 要做的事差着五倍,而页脚上那句话是给人估工作量的。
   */
  const unresolvedCount = useMemo(
    () =>
      activePage.rows.reduce(
        (n, row) =>
          n + Object.keys(row.fields).filter(k => fieldNeedsReview(row, k, confidenceThreshold)).length,
        0
      ),
    [activePage, confidenceThreshold]
  );

  /**
   * 两本账的列不一样:颜色账是 日/品类/数量/单位/颜色,产品账是
   * 月日/品类/规格/数量/单价 —— **产品账根本没有颜色这一列**。
   *
   * 这张表原先是照着颜色账写死的,于是扫产品账的时候,每一行品类
   * 后面都吊着一个空的颜色格,占位符写着 "Variant",表头也一直挂着
   * "· colour"。界面在问一个这本账上不存在的问题。
   *
   * 规矩:**这一页里没有任何一行填着这个字段,就不显示这一列。**
   * 比照着 schema 硬切更稳 —— 空列该消失,不管它为什么空。
   */
  const pageHasColour = activePage.rows.some(
    row => String(row.fields['colour']?.value ?? '').trim() !== ''
  );

  /**
   * 整本账是同一样东西的时候,品类属于这一页,不属于每一行。
   *
   * 颜色账上不写品类(本子封面上写了,行里省掉),服务端从工价表反推一个
   * 出来,每一行都带着它。照着每行显示,等于把**同一个假设说十三遍** ——
   * 十三个 ASSUMED 的标摞在一列里,行还被撑高一截。
   *
   * 所以:整页的品类格全是推出来的、而且推的是同一样东西,就提到页眉上
   * 说一次,行里那一列不要了。和上面空颜色列那条是同一个路子 ——
   * **账本没按行记的东西,界面就别按行摆。**
   */
  const assumedItem = (() => {
    const rows = activePage.rows;
    if (!rows.length) return null;
    const first = rows[0].fields['item'];
    if (first?.source !== 'page') return null;
    const label = String(first.raw ?? first.value ?? '').trim();
    if (!label) return null;
    const same = rows.every(
      r =>
        r.fields['item']?.source === 'page' &&
        String(r.fields['item']?.raw ?? r.fields['item']?.value ?? '').trim() === label
    );
    if (!same) return null;
    const gloss = String(first.value ?? '').trim();
    return { label, gloss: gloss && gloss !== label ? gloss : '' };
  })();

  // Navigation between pages
  const currentIndex = pages.findIndex(p => p.pageId === selectedPageId);
  const prevPage = currentIndex > 0 ? pages[currentIndex - 1] : null;
  const nextPage = currentIndex < pages.length - 1 ? pages[currentIndex + 1] : null;

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden bg-[var(--surface-page)]">
      {/* Top Header & Page Selector Bar */}
      <header className="px-4 md:px-6 py-2.5 md:h-14 border-b border-neutral-200/80 bg-white flex flex-wrap items-center justify-between gap-2 shrink-0 select-none">
        <div className="flex items-center gap-2 md:gap-4 min-w-0">
          <button
            onClick={() => setActiveView('home')}
            className="text-xs text-neutral-500 hover:text-neutral-900 flex items-center gap-1 font-medium min-h-[44px] md:min-h-0 px-1 cursor-pointer shrink-0"
          >
            <ChevronLeft className="w-4 h-4" />
            <span className="hidden sm:inline">This period</span>
          </button>

          <span className="text-neutral-300 hidden sm:inline">|</span>

          {/* Current Page Identity */}
          <div className="flex items-center gap-2 min-w-0 flex-wrap">
            <span className="font-semibold text-xs md:text-sm text-neutral-900 truncate">
              {activePage.notebookLabel || activePage.pageId}
            </span>
            <span className="text-xs text-neutral-500 font-medium shrink-0">
              ({activePage.workerName})
            </span>

            {activePage.sample && (
              <span className="text-[11px] font-semibold text-neutral-700 bg-neutral-200 px-2 py-0.5 rounded border border-neutral-300 shrink-0">
                Sample data
              </span>
            )}

            {activePage.status === 'flagged' ? (
              <span className="text-[11px] font-semibold text-[var(--status-check)] bg-[var(--status-check-bg)] px-2 py-0.5 rounded border border-[var(--status-check-border)] shrink-0">
                {flaggedRowsCount} flagged {flaggedRowsCount === 1 ? 'row' : 'rows'}
              </span>
            ) : (
              <span className="text-[11px] font-medium text-[var(--brand-700)] bg-[var(--brand-50)] px-2 py-0.5 rounded border border-[var(--brand-600)]/20 flex items-center gap-1 shrink-0">
                <CheckCircle2 className="w-3 h-3 text-[var(--brand-600)]" />
                Approved
              </span>
            )}
          </div>
        </div>

        {/* Page Switcher controls */}
        <div className="flex items-center gap-2 ml-auto">
          <div className="flex items-center gap-1 text-xs text-neutral-500">
            <span className="hidden sm:inline">Page</span>
            <select
              value={selectedPageId || ''}
              onChange={e => setSelectedPageId(e.target.value)}
              className="bg-neutral-50 border border-neutral-200 rounded px-2 py-1.5 min-h-[40px] md:min-h-0 text-xs font-medium text-neutral-800 focus:outline-none max-w-[170px] sm:max-w-none"
            >
              {pages.map((p, idx) => (
                <option key={p.pageId} value={p.pageId}>
                  {p.notebookLabel || `Page ${idx + 1}`} ({p.status === 'flagged' ? 'Flagged' : 'OK'})
                </option>
              ))}
            </select>
            <span className="hidden md:inline">of {pages.length}</span>
          </div>

          <div className="flex items-center gap-0.5">
            <button
              disabled={!prevPage}
              onClick={() => prevPage && setSelectedPageId(prevPage.pageId)}
              className="min-w-[40px] min-h-[40px] md:min-w-0 md:min-h-0 md:p-1.5 flex items-center justify-center rounded text-neutral-500 hover:text-neutral-900 disabled:opacity-30 cursor-pointer"
              title="Previous page"
              aria-label="Previous page"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button
              disabled={!nextPage}
              onClick={() => nextPage && setSelectedPageId(nextPage.pageId)}
              className="min-w-[40px] min-h-[40px] md:min-w-0 md:min-h-0 md:p-1.5 flex items-center justify-center rounded text-neutral-500 hover:text-neutral-900 disabled:opacity-30 cursor-pointer"
              title="Next page"
              aria-label="Next page"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      {/* Mobile-only banner above photo */}
      <div className="md:hidden px-4 py-2 bg-neutral-100 border-b border-neutral-200 text-[11px] text-neutral-600 flex items-center gap-2 shrink-0">
        <Monitor className="w-3.5 h-3.5 text-neutral-500 shrink-0" />
        <span>For side-by-side checking, open on a tablet or desktop.</span>
      </div>

      {/* Main Split-Screen Workspace (Mobile: vertical scroll with photo top, cards below; Tablet/Desktop: 44%/56% side-by-side) */}
      <div className="flex-1 flex flex-col md:flex-row overflow-y-auto md:overflow-hidden">
        {/* ================= LEFT / TOP: SCANNED NOTEBOOK PHOTO ================= */}
        <section className="w-full md:w-[44%] h-[40vh] md:h-auto shrink-0 md:shrink border-b md:border-b-0 md:border-r border-neutral-200/80 bg-neutral-900 flex flex-col overflow-hidden relative">
          {/* Photo Toolbar */}
          <div className="h-11 md:h-10 px-3 md:px-4 bg-neutral-900/90 border-b border-neutral-800 flex items-center justify-between text-neutral-300 text-xs shrink-0 select-none z-10">
            <div className="flex items-center gap-2 min-w-0">
              <span className="text-[11px] text-neutral-400 shrink-0">Scanned ledger sheet</span>
              <span className="text-neutral-600 hidden sm:inline">·</span>
              <span className="text-[11px] text-[var(--status-check-border)] hidden sm:inline truncate">
                Amber boxes mark fields the recognition model was less than {Math.round(confidenceThreshold * 100)}% confident about.
              </span>
            </div>

            {/* Zoom Controls */}
            <div className="flex items-center gap-1 bg-neutral-800/80 rounded px-1 py-0.5 border border-neutral-700 shrink-0">
              <button
                onClick={handleZoomOut}
                className="min-w-[36px] min-h-[36px] md:min-w-0 md:min-h-0 md:p-1 flex items-center justify-center hover:text-white rounded cursor-pointer"
                title="Zoom out"
                aria-label="Zoom out"
              >
                <ZoomOut className="w-3.5 h-3.5" />
              </button>
              <span className="text-[10px] font-mono tabular-nums px-1 text-neutral-300">
                {Math.round(zoomLevel * 100)}%
              </span>
              <button
                onClick={handleZoomIn}
                className="min-w-[36px] min-h-[36px] md:min-w-0 md:min-h-0 md:p-1 flex items-center justify-center hover:text-white rounded cursor-pointer"
                title="Zoom in"
                aria-label="Zoom in"
              >
                <ZoomIn className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={handleResetZoom}
                className="min-w-[36px] min-h-[36px] md:min-w-0 md:min-h-0 md:p-1 flex items-center justify-center hover:text-white rounded cursor-pointer"
                title="Reset zoom"
                aria-label="Reset zoom"
              >
                <RotateCcw className="w-3 h-3" />
              </button>
            </div>
          </div>

          {/* Photo Viewport Container */}
          <div
            ref={containerRef}
            className="flex-1 overflow-auto flex items-start md:items-center justify-center p-3 md:p-4 bg-neutral-950 select-none cursor-crosshair touch-pinch-zoom"
          >
            <div
              className="relative inline-block transition-transform duration-150 origin-top-left"
              style={{
                transform: `scale(${zoomLevel})`,
              }}
            >
              {/* 示例页背后没有照片。与其摆一张装饰图冒充扫描件,不如留一块
                  写明白的占位板 —— 看见它就知道右边那几行不是模型读出来的。 */}
              {activePage.imageUrl ? (
                <img
                  src={activePage.imageUrl}
                  alt="Scanned notebook handwritten log"
                  referrerPolicy="no-referrer"
                  className="max-w-[540px] w-full object-contain rounded shadow-2xl block border border-neutral-800"
                />
              ) : (
                <div className="max-w-[540px] w-[540px] aspect-[3/4] rounded border border-dashed border-neutral-700 bg-neutral-900 flex flex-col items-center justify-center gap-2 px-8 text-center">
                  <span className="text-neutral-400 text-sm font-medium">No photograph</span>
                  <span className="text-neutral-500 text-xs leading-relaxed">
                    This is sample data shipped with the app, not recognition output.
                    Scan a notebook page and the photograph it was read from appears here.
                  </span>
                </div>
              )}

              {/* Bounding Box Overlays —— 没有照片就不画框:
                  框的意思是「这一行在照片的这个位置」,底下没照片的时候
                  它什么也不指,只会糊在占位板上。 */}
              {activePage.imageUrl && activePage.rows.map((row, index) => {
                const isSelected = activeRowId === row.rowId;
                const hasLowConf = rowNeedsReview(row, confidenceThreshold);

                const box = row.boundingBox || {
                  x: 0.08,
                  y: 0.22 + index * 0.09,
                  w: 0.84,
                  h: 0.08,
                };

                return (
                  <div
                    key={row.rowId}
                    onClick={() => setActiveRowId(row.rowId)}
                    style={{
                      left: `${box.x * 100}%`,
                      top: `${box.y * 100}%`,
                      width: `${box.w * 100}%`,
                      height: `${box.h * 100}%`,
                    }}
                    className={`absolute transition-all cursor-pointer rounded-xs ${
                      isSelected
                        ? 'border-2 border-[var(--brand-600)] bg-[var(--brand-600)]/25 ring-2 ring-[var(--brand-600)]/50 z-20'
                        : hasLowConf
                        ? 'border-2 border-[var(--status-check)] bg-[var(--status-check-bg)]/35 hover:bg-[var(--status-check-bg)]/50 z-10'
                        : 'border border-[var(--brand-50)]/40 hover:border-[var(--brand-50)] hover:bg-[var(--brand-50)]/15'
                    }`}
                  >
                    {/* 行号挂在框**外面**,不压在纸上。
                        原来是 `-top-4 left-0` —— 挂在框的左上角外侧,正好落进
                        上一行的格子里,盖住那一行的 MONTH 列。而这一屏存在的
                        唯一理由就是拿屏幕跟纸对,它却把纸挡住了;月份又偏偏是
                        准确率最低的一列,最需要看清楚的地方被遮得最严。

                        文字也从「Line #2 ⚠️ Check」缩成「#2」:要复核这件事
                        **框的颜色已经说了**,顶上也写着琥珀色是什么意思。
                        拿遮住内容的代价,把已经说过的话再说一遍,不划算。

                        放左边的空白里;表格贴着照片左缘时(没有空白可用)翻到右边。 */}
                    <div
                      title={`Line #${row.lineLabel || index + 1}${hasLowConf ? ' — needs checking' : ''}`}
                      className={`absolute top-1/2 -translate-y-1/2 text-[9px] px-1 rounded-xs font-mono font-bold leading-none py-0.5 whitespace-nowrap shadow-xs ${
                        box.x >= 0.05 ? 'right-full mr-1' : 'left-full ml-1'
                      } ${
                        isSelected
                          ? 'bg-[var(--brand-600)] text-white'
                          : hasLowConf
                          ? 'bg-[var(--status-check)] text-white'
                          : 'bg-neutral-800 text-neutral-300 opacity-60 hover:opacity-100'
                      }`}
                    >
                      #{row.lineLabel || index + 1}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* ================= RIGHT / BOTTOM: PARSED RECORD TABLE (DESKTOP) OR CARDS (MOBILE) ================= */}
        <section className="w-full md:w-[56%] bg-white flex flex-col md:overflow-hidden">
          {/* Table Header Bar */}
          <div className="px-4 md:px-6 py-2 border-b border-neutral-200/80 bg-neutral-50/70 shrink-0 space-y-1">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-neutral-500">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-neutral-800">
                  Parsed records ({activePage.rows.length} rows)
                </span>
                {/* 整本账是同一样东西:在这儿说一次,别在十三行里各说一遍。
                    并且说清楚它不是读出来的 —— 页上没写这几个字。 */}
                {assumedItem && (
                  <span
                    className="inline-flex items-center gap-1.5 text-[11px] text-neutral-600 bg-neutral-100 border border-neutral-300 rounded px-2 py-0.5"
                    title="This ledger records colour but not product. Taken from the rate card, not read from the page: of the products priced by unit rather than size, there is exactly one."
                  >
                    <span className="font-semibold text-neutral-800">{assumedItem.label}</span>
                    {assumedItem.gloss && (
                      <span className="text-neutral-500">{assumedItem.gloss}</span>
                    )}
                    <span className="text-[9px] font-medium uppercase tracking-wide text-neutral-500">
                      assumed
                    </span>
                  </span>
                )}
                <span className="text-neutral-400 hidden sm:inline">·</span>
                <span className="text-[11px] text-neutral-500 hidden sm:inline">
                  Click any cell to edit inline
                </span>
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => setShowNotesColumn(!showNotesColumn)}
                  className={`text-[11px] font-medium flex items-center gap-1 px-2.5 py-1.5 min-h-[38px] md:min-h-0 md:py-1 rounded transition-colors cursor-pointer ${
                    showNotesColumn
                      ? 'bg-neutral-200 text-neutral-900 font-semibold'
                      : 'text-neutral-600 hover:bg-neutral-100'
                  }`}
                  title="Toggle manual workshop note fields"
                >
                  <SlidersHorizontal className="w-3 h-3" />
                  <span>{showNotesColumn ? 'Hide notes' : 'Show notes'}</span>
                </button>

                <button
                  onClick={() => addRow(activePage.pageId)}
                  className="text-[11px] font-medium text-[var(--brand-700)] hover:bg-[var(--brand-50)] px-2.5 py-1.5 min-h-[38px] md:min-h-0 md:py-1 rounded flex items-center gap-1 transition-colors cursor-pointer"
                  title="Add manual row"
                >
                  <Plus className="w-3 h-3" />
                  <span>Add row</span>
                </button>
              </div>
            </div>
            <p className="text-[11px] text-neutral-500">
              Rows may be split or combined where one handwritten line holds several entries.
            </p>
          </div>

          {/* Desktop & Tablet Table View (>= 768px) — preserved side-by-side layout */}
          <div className="hidden md:block flex-1 overflow-y-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-neutral-50/90 text-neutral-600 sticky top-0 z-10 border-b border-neutral-200 select-none shadow-2xs">
                <tr className="border-b border-neutral-200/80 text-[11px]">
                  <th rowSpan={2} className="py-2 pl-6 pr-2 w-10 text-neutral-400 font-normal border-r border-neutral-200/60 text-center">
                    #
                  </th>
                  <th colSpan={5} className="py-1.5 px-3 bg-neutral-100/60 border-r-2 border-neutral-300">
                    <div className="flex items-center gap-1.5 font-semibold text-neutral-800">
                      <Camera className="w-3.5 h-3.5 text-[var(--brand-600)]" />
                      <span>Recognised from photo</span>
                      <span className="text-[10px] text-neutral-400 font-normal">
                        (Recognition model · confidence verified)
                      </span>
                    </div>
                  </th>
                  <th colSpan={showNotesColumn ? 2 : 1} className="py-1.5 px-3 bg-stone-100/80 border-r border-neutral-200/60">
                    <div className="flex items-center gap-1.5 font-semibold text-stone-800">
                      <PenLine className="w-3.5 h-3.5 text-stone-600" />
                      <span>Manually entered</span>
                      <span className="text-[10px] text-stone-500 font-normal">
                        (Workshop ledger notes)
                      </span>
                    </div>
                  </th>
                  <th rowSpan={2} className="py-2 pr-6 pl-2 w-8 text-neutral-400"></th>
                </tr>

                <tr className="bg-neutral-50/90 text-[11px] text-neutral-500 font-medium">
                  <th className="py-2 px-3 font-semibold text-neutral-700 w-24">Date</th>
                  <th className="py-2 px-3 font-semibold text-neutral-700">
                    {assumedItem ? 'Colour' : pageHasColour ? 'Item · colour' : 'Item'}
                  </th>
                  <th className="py-2 px-3 font-semibold text-neutral-700 text-right w-16">Qty</th>
                  <th className="py-2 px-3 font-semibold text-neutral-700 text-right w-20">Rate</th>
                  <th className="py-2 px-3 font-semibold text-neutral-700 text-right w-24 border-r-2 border-neutral-300">Amount</th>
                  <th className="py-2 px-3 font-semibold text-stone-700 bg-stone-50/40 w-28">
                    Batch / Lot #
                  </th>
                  {showNotesColumn && (
                    <th className="py-2 px-3 font-semibold text-stone-700 bg-stone-50/40 w-32 border-r border-neutral-200/60">
                      QC Remarks
                    </th>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200/60">
                {activePage.rows.map((row, index) => {
                  const isSelected = activeRowId === row.rowId;
                  const rowHasLowConfidence = rowNeedsReview(row, confidenceThreshold);
                  const { rate, amount, unpriced, reason } = calculateRowAmount(row, rateTable);
                  const displayLineNum = row.lineLabel || String(index + 1);

                  return (
                    <tr
                      key={row.rowId}
                      onClick={() => setActiveRowId(row.rowId)}
                      className={`transition-colors cursor-pointer ${
                        isSelected ? 'ring-1 ring-inset ring-[var(--brand-600)]' : ''
                      } ${
                        rowHasLowConfidence
                          ? 'bg-[var(--status-check-bg)] text-[var(--status-check-ink)] hover:bg-[var(--status-check-hover)]'
                          : isSelected
                          ? 'bg-[var(--brand-50)] text-neutral-900'
                          : 'hover:bg-neutral-50/80 text-neutral-900'
                      }`}
                    >
                      <td
                        className={`py-3 pl-5 pr-2 font-mono text-[11px] text-neutral-500 text-center border-r border-neutral-200/50 ${
                          row.splitGroupId ? 'border-l-[3px] border-l-[var(--brand-600)]/50' : ''
                        }`}
                      >
                        {displayLineNum}
                      </td>

                      <td className="py-3 px-3">
                        <EditableCell
                          value={row.fields['date']?.value}
                          raw={row.fields['date']?.raw}
                          derived={row.fields['date']?.source === 'page'}
                          needsReview={fieldNeedsReview(row, 'date', confidenceThreshold)}
                          confidence={row.fields['date']?.confidence}
                          type="date"
                          format="date"
                          dateFormat={dateFormat}
                          isEditing={
                            activeEditingCell?.rowId === row.rowId &&
                            activeEditingCell?.fieldKey === 'date'
                          }
                          onStartEdit={() =>
                            setActiveEditingCell({ rowId: row.rowId, fieldKey: 'date' })
                          }
                          onCommit={newVal => {
                            updateRowField(activePage.pageId, row.rowId, 'date', newVal);
                            setActiveEditingCell(null);
                          }}
                          onCancel={() => setActiveEditingCell(null)}
                          onConfirm={() => confirmRowField(activePage.pageId, row.rowId, 'date')}
                        />
                      </td>

                      <td className="py-3 px-3">
                        {row.isFirstInSplitGroup && (
                          <div className="mb-1">
                            <span className="inline-block text-[10px] font-medium text-neutral-500 bg-neutral-100 border border-neutral-200 px-1.5 py-0.5 rounded">
                              split from one line
                            </span>
                          </div>
                        )}
                        <div className="flex items-center gap-1.5 flex-wrap">
                          {/* 整页同一个品类且是推出来的 -> 已在页眉说过一次,行里不再重复 */}
                          {!assumedItem && (
                          <EditableCell
                            value={row.fields['item']?.value}
                            raw={row.fields['item']?.raw}
                            derived={row.fields['item']?.source === 'page'}
                            needsReview={fieldNeedsReview(row, 'item', confidenceThreshold)}
                            confidence={row.fields['item']?.confidence}
                            type="text"
                            isEditing={
                              activeEditingCell?.rowId === row.rowId &&
                              activeEditingCell?.fieldKey === 'item'
                            }
                            onStartEdit={() =>
                              setActiveEditingCell({ rowId: row.rowId, fieldKey: 'item' })
                            }
                            onCommit={newVal => {
                              updateRowField(activePage.pageId, row.rowId, 'item', newVal);
                              setActiveEditingCell(null);
                            }}
                            onCancel={() => setActiveEditingCell(null)}
                            onConfirm={() => confirmRowField(activePage.pageId, row.rowId, 'item')}
                            className="font-medium"
                          />
                          )}

                          {pageHasColour && (
                            <>
                              {!assumedItem && (
                                <span className="text-neutral-400 font-normal">·</span>
                              )}

                              <EditableCell
                                value={row.fields['colour']?.value}
                                raw={row.fields['colour']?.raw}
                                derived={row.fields['colour']?.source === 'page'}
                                needsReview={fieldNeedsReview(row, 'colour', confidenceThreshold)}
                                confidence={row.fields['colour']?.confidence}
                                type="text"
                                placeholder="Variant"
                                isEditing={
                                  activeEditingCell?.rowId === row.rowId &&
                                  activeEditingCell?.fieldKey === 'colour'
                                }
                                onStartEdit={() =>
                                  setActiveEditingCell({ rowId: row.rowId, fieldKey: 'colour' })
                                }
                                onCommit={newVal => {
                                  updateRowField(activePage.pageId, row.rowId, 'colour', newVal);
                                  setActiveEditingCell(null);
                                }}
                                onCancel={() => setActiveEditingCell(null)}
                                onConfirm={() => confirmRowField(activePage.pageId, row.rowId, 'colour')}
                                className="text-neutral-600"
                              />
                            </>
                          )}
                        </div>
                        {row.dimensions && (
                          <div
                            className="flex items-center gap-1.5 mt-0.5 pl-1.5"
                            title="Size, not a quantity — excluded from pricing."
                          >
                            <span className="text-[11px] text-neutral-500 font-mono">
                              {row.dimensions}
                            </span>
                            <span className="inline-block text-[10px] font-medium text-neutral-500 bg-neutral-100 border border-neutral-200 px-1.5 py-0.5 rounded leading-none">
                              size
                            </span>
                          </div>
                        )}
                      </td>

                      <td className="py-3 px-3 text-right">
                        <div className="flex items-center justify-end gap-1">
                          <EditableCell
                            value={row.fields['qty']?.value}
                            raw={row.fields['qty']?.raw}
                            derived={row.fields['qty']?.source === 'page'}
                            needsReview={fieldNeedsReview(row, 'qty', confidenceThreshold)}
                            confidence={row.fields['qty']?.confidence}
                            extraTooltip={row.qtyBreakdown}
                            type="number"
                            isEditing={
                              activeEditingCell?.rowId === row.rowId &&
                              activeEditingCell?.fieldKey === 'qty'
                            }
                            onStartEdit={() =>
                              setActiveEditingCell({ rowId: row.rowId, fieldKey: 'qty' })
                            }
                            onCommit={newVal => {
                              updateRowField(activePage.pageId, row.rowId, 'qty', Number(newVal) || 0);
                              setActiveEditingCell(null);
                            }}
                            onCancel={() => setActiveEditingCell(null)}
                            onConfirm={() => confirmRowField(activePage.pageId, row.rowId, 'qty')}
                            className={`font-mono tabular-nums font-semibold ${
                              row.qtyBreakdown && !isLowConfidence(row.fields['qty']?.confidence, confidenceThreshold)
                                ? 'border-b-2 border-dashed border-neutral-400'
                                : ''
                            }`}
                          />

                          <EditableCell
                            value={row.fields['unit']?.value}
                            raw={row.fields['unit']?.raw}
                            derived={row.fields['unit']?.source === 'page'}
                            needsReview={fieldNeedsReview(row, 'unit', confidenceThreshold)}
                            confidence={row.fields['unit']?.confidence}
                            type="text"
                            isEditing={
                              activeEditingCell?.rowId === row.rowId &&
                              activeEditingCell?.fieldKey === 'unit'
                            }
                            onStartEdit={() =>
                              setActiveEditingCell({ rowId: row.rowId, fieldKey: 'unit' })
                            }
                            onCommit={newVal => {
                              updateRowField(activePage.pageId, row.rowId, 'unit', newVal);
                              setActiveEditingCell(null);
                            }}
                            onCancel={() => setActiveEditingCell(null)}
                            onConfirm={() => confirmRowField(activePage.pageId, row.rowId, 'unit')}
                            className="text-neutral-500 font-mono text-[11px]"
                          />
                        </div>
                        {row.qtyBreakdown && (
                          <div className="mt-0.5 flex justify-end">
                            <span
                              className="inline-block text-[10px] font-medium text-neutral-500 bg-neutral-100 border border-neutral-200 px-1.5 py-0.5 rounded leading-none"
                              title={row.qtyBreakdown}
                            >
                              summed
                            </span>
                          </div>
                        )}
                      </td>

                      <td className="py-3 px-3 text-right font-mono tabular-nums text-neutral-600">
                        {rate !== null && rate > 0 ? (
                          formatCurrency(rate, currency)
                        ) : (
                          <span className="text-[10px] text-[var(--status-check)] bg-[var(--status-check-bg)] px-1 py-0.5 rounded" title={reason ?? 'Unmatched rate'}>
                            No rate
                          </span>
                        )}
                      </td>

                      <td className="py-3 px-3 text-right font-mono tabular-nums font-semibold border-r-2 border-neutral-300">
                        {amount !== null ? formatCurrency(amount, currency) : (
                          // 不显示 0 —— 一行悄悄值 0 元,会从合计里消失而没人看得出少了什么
                          <span className="text-[10px] font-sans font-medium text-[var(--status-check)] bg-[var(--status-check-bg)] px-1.5 py-0.5 rounded"
                                title={reason ?? 'Not priced'}>
                            Needs a person
                          </span>
                        )}
                      </td>

                      <td className="py-3 px-3 bg-stone-50/70 border-r border-neutral-200/50">
                        <input
                          type="text"
                          value={row.notes?.batch || ''}
                          placeholder="Manual lot #..."
                          title="Manually entered workshop property — not extracted from photo"
                          onClick={e => e.stopPropagation()}
                          onChange={e =>
                            updateRowNote(activePage.pageId, row.rowId, 'batch', e.target.value)
                          }
                          className="w-full text-[11px] bg-white border border-neutral-300 rounded px-2 py-1 text-neutral-800 placeholder:text-neutral-400 focus:outline-none focus:border-[var(--brand-600)] shadow-2xs"
                        />
                      </td>

                      {showNotesColumn && (
                        <td className="py-3 px-3 bg-stone-50/70 border-r border-neutral-200/50">
                          <input
                            type="text"
                            value={row.notes?.qc || ''}
                            placeholder="QC remark..."
                            title="Manually entered workshop note — not extracted from photo"
                            onClick={e => e.stopPropagation()}
                            onChange={e =>
                              updateRowNote(activePage.pageId, row.rowId, 'qc', e.target.value)
                            }
                            className="w-full text-[11px] bg-white border border-neutral-300 rounded px-2 py-1 text-neutral-800 placeholder:text-neutral-400 focus:outline-none focus:border-[var(--brand-600)] shadow-2xs"
                          />
                        </td>
                      )}

                      <td className="py-3 pr-6 pl-2 text-right">
                        <button
                          onClick={e => {
                            e.stopPropagation();
                            deleteRow(activePage.pageId, row.rowId);
                          }}
                          className="text-neutral-400 hover:text-neutral-700 p-1 rounded opacity-50 hover:opacity-100 transition-opacity cursor-pointer"
                          title="Delete row"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile Card List View (< 768px) — zero horizontal scrolling */}
          <div className="md:hidden p-3 space-y-3 bg-[var(--surface-page)]">
            {activePage.rows.map((row, index) => {
              const isSelected = activeRowId === row.rowId;
              const rowHasLowConfidence = rowNeedsReview(row, confidenceThreshold);
              const { rate, amount, unpriced, reason } = calculateRowAmount(row, rateTable);
              const displayLineNum = row.lineLabel || String(index + 1);

              return (
                <div
                  key={row.rowId}
                  onClick={() => setActiveRowId(row.rowId)}
                  className={`rounded-xl border p-3.5 space-y-2.5 transition-colors ${
                    row.splitGroupId ? 'border-l-[3px] border-l-[var(--brand-600)]/50' : ''
                  } ${
                    rowHasLowConfidence
                      ? 'bg-[var(--status-check-bg)] border-[var(--status-check-border)] text-[var(--status-check-ink)]'
                      : isSelected
                      ? 'bg-[var(--brand-50)] border-[var(--brand-600)] text-neutral-900'
                      : 'bg-white border-neutral-200/80 text-neutral-900'
                  }`}
                >
                  {/* Card Header: Line #, Date, Delete */}
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-black/5 font-semibold">
                        #{displayLineNum}
                      </span>
                      {row.isFirstInSplitGroup && (
                        <span className="text-[10px] font-medium text-neutral-500 bg-neutral-100 border border-neutral-200 px-1.5 py-0.5 rounded">
                          split from one line
                        </span>
                      )}
                      <EditableCell
                        value={row.fields['date']?.value}
                        raw={row.fields['date']?.raw}
                        derived={row.fields['date']?.source === 'page'}
                        needsReview={fieldNeedsReview(row, 'date', confidenceThreshold)}
                        confidence={row.fields['date']?.confidence}
                        type="date"
                        format="date"
                        dateFormat={dateFormat}
                        isEditing={
                          activeEditingCell?.rowId === row.rowId &&
                          activeEditingCell?.fieldKey === 'date'
                        }
                        onStartEdit={() =>
                          setActiveEditingCell({ rowId: row.rowId, fieldKey: 'date' })
                        }
                        onCommit={newVal => {
                          updateRowField(activePage.pageId, row.rowId, 'date', newVal);
                          setActiveEditingCell(null);
                        }}
                        onCancel={() => setActiveEditingCell(null)}
                        onConfirm={() => confirmRowField(activePage.pageId, row.rowId, 'date')}
                      />
                    </div>

                    <button
                      type="button"
                      onClick={e => {
                        e.stopPropagation();
                        deleteRow(activePage.pageId, row.rowId);
                      }}
                      className="min-w-[36px] min-h-[36px] flex items-center justify-center text-neutral-500 hover:text-neutral-800 rounded"
                      aria-label={`Delete row ${displayLineNum}`}
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>

                  {/* Recognised fields: Item · Colour & Qty Unit / Rate / Amount */}
                  <div>
                    <div className="flex flex-wrap items-center gap-1.5 text-sm">
                      {/* 同上:整页一个品类就不在每张卡片上重复 */}
                      {!assumedItem && (
                      <EditableCell
                        value={row.fields['item']?.value}
                        raw={row.fields['item']?.raw}
                        derived={row.fields['item']?.source === 'page'}
                        needsReview={fieldNeedsReview(row, 'item', confidenceThreshold)}
                        confidence={row.fields['item']?.confidence}
                        type="text"
                        isEditing={
                          activeEditingCell?.rowId === row.rowId &&
                          activeEditingCell?.fieldKey === 'item'
                        }
                        onStartEdit={() =>
                          setActiveEditingCell({ rowId: row.rowId, fieldKey: 'item' })
                        }
                        onCommit={newVal => {
                          updateRowField(activePage.pageId, row.rowId, 'item', newVal);
                          setActiveEditingCell(null);
                        }}
                        onCancel={() => setActiveEditingCell(null)}
                        onConfirm={() => confirmRowField(activePage.pageId, row.rowId, 'item')}
                        className="font-semibold"
                      />
                      )}
                      {pageHasColour && (
                        <>
                          {!assumedItem && <span className="text-neutral-400">·</span>}
                          <EditableCell
                            value={row.fields['colour']?.value}
                            raw={row.fields['colour']?.raw}
                            derived={row.fields['colour']?.source === 'page'}
                            needsReview={fieldNeedsReview(row, 'colour', confidenceThreshold)}
                            confidence={row.fields['colour']?.confidence}
                            type="text"
                            placeholder="Variant"
                            isEditing={
                              activeEditingCell?.rowId === row.rowId &&
                              activeEditingCell?.fieldKey === 'colour'
                            }
                            onStartEdit={() =>
                              setActiveEditingCell({ rowId: row.rowId, fieldKey: 'colour' })
                            }
                            onCommit={newVal => {
                              updateRowField(activePage.pageId, row.rowId, 'colour', newVal);
                              setActiveEditingCell(null);
                            }}
                            onCancel={() => setActiveEditingCell(null)}
                            onConfirm={() => confirmRowField(activePage.pageId, row.rowId, 'colour')}
                          />
                        </>
                      )}
                    </div>
                    {row.dimensions && (
                      <div
                        className="flex items-center gap-1.5 mt-0.5 pl-1.5"
                        title="Size, not a quantity — excluded from pricing."
                      >
                        <span className="text-[11px] text-neutral-500 font-mono">
                          {row.dimensions}
                        </span>
                        <span className="inline-block text-[10px] font-medium text-neutral-500 bg-neutral-100 border border-neutral-200 px-1.5 py-0.5 rounded leading-none">
                          size
                        </span>
                      </div>
                    )}
                  </div>

                  <div className="flex items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="text-neutral-500">Qty:</span>
                      <EditableCell
                        value={row.fields['qty']?.value}
                        raw={row.fields['qty']?.raw}
                        derived={row.fields['qty']?.source === 'page'}
                        needsReview={fieldNeedsReview(row, 'qty', confidenceThreshold)}
                        confidence={row.fields['qty']?.confidence}
                        extraTooltip={row.qtyBreakdown}
                        type="number"
                        isEditing={
                          activeEditingCell?.rowId === row.rowId &&
                          activeEditingCell?.fieldKey === 'qty'
                        }
                        onStartEdit={() =>
                          setActiveEditingCell({ rowId: row.rowId, fieldKey: 'qty' })
                        }
                        onCommit={newVal => {
                          updateRowField(activePage.pageId, row.rowId, 'qty', Number(newVal) || 0);
                          setActiveEditingCell(null);
                        }}
                        onCancel={() => setActiveEditingCell(null)}
                        onConfirm={() => confirmRowField(activePage.pageId, row.rowId, 'qty')}
                        className={`font-mono font-bold ${
                          row.qtyBreakdown && !isLowConfidence(row.fields['qty']?.confidence, confidenceThreshold)
                            ? 'border-b-2 border-dashed border-neutral-400'
                            : ''
                        }`}
                      />
                      <EditableCell
                        value={row.fields['unit']?.value}
                        raw={row.fields['unit']?.raw}
                        derived={row.fields['unit']?.source === 'page'}
                        needsReview={fieldNeedsReview(row, 'unit', confidenceThreshold)}
                        confidence={row.fields['unit']?.confidence}
                        type="text"
                        isEditing={
                          activeEditingCell?.rowId === row.rowId &&
                          activeEditingCell?.fieldKey === 'unit'
                        }
                        onStartEdit={() =>
                          setActiveEditingCell({ rowId: row.rowId, fieldKey: 'unit' })
                        }
                        onCommit={newVal => {
                          updateRowField(activePage.pageId, row.rowId, 'unit', newVal);
                          setActiveEditingCell(null);
                        }}
                        onCancel={() => setActiveEditingCell(null)}
                        onConfirm={() => confirmRowField(activePage.pageId, row.rowId, 'unit')}
                        className="font-mono text-neutral-600"
                      />
                      {row.qtyBreakdown && (
                        <span
                          className="inline-block text-[10px] font-medium text-neutral-500 bg-neutral-100 border border-neutral-200 px-1.5 py-0.5 rounded leading-none"
                          title={row.qtyBreakdown}
                        >
                          summed
                        </span>
                      )}
                      <span className="text-neutral-400 font-mono">
                        @ {rate !== null && rate > 0 ? formatCurrency(rate, currency) : 'No rate'}
                      </span>
                    </div>

                    <div className="font-mono font-bold text-sm tabular-nums">
                      {amount !== null ? formatCurrency(amount, currency) : (
                        <span className="text-[10px] font-sans font-medium text-[var(--status-check)]"
                              title={reason ?? 'Not priced'}>Needs a person</span>
                      )}
                    </div>
                  </div>

                  {/* Separated Manually Entered Section */}
                  <div className="pt-2 border-t border-black/10 space-y-1.5">
                    <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-stone-600">
                      <PenLine className="w-3 h-3" />
                      <span>Manually entered (not from photo)</span>
                    </div>
                    <div className="grid grid-cols-1 gap-2">
                      <input
                        type="text"
                        value={row.notes?.batch || ''}
                        placeholder="Batch / Lot #..."
                        onClick={e => e.stopPropagation()}
                        onChange={e =>
                          updateRowNote(activePage.pageId, row.rowId, 'batch', e.target.value)
                        }
                        className="w-full text-xs bg-white border border-neutral-300 rounded-lg px-2.5 py-2 min-h-[40px] text-neutral-800 placeholder:text-neutral-400 focus:outline-none focus:border-[var(--brand-600)]"
                      />
                      {showNotesColumn && (
                        <input
                          type="text"
                          value={row.notes?.qc || ''}
                          placeholder="QC remark..."
                          onClick={e => e.stopPropagation()}
                          onChange={e =>
                            updateRowNote(activePage.pageId, row.rowId, 'qc', e.target.value)
                          }
                          className="w-full text-xs bg-white border border-neutral-300 rounded-lg px-2.5 py-2 min-h-[40px] text-neutral-800 placeholder:text-neutral-400 focus:outline-none focus:border-[var(--brand-600)]"
                        />
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Table Bottom: Page Total */}
          <div className="px-4 md:px-6 py-3 border-t border-neutral-200 bg-neutral-50/80 flex items-center justify-between shrink-0">
            <div className="flex items-center gap-2 text-xs text-neutral-500">
              <Info className="w-3.5 h-3.5 text-neutral-400 shrink-0" />
              <span className="truncate">
                {activePage.rows.length} entries · Active rate table
              </span>
            </div>

            <div className="flex items-baseline gap-2 shrink-0">
              <span className="text-xs font-semibold text-neutral-600">
                Page total:
              </span>
              <span className="text-base font-bold text-neutral-900 font-mono tabular-nums">
                {formatCurrency(pageTotal, currency)}
              </span>
            </div>
          </div>
        </section>
      </div>

      {/* ================= BOTTOM FOOTER BAR ================= */}
      <footer className="px-4 md:px-8 py-3 md:h-16 border-t border-neutral-200/90 bg-white flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 shrink-0 select-none shadow-xs">
        <div className="flex items-center gap-2 text-xs text-neutral-500 min-w-0">
          <span className="w-2 h-2 rounded-full bg-[var(--brand-600)] shrink-0"></span>
          <span className="truncate sm:whitespace-normal">
            {activePage.status === 'flagged' ? (
              <>
                <strong className="text-[var(--status-check)]">Action needed:</strong>{' '}
                {/*
                  说清楚「签字」到底在声明什么。还剩几格没处理就直接讲几格 ——
                  整页签字会把它们一并算作认可(记成 'page',不是逐格看过的),
                  人有权在按下去之前知道这件事。
                */}
                {unresolvedCount > 0 ? (
                  <>
                    {unresolvedCount} flagged {unresolvedCount === 1 ? 'field is' : 'fields are'} still
                    unresolved — fix them, tick the ones already right, or approve to sign the page off as read.
                  </>
                ) : (
                  <>Every flagged field has been checked. Approve to lock into {activePage.workerName}&apos;s ledger.</>
                )}
              </>
            ) : (
              <>
                <strong className="text-[var(--brand-700)]">Page Approved:</strong> Confirmed in {activePage.workerName}&apos;s balance.
              </>
            )}
          </span>
        </div>

        <div className="flex items-center justify-between sm:justify-end gap-3 shrink-0">
          {flaggedPages.length > 1 && (
            <div className="text-xs text-neutral-500">
              Flagged queue: {flaggedPages.findIndex(p => p.pageId === activePage.pageId) + 1} of {flaggedPages.length}
            </div>
          )}

          <button
            onClick={() => approvePage(activePage.pageId)}
            className="w-full sm:w-auto px-6 py-2.5 min-h-[44px] text-xs font-semibold text-white bg-[var(--brand-600)] hover:bg-[var(--brand-700)] rounded-lg shadow-xs flex items-center justify-center gap-2 transition-all cursor-pointer"
          >
            <CheckCircle2 className="w-4 h-4" />
            <span>Approve page</span>
          </button>
        </div>
      </footer>
    </div>
  );
};

interface EditableCellProps {
  value: string | number | undefined;
  confidence?: number;
  /** 服务端说这一格要人看。和置信度是或的关系,哪个说要就标出来。 */
  needsReview?: boolean;
  /** 账本上原本写的那个词。给出来就显示它,译文退到底下小字。 */
  raw?: string;
  /** 这一格是整页推出来的,不是从照片上读出来的。 */
  derived?: boolean;
  extraTooltip?: string;
  type?: 'text' | 'number' | 'date';
  format?: 'date';
  dateFormat?: string;
  placeholder?: string;
  isEditing: boolean;
  className?: string;
  onStartEdit: () => void;
  onCommit: (val: string | number) => void;
  onCancel: () => void;
  /** 「模型读对了」。只在这一格被标出来时才显示那个勾。 */
  onConfirm?: () => void;
}

const EditableCell: React.FC<EditableCellProps> = ({
  value,
  confidence,
  needsReview,
  raw,
  derived,
  extraTooltip,
  type = 'text',
  format,
  dateFormat = 'DD/MM',
  placeholder = '—',
  isEditing,
  className = '',
  onStartEdit,
  onCommit,
  onCancel,
  onConfirm,
}) => {
  // 屏幕上这一格显示的是账上原本的那个词(`raw`),英文退到底下小字。
  // **编辑框里给的必须是同一个词** —— 这一屏的用处是拿屏幕跟纸对,
  // 人点下去要接着改纸上那个词,不是改译文。
  //
  // 原来编辑框塞的是 `value`(译过的):屏幕上写着「卡其黄 / Khaki」,
  // 一点开框里是 `Khaki`。改出来的东西既跟纸对不上,也查不到工价
  // ——工价表的键是中文。
  //
  // `raw` 现在改完也跟着更新(见 AppContext.updateRowField),
  // 所以不必再区分「改过没改过」,显示和编辑都认它。
  const source = raw ?? String(value ?? '');
  const [tempVal, setTempVal] = useState<string>(source);
  // 「要不要人看」只有一处说了算:`fieldNeedsReview`,由 `needsReview` 传进来。
  //
  // 这里原来是 `needsReview === true || isLowConfidence(confidence, threshold)`
  // —— 把同一个判断又算了一遍,而且算得比那边浅(漏掉了「人看过了」)。
  // 置信度现在不再被人的动作改写,这个重复立刻就会出错:人改了一格,
  // 模型原来的 0.4 还留着,行上的标记清了,格子里的问号却还在。
  const isLow = needsReview === true;

  if (isEditing) {
    return (
      <input
        autoFocus
        type={type === 'number' ? 'number' : 'text'}
        value={tempVal}
        onClick={e => e.stopPropagation()}
        onChange={e => setTempVal(e.target.value)}
        onBlur={() => onCommit(type === 'number' ? Number(tempVal) || 0 : tempVal)}
        onKeyDown={e => {
          if (e.key === 'Enter') {
            onCommit(type === 'number' ? Number(tempVal) || 0 : tempVal);
          } else if (e.key === 'Escape') {
            onCancel();
          }
        }}
        className="px-2 py-1 text-xs bg-white border border-[var(--brand-600)] rounded shadow-xs focus:outline-none min-w-[60px]"
      />
    );
  }

  // 账上原本写的那个词当主显示 —— 这一屏是拿来跟纸对的。
  let displayStr = source;
  if (format === 'date' && displayStr) {
    displayStr = formatDate(displayStr, dateFormat as any);
  }
  // 译文和原文不一样时,退到底下一行小字,给读不懂账本的人看。
  //
  // 改过的格子以前**整行小字都不显示** —— 因为那时 raw 不更新,
  // 显示它就是显示一个过时的词。现在 raw 跟着改,译文也当场重算,
  // 所以改完照样有小字:人把「蓝色」改成「卡其黄」,下面立刻从
  // Navy 变成 Khaki。这正是「译文是原文的函数」该有的样子。
  const gloss = raw && String(value ?? '') !== raw ? String(value) : '';

  const flaggedText = isLow ? `${displayStr}?` : displayStr;
  const confPct = Math.round((confidence || 0) * 100);
  // 整页推出来的格子不报置信度 —— 它没读过照片,报一个数就是在撒谎。
  const tooltipText = derived
    ? 'Taken from the rate card, not read from the page: this ledger records colour but not product, and only one product on the rate card is priced by unit.'
    : isLow
    ? `Model confidence: ${confPct}%${extraTooltip ? ` · ${extraTooltip}` : ''}`
    : extraTooltip
    ? extraTooltip
    : 'Click to edit';

  return (
    <span className="inline-flex items-start gap-0.5">
      <span
        onClick={e => {
          e.stopPropagation();
          setTempVal(source);
          onStartEdit();
        }}
        title={tooltipText}
        // 账上的词不换行:加了那个勾之后列里少一截宽度,
        // 「卡其黄?」被挤成「卡其 / 黄?」两行。表格本来就能横向滚,
        // 宁可窄处滚一点,也不要把纸上一个词拆开 —— 这一屏是拿来跟纸对的。
        className={`inline-block py-1 px-1.5 rounded transition-colors hover:bg-neutral-200/50 cursor-pointer whitespace-nowrap ${
          isLow
            ? 'border-b-2 border-dashed border-[var(--status-check)] font-semibold text-[var(--status-check)]'
            : ''
        } ${className}`}
      >
        {flaggedText || <span className="text-neutral-400 italic">{placeholder}</span>}
        {derived && (
          <span className="ml-1 align-middle text-[9px] font-medium uppercase tracking-wide text-neutral-500 bg-neutral-100 border border-neutral-300 rounded px-1 py-px">
            assumed
          </span>
        )}
        {gloss && (
          <span className="block text-[10px] leading-tight text-neutral-400 font-normal">
            {gloss}
          </span>
        )}
      </span>
      {/*
        「读对了」是一个独立的动作,不是「改了但没改动」。
        它不开编辑框,也不碰值和置信度 —— 只记下有人看过并认可。
        以前想消掉一个问号只能点进编辑框再点出来:两下点击,没人会猜到,
        而且和手滑点一下没法区分。
      */}
      {isLow && onConfirm && (
        <button
          type="button"
          onClick={e => {
            e.stopPropagation();
            onConfirm();
          }}
          title="Read correctly — confirm without changing it"
          aria-label="Confirm this reading is correct"
          className="mt-1 shrink-0 p-0.5 rounded text-neutral-400 hover:text-[var(--brand-700)] hover:bg-neutral-200/70 transition-colors cursor-pointer"
        >
          <Check className="w-3 h-3" strokeWidth={3} />
        </button>
      )}
    </span>
  );
};
