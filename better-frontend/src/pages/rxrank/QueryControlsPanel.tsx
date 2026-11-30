import { Search } from 'lucide-react';
import type { OcrSampleItem } from '../../lib/rxrankApi';
import { SampleChipsBar } from './SampleChipsBar';

interface QueryControlsPanelProps {
  rawQuery: string;
  overrideName: string;
  topFamilies: number;
  marginThreshold: number;
  hideConflicts: boolean;
  resolveBridge: boolean;
  compareMatcher: boolean;
  loading: boolean;
  samples: OcrSampleItem[];
  onRawQueryChange: (v: string) => void;
  onOverrideNameChange: (v: string) => void;
  onTopFamiliesChange: (v: number) => void;
  onMarginThresholdChange: (v: number) => void;
  onHideConflictsChange: (v: boolean) => void;
  onResolveBridgeChange: (v: boolean) => void;
  onCompareMatcherChange: (v: boolean) => void;
  onSubmit: () => void;
  onSelectPreset: (item: OcrSampleItem) => void;
}

/** Interactive query form, parameter sliders, and curated OCR quick-fill chips. */
export function QueryControlsPanel({
  rawQuery,
  overrideName,
  topFamilies,
  marginThreshold,
  hideConflicts,
  resolveBridge,
  compareMatcher,
  loading,
  samples,
  onRawQueryChange,
  onOverrideNameChange,
  onTopFamiliesChange,
  onMarginThresholdChange,
  onHideConflictsChange,
  onResolveBridgeChange,
  onCompareMatcherChange,
  onSubmit,
  onSelectPreset,
}: QueryControlsPanelProps) {
  return (
    <section className="glass-panel p-5 space-y-4" aria-label="RxRank query controls">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSubmit();
        }}
        className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end"
      >
        <div className="md:col-span-5 space-y-1.5">
          <label htmlFor="rxrank-raw-input" className="text-xs font-mono text-mint-300/80 block">
            Raw OCR Medicine Text
          </label>
          <input
            id="rxrank-raw-input"
            type="text"
            value={rawQuery}
            onChange={(e) => onRawQueryChange(e.target.value)}
            placeholder="e.g. Tab. pan top 40mg"
            className="w-full rounded-xl bg-bg-0/80 border border-mint-400/25 px-3.5 py-2.5 text-sm text-mint-300 placeholder:text-mint-300/40 focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
          />
        </div>

        <div className="md:col-span-5 space-y-1.5">
          <label htmlFor="rxrank-override-input" className="text-xs font-mono text-mint-300/80 block">
            Override Retrieval Name (optional)
          </label>
          <input
            id="rxrank-override-input"
            type="text"
            value={overrideName}
            onChange={(e) => onOverrideNameChange(e.target.value)}
            placeholder="Auto-extracted if blank"
            className="w-full rounded-xl bg-bg-0/80 border border-mint-400/25 px-3.5 py-2.5 text-sm text-mint-300 placeholder:text-mint-300/40 focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
          />
        </div>

        <div className="md:col-span-2">
          <button
            type="submit"
            disabled={loading || !rawQuery.trim()}
            aria-label="Run RxRank V5 prediction"
            className="w-full flex items-center justify-center gap-2 rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-bg-0 hover:bg-mint-400 disabled:opacity-50 transition-colors focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
          >
            <Search className="w-4 h-4" aria-hidden="true" />
            {loading ? 'Scoring...' : 'Rank'}
          </button>
        </div>
      </form>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 pt-1 border-t border-mint-400/10 text-xs text-mint-300/85">
        <label className="space-y-1">
          <span className="font-mono flex justify-between">
            <span>Top Product Families</span>
            <strong className="text-mint-400">{topFamilies}</strong>
          </span>
          <input
            type="range"
            min={5}
            max={50}
            step={5}
            value={topFamilies}
            onChange={(e) => onTopFamiliesChange(Number(e.target.value))}
            aria-label="Retrieve top product families"
            className="w-full accent-emerald-500 focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
          />
        </label>

        <label className="space-y-1">
          <span className="font-mono flex justify-between">
            <span>Rival Gap Threshold</span>
            <strong className="text-mint-400">{marginThreshold.toFixed(2)}</strong>
          </span>
          <input
            type="range"
            min={0}
            max={0.3}
            step={0.01}
            value={marginThreshold}
            onChange={(e) => onMarginThresholdChange(Number(e.target.value))}
            aria-label="Rival score gap threshold"
            className="w-full accent-emerald-500 focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
          />
        </label>

        <div className="md:col-span-2 flex flex-wrap items-center gap-4">
          <label className="flex items-center gap-2 cursor-pointer">
            <input type="checkbox" checked={hideConflicts} onChange={(e) => onHideConflictsChange(e.target.checked)} className="rounded accent-emerald-500" />
            <span>Hide conflicts</span>
          </label>
          <label className="flex items-center gap-2 cursor-pointer">
            <input type="checkbox" checked={resolveBridge} onChange={(e) => onResolveBridgeChange(e.target.checked)} className="rounded accent-emerald-500" />
            <span>Run PG Inventory Bridge</span>
          </label>
          <label className="flex items-center gap-2 cursor-pointer">
            <input type="checkbox" checked={compareMatcher} onChange={(e) => onCompareMatcherChange(e.target.checked)} className="rounded accent-emerald-500" />
            <span>Compare 5-Tier Matcher</span>
          </label>
        </div>
      </div>

      <SampleChipsBar samples={samples} onSelect={onSelectPreset} />
    </section>
  );
}
