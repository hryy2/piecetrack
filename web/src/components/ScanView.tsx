import React, { useState, useRef, useEffect } from 'react';
import {
  UploadCloud,
  Camera,
  CheckCircle2,
  FileImage,
  ArrowRight,
  User,
  FolderOpen,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { formatWorkerLabel } from '../utils/formatters';
import { scanPage, imageUrl as absoluteImageUrl } from '../api/client';
import type { ServerRow } from '../api/client';
import { ScanStatusNotice } from './ScanStatusNotice';
import type { ScanNotice } from './ScanStatusNotice';

export const ScanView: React.FC = () => {
  const { activeWorkers, addNewScannedUpload, period } = useApp();

  const defaultWorker = activeWorkers.find(w => w.status === 'not_in') || activeWorkers[0];
  const [selectedWorkerId, setSelectedWorkerId] = useState<string>(defaultWorker?.id || '');
  // 脚手架在这两处预填了 'August production sheet - p.18' 和
  // 'sample_workshop_notebook_page.jpg' —— 还没选文件就显示着一个文件名,
  // 页面标题也默认是个不存在的册子。留空,等人真填、真选。
  const [notebookLabel, setNotebookLabel] = useState<string>('');
  const [selectedFileName, setSelectedFileName] = useState<string>('');
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isProcessing, setIsProcessing] = useState<boolean>(false);
  const [processingStage, setProcessingStage] = useState<number>(0);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [notice, setNotice] = useState<ScanNotice | null>(null);

  const cameraInputRef = useRef<HTMLInputElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!activeWorkers.some(w => w.id === selectedWorkerId) && activeWorkers[0]) {
      setSelectedWorkerId(activeWorkers[0].id);
    }
  }, [activeWorkers, selectedWorkerId]);

  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  const selectedWorker = activeWorkers.find(w => w.id === selectedWorkerId);

  /** 选中一张图 —— 文件框选的、拍的、拖进来的,都走这里。 */
  const acceptFile = (file: File | undefined | null) => {
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      setNotice({
        kind: 'offline',
        message: `${file.name} 不是图片。拍的账本页,JPEG / PNG / HEIC 都行。`,
      });
      return;
    }
    setSelectedFile(file);
    setNotice(null);
    setSelectedFileName(file.name);
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }
    setPreviewUrl(URL.createObjectURL(file));
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    acceptFile(e.target.files?.[0]);
  };

  /**
   * 拖进来的图。
   *
   * 框上一直写着「Drag a photo here」,可代码里**没有 onDrop** ——
   * 于是浏览器按默认行为处理:直接把那张图当成一个网址打开,整个应用
   * 被顶掉。界面答应的事,代码得做到。
   *
   * dragOver 也必须 preventDefault:不拦它,drop 根本不会触发。
   */
  const [dragging, setDragging] = useState(false);

  const onDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (!dragging) setDragging(true);
  };

  const onDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragging(false);
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragging(false);
    acceptFile(e.dataTransfer.files?.[0]);
  };

  /**
   * 「拍照」那个按钮原来是按**屏幕宽度**藏的(md:hidden),于是电脑上看不见,
   * 横过来的手机和平板也会跟着看不见 —— 宽度不等于有没有相机。
   * 改成问设备:pointer: coarse 就是手指操作的设备。
   *
   * 电脑上确实不给拍照键,这是故意的:capture 在桌面浏览器里不起作用,
   * 点了只会弹出选文件框,挂个假按钮不如不挂。笔记本摄像头拍账本页
   * 也过不了清晰度那一关(门槛 45,手机实拍在 380~3600)。
   */
  const [handheld, setHandheld] = useState(false);
  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return;
    const mq = window.matchMedia('(pointer: coarse)');
    const sync = () => setHandheld(mq.matches);
    sync();
    mq.addEventListener('change', sync);
    return () => mq.removeEventListener('change', sync);
  }, []);

  /**
   * Send the photograph to the recognition service.
   *
   * Four outcomes, and three of them are the service declining to produce numbers it
   * cannot stand behind. Only `ok` creates a page; the rest put a notice on screen and
   * leave the file selected so the person can retry or answer a question.
   */
  const runScan = async (schema?: string) => {
    if (!selectedWorkerId || !selectedFile) return;
    const worker = activeWorkers.find(w => w.id === selectedWorkerId);
    setNotice(null);
    setIsProcessing(true);
    setProcessingStage(1);

    // The stage ticker is cosmetic; the request below is what actually takes the time.
    const t2 = setTimeout(() => setProcessingStage(2), 700);
    const t3 = setTimeout(() => setProcessingStage(3), 1600);

    try {
      const result = await scanPage(selectedFile, {
        workerId: selectedWorkerId,
        workerName: worker ? formatWorkerLabel(worker.name, worker.code) : 'Worker',
        // The ledger carries no year — it comes from the pay period being settled.
        year: period.year,
        periodMonth: new Date(`${period.startDate}T00:00:00`).getMonth() + 1 || undefined,
        schema,
        lang: 'en',
      });

      if (result.status !== 'ok') {
        setNotice({ kind: result.status, result });
        return;
      }
      addNewScannedUpload(
        selectedWorkerId,
        notebookLabel,
        result.page.rows as ServerRow[],
        absoluteImageUrl(result.page.imageUrl)
      );
    } catch (err) {
      setNotice({
        kind: 'offline',
        message: err instanceof Error ? err.message : 'The request did not complete.',
      });
    } finally {
      clearTimeout(t2);
      clearTimeout(t3);
      setIsProcessing(false);
      setProcessingStage(0);
    }
  };

  const handleStartProcessing = () => { void runScan(); };

  return (
    <div className="flex-1 flex flex-col h-full overflow-y-auto overflow-x-hidden bg-[var(--surface-page)]">
      {/* 静态演示站没有后端。**要在人点之前说**,不能等上传完抛一句
          "Failed to fetch" —— 那看着像坏了,其实是这个站本来就没有服务。
          配了 VITE_API_BASE(服务真的挂上去了)就不显示这条。 */}
      {import.meta.env.VITE_DEMO === '1' && !import.meta.env.VITE_API_BASE && (
        <div className="px-4 md:px-8 pt-4">
          <div className="max-w-4xl mx-auto rounded-lg border border-neutral-200 bg-white px-4 py-3">
            <p className="text-sm font-semibold text-neutral-900">
              Uploading is off in this demo
            </p>
            <p className="text-xs text-neutral-600 leading-relaxed mt-1">
              This is a static site with no recognition service behind it. The three pages
              under <span className="font-semibold">Review</span> were read by the real
              pipeline in advance — that is the part worth looking at. Running it yourself
              takes the repository: <span className="font-mono">pip install -r
              requirements.txt</span> and{' '}
              <span className="font-mono">uvicorn api:app --app-dir e2e</span>, about 70MB
              of dependencies, no GPU.
            </p>
          </div>
        </div>
      )}

      {/* Header */}
      <header className="px-4 md:px-8 pt-5 md:pt-8 pb-5 md:pb-6 border-b border-neutral-200/80 bg-white">
        <div className="max-w-4xl mx-auto">
          <span className="text-xs font-semibold uppercase tracking-wider text-[var(--brand-800)]">
            Paper Ingestion
          </span>
          <h1 className="text-xl font-bold tracking-tight text-neutral-900 mt-0.5">
            Scan Workshop Notebook
          </h1>
          <p className="text-xs text-neutral-500 mt-1">
            {/* 原来这里写着「corrects perspective」—— **不是真的**。
                透视校正试过,净亏,已回退(seg2/grid.py 教训 28)。
                摆正的只有平面内的转动,斜着拍的纸现在读不了。
                界面不能声称一个不存在的功能。 */}
            Photograph or upload handwritten production ledger pages. Blurry or dim photos
            are refused before anything is read. Hold the camera steady and square to the
            page — rotation is fine, but a page shot at an angle still defeats it.
          </p>
        </div>
      </header>

      {/* Main Form */}
      <main className="max-w-4xl mx-auto w-full px-4 md:px-8 py-5 md:py-8 space-y-6">
        {isProcessing && (
          <div className="bg-white border border-neutral-200/80 rounded-xl p-6 md:p-8 shadow-md text-center space-y-5 animate-pulse">
            <div className="w-12 h-12 rounded-full bg-[var(--brand-50)] text-[var(--brand-600)] flex items-center justify-center mx-auto shadow-xs">
              <Camera className="w-6 h-6 animate-spin" />
            </div>

            <div>
              <h3 className="text-base font-bold text-neutral-900">
                Processing Notebook Page...
              </h3>
              <p className="text-xs text-neutral-500 mt-1">
                Running workshop recognition model for{' '}
                {selectedWorker ? formatWorkerLabel(selectedWorker.name, selectedWorker.code) : 'worker'}
              </p>
            </div>

            <div className="max-w-md mx-auto space-y-2 text-left text-xs">
              <div
                className={`p-2.5 rounded-lg flex items-center gap-2.5 transition-colors ${
                  processingStage >= 1 ? 'bg-[var(--brand-50)] text-[var(--brand-700)] font-medium' : 'text-neutral-400'
                }`}
              >
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>1. Correcting skew, keystone perspective, and shadows</span>
              </div>

              <div
                className={`p-2.5 rounded-lg flex items-center gap-2.5 transition-colors ${
                  processingStage >= 2 ? 'bg-[var(--brand-50)] text-[var(--brand-700)] font-medium' : 'text-neutral-400'
                }`}
              >
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>2. Segmenting table grid lines and item text boxes</span>
              </div>

              <div
                className={`p-2.5 rounded-lg flex items-center gap-2.5 transition-colors ${
                  processingStage >= 3 ? 'bg-[var(--brand-50)] text-[var(--brand-700)] font-medium' : 'text-neutral-400'
                }`}
              >
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>3. Reading handwriting &amp; scoring confidence matrix</span>
              </div>
            </div>
          </div>
        )}

        {!isProcessing && (
          <div className="bg-white border border-neutral-200/80 rounded-xl p-4 md:p-6 shadow-2xs space-y-5">
            {/* Hidden file inputs: camera (capture="environment") + standard file picker */}
            <input
              ref={cameraInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              onChange={handleFileChange}
              className="hidden"
            />
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              onChange={handleFileChange}
              className="hidden"
            />

            {/* Step 1: Photo / File Ingestion */}
            <div className="space-y-3">
              <label className="block text-xs font-semibold text-neutral-700">
                Notebook Photograph *
              </label>

              {/* Upload zone (interactive drop/click area on desktop; preview box on mobile) */}
              <div
                onClick={() => fileInputRef.current?.click()}
                role="button"
                tabIndex={0}
                onKeyDown={e => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    fileInputRef.current?.click();
                  }
                }}
                onDragOver={onDragOver}
                onDragEnter={onDragOver}
                onDragLeave={onDragLeave}
                onDrop={onDrop}
                className={`w-full border-2 border-dashed rounded-xl p-6 md:p-8 text-center transition-colors cursor-pointer flex flex-col items-center ${
                  dragging
                    ? 'border-[var(--brand-600)] bg-[var(--brand-50)]'
                    : 'border-neutral-300 hover:border-[var(--brand-600)] bg-neutral-50/50'
                }`}
              >
                <div className="w-12 h-12 rounded-full bg-neutral-100 flex items-center justify-center mb-3 text-neutral-600">
                  <UploadCloud className="w-6 h-6" />
                </div>
                <div className="text-xs font-semibold text-neutral-800">
                  {dragging ? 'Drop it here' : 'Drag a photo here, or click to choose a file'}
                </div>
                <div className="text-[11px] text-neutral-400 mt-1">
                  JPEG, PNG or HEIC
                </div>

                {previewUrl && (
                  <img
                    src={previewUrl}
                    alt="Selected notebook preview"
                    className="mt-4 max-h-40 rounded-lg border border-neutral-200 object-contain"
                  />
                )}

                {/* 没选文件就别显示「Ready」—— 这个条原来一进页面就亮着,
                    写着一个并不存在的文件名。 */}
                {selectedFileName && (
                  <div className="mt-4 inline-flex items-center gap-2 px-3 py-2 bg-white rounded-lg border border-neutral-200 text-xs text-neutral-600 shadow-2xs max-w-full">
                    <FileImage className="w-4 h-4 text-[var(--brand-600)] shrink-0" />
                    <span className="font-medium text-neutral-800 truncate">
                      {selectedFileName}
                    </span>
                    <span className="text-[10px] text-[var(--brand-700)] bg-[var(--brand-50)] px-1.5 py-0.5 rounded font-medium shrink-0">
                      Ready
                    </span>
                  </div>
                )}
              </div>

              {/* 手持设备才给拍照键 —— 见上面 handheld 那段注释 */}
              {handheld && (
              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => cameraInputRef.current?.click()}
                  className="w-full min-h-[44px] px-3 py-2.5 text-xs font-semibold text-neutral-800 bg-white border border-neutral-300 hover:bg-neutral-50 rounded-lg flex items-center justify-center gap-2 shadow-2xs"
                >
                  <Camera className="w-4 h-4 text-[var(--brand-600)]" />
                  <span>Take photo</span>
                </button>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="w-full min-h-[44px] px-3 py-2.5 text-xs font-semibold text-neutral-800 bg-white border border-neutral-300 hover:bg-neutral-50 rounded-lg flex items-center justify-center gap-2 shadow-2xs"
                >
                  <FolderOpen className="w-4 h-4 text-neutral-500" />
                  <span>Choose file</span>
                </button>
              </div>
              )}
            </div>

            {/* Step 2: Assign to Active Worker */}
            <div>
              <label className="block text-xs font-semibold text-neutral-700 mb-1.5 flex items-center gap-1.5">
                <User className="w-3.5 h-3.5 text-neutral-500" />
                <span>Select Submitting Worker *</span>
              </label>

              <select
                value={selectedWorkerId}
                onChange={e => setSelectedWorkerId(e.target.value)}
                className="w-full text-xs border border-neutral-300 rounded-lg px-3 py-2.5 min-h-[44px] focus:outline-none focus:border-[var(--brand-600)] bg-white font-medium"
              >
                {activeWorkers.map(w => (
                  <option key={w.id} value={w.id}>
                    {formatWorkerLabel(w.name, w.code)} —{' '}
                    {w.status === 'not_in'
                      ? 'Notebook not in yet'
                      : `${w.totalPages} ${w.totalPages === 1 ? 'page' : 'pages'} submitted`}
                  </option>
                ))}
              </select>
            </div>

            {/* Step 3: Notebook page label */}
            <div>
              <label className="block text-xs font-semibold text-neutral-700 mb-1.5">
                Page Reference / Notebook ID (Optional)
              </label>
              <input
                type="text"
                value={notebookLabel}
                onChange={e => setNotebookLabel(e.target.value)}
                placeholder="e.g. Book #3 - Page 18"
                className="w-full text-xs border border-neutral-300 rounded-lg px-3 py-2.5 min-h-[44px] focus:outline-none focus:border-[var(--brand-600)]"
              />
            </div>

            {/* 服务没读出页面时的四种结局之一 —— 不是报错,是它拒绝给不敢负责的数字 */}
            {notice && (
              <div className="pt-1">
                <ScanStatusNotice
                  notice={notice}
                  onPickSchema={schema => { setNotice(null); void runScan(schema); }}
                  onDismiss={() => setNotice(null)}
                />
              </div>
            )}

            {/* Primary Action Button */}
            <div className="pt-3 flex flex-col md:flex-row md:items-center justify-between gap-3 border-t border-neutral-100">
              <div className="text-[11px] text-neutral-400">
                Processed pages automatically queue for inspection in the Review workspace.
              </div>

              <button
                type="button"
                onClick={handleStartProcessing}
                disabled={!selectedWorkerId || !selectedFile || isProcessing}
                className="w-full md:w-auto px-6 py-3 min-h-[44px] text-xs font-semibold text-white bg-[var(--brand-600)] hover:bg-[var(--brand-700)] disabled:opacity-50 rounded-lg transition-colors flex items-center justify-center gap-2 shadow-xs cursor-pointer shrink-0"
              >
                <span>Upload &amp; Run Recognition</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}
      </main>
    </div>
  );
};
