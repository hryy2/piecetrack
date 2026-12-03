import React from 'react';
import { AlertTriangle, Camera, HelpCircle, WifiOff } from 'lucide-react';
import type { ScanResult } from '../api/client';

/**
 * What to show when the service did not return a page.
 *
 * Three of the four scan outcomes are not failures of the software — they are the software
 * declining to produce numbers it cannot stand behind. The interface has to make that
 * distinction visible, because a blurry photograph read confidently is the failure mode
 * that actually costs someone money.
 */

/** Only the outcomes that are not a page. 'ok' never reaches this component. */
export type FailedScan = Exclude<ScanResult, { status: 'ok' }>;

export type ScanNotice =
  | { kind: FailedScan['status']; result: FailedScan }
  | { kind: 'offline'; message: string };

interface Props {
  notice: ScanNotice;
  /** Re-run the scan telling the service which ledger format this is. */
  onPickSchema?: (schema: '5' | '6') => void;
  onDismiss: () => void;
}

const SCHEMA_LABEL: Record<string, string> = {
  '6': 'Product ledger — date, product, size, quantity, rate',
  '5': 'Colour ledger — date, quantity, unit, colour',
};

export const ScanStatusNotice: React.FC<Props> = ({ notice, onPickSchema, onDismiss }) => {
  if (notice.kind === 'offline') {
    return (
      <Shell tone="warn" icon={<WifiOff className="w-4 h-4" />} title="Recognition service not reachable"
             onDismiss={onDismiss}>
        <p>{notice.message}</p>
        <p className="mt-1.5 text-neutral-500">
          Start it with <code className="font-mono text-[11px] bg-neutral-100 px-1 py-0.5 rounded">
          cd e2e &amp;&amp; uvicorn api:app --port 8077</code>, or set
          <code className="font-mono text-[11px] bg-neutral-100 px-1 py-0.5 rounded ml-1">VITE_API_BASE</code>.
        </p>
      </Shell>
    );
  }

  const r = notice.result;

  if (r.status === 'retake') {
    return (
      <Shell tone="warn" icon={<Camera className="w-4 h-4" />} title="Take the photo again"
             onDismiss={onDismiss}>
        <p>{r.message}</p>
        <p className="mt-1.5 text-neutral-500">
          Sharpness {r.photo.清晰度} · brightness {r.photo.纸面亮度}. Rotation and compression do not
          matter much; focus and light do.
        </p>
      </Shell>
    );
  }

  if (r.status === 'ask_schema') {
    return (
      <Shell tone="ask" icon={<HelpCircle className="w-4 h-4" />} title="Which ledger is this?"
             onDismiss={onDismiss}>
        <p>The service would not guess rather than risk reading the page as the wrong format.</p>
        <div className="mt-2.5 flex flex-col gap-1.5">
          {Object.keys(r.options).map(k => (
            <button
              key={k}
              onClick={() => onPickSchema?.(k as '5' | '6')}
              className="text-left text-xs px-3 py-2 rounded-lg border border-neutral-300 hover:border-[var(--brand-600)] hover:bg-[var(--brand-600)]/5 transition-colors"
            >
              <span className="font-semibold">{k} columns</span>
              <span className="block text-neutral-500 mt-0.5">{SCHEMA_LABEL[k] ?? r.options[k].join(' · ')}</span>
            </button>
          ))}
        </div>
      </Shell>
    );
  }

  return (
    <Shell tone="warn" icon={<AlertTriangle className="w-4 h-4" />} title="Could not read the table"
           onDismiss={onDismiss}>
      <p>{r.message}</p>
      {r.layout && <p className="mt-1.5 text-neutral-500">Layout: {r.layout}</p>}
    </Shell>
  );
};

const Shell: React.FC<{
  tone: 'warn' | 'ask';
  icon: React.ReactNode;
  title: string;
  onDismiss: () => void;
  children: React.ReactNode;
}> = ({ tone, icon, title, onDismiss, children }) => (
  <div
    role="status"
    className={`rounded-xl border px-4 py-3 text-xs ${
      tone === 'ask'
        ? 'border-[var(--brand-600)]/30 bg-[var(--brand-600)]/5'
        : 'border-amber-300/70 bg-amber-50'
    }`}
  >
    <div className="flex items-start gap-2.5">
      <span className={tone === 'ask' ? 'text-[var(--brand-700)]' : 'text-amber-700'}>{icon}</span>
      <div className="flex-1 min-w-0">
        <p className="font-semibold text-neutral-800">{title}</p>
        <div className="mt-1 text-neutral-600">{children}</div>
      </div>
      <button onClick={onDismiss} className="text-neutral-400 hover:text-neutral-700 text-xs px-1" aria-label="Dismiss">
        ✕
      </button>
    </div>
  </div>
);
