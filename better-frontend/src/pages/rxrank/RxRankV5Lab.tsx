import { useCallback, useEffect, useState } from 'react';
import { Link } from '@tanstack/react-router';
import { ArrowLeft } from 'lucide-react';
import {
  fetchOcrSamples, fetchRxRankStatus, predictRxRank,
  type CatalogMode, type OcrSampleItem, type RxRankPredictResponse, type RxRankStatusResponse,
} from '../../lib/rxrankApi';
import { RxRankHeader } from './RxRankHeader';
import { QueryControlsPanel } from './QueryControlsPanel';
import { LiveResultsSection } from './LiveResultsSection';
import { BatchTestTab } from './BatchTestTab';
import { ValidationMetricsTab } from './ValidationMetricsTab';
import { OcrUploadTab } from './OcrUploadTab';

type LabTab = 'ocr' | 'live' | 'batch' | 'validation';

const TABS: [LabTab, string][] = [
  ['ocr', 'Upload Rx (Gemini OCR)'],
  ['live', 'Live Query Lab'],
  ['batch', 'Batch OCR Test'],
  ['validation', 'Model & Validation Metrics'],
];

/** Standalone isolated RxRank V5 testing lab page mounted at `/rxrank-v5`. */
export default function RxRankV5Lab() {
  const [activeTab, setActiveTab] = useState<LabTab>('ocr');
  const [catalogMode, setCatalogMode] = useState<CatalogMode>('combined');
  const [rawQuery, setRawQuery] = useState('Tab. pan top 40mg');
  const [overrideName, setOverrideName] = useState('');
  const [topFamilies, setTopFamilies] = useState(10);
  const [marginThreshold, setMarginThreshold] = useState(0.05);
  const [hideConflicts, setHideConflicts] = useState(true);
  const [resolveBridge, setResolveBridge] = useState(true);
  const [compareMatcher, setCompareMatcher] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RxRankPredictResponse | null>(null);
  const [status, setStatus] = useState<RxRankStatusResponse | null>(null);
  const [samples, setSamples] = useState<OcrSampleItem[]>([]);
  const [showDebugAll, setShowDebugAll] = useState(false);

  const runPrediction = useCallback(async (q: string, override: string, mode: CatalogMode) => {
    if (!q.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await predictRxRank({
        raw_query: q, catalog_mode: mode, override_name: override.trim() || null,
        top_families: topFamilies, hide_conflicts: hideConflicts, margin_threshold: marginThreshold,
        resolve_bridge: resolveBridge, compare_current_matcher: compareMatcher,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Prediction failed');
    } finally {
      setLoading(false);
    }
  }, [topFamilies, hideConflicts, marginThreshold, resolveBridge, compareMatcher]);

  useEffect(() => {
    void fetchRxRankStatus().then(setStatus).catch(() => undefined);
    void fetchOcrSamples().then((d) => setSamples(d.curated)).catch(() => undefined);
    void runPrediction('Tab. pan top 40mg', '', 'combined');
  }, []);

  return (
    <main className="min-h-screen bg-bg-0 text-mint-300 px-4 py-6 sm:px-8">
      <div className="max-w-7xl mx-auto space-y-5">
        <div className="flex items-center justify-between">
          <Link to="/" className="inline-flex items-center gap-1.5 text-xs font-mono text-mint-400 hover:text-mint-300 focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none rounded-lg px-2 py-1">
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            Back to Rxify Home
          </Link>
          <span className="text-[11px] font-mono text-mint-300/50">Branch: testing-rxrank-v5 · Read-only inference</span>
        </div>

        <RxRankHeader catalogMode={catalogMode} onModeChange={(mode) => { setCatalogMode(mode); void runPrediction(rawQuery, overrideName, mode); }} status={status} />

        <nav className="flex flex-wrap gap-2" aria-label="RxRank testing sections">
          {TABS.map(([id, label]) => (
            <button key={id} type="button" onClick={() => setActiveTab(id)} className={`px-4 py-2 rounded-xl text-xs font-mono transition-colors focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none ${activeTab === id ? 'bg-mint-400 text-bg-0 font-bold' : 'glass-chip text-mint-300/80 hover:text-mint-300'}`}>
              {label}
            </button>
          ))}
        </nav>

        {activeTab === 'ocr' && (
          <OcrUploadTab
            catalogMode={catalogMode} topFamilies={topFamilies} marginThreshold={marginThreshold}
            hideConflicts={hideConflicts} resolveBridge={resolveBridge} compareMatcher={compareMatcher}
            onInspectInLiveLab={(composed, searchName) => {
              setRawQuery(composed); setOverrideName(searchName); setActiveTab('live');
              void runPrediction(composed, searchName, catalogMode);
            }}
          />
        )}

        {activeTab === 'live' && (
          <div className="space-y-5">
            <QueryControlsPanel
              rawQuery={rawQuery} overrideName={overrideName} topFamilies={topFamilies} marginThreshold={marginThreshold}
              hideConflicts={hideConflicts} resolveBridge={resolveBridge} compareMatcher={compareMatcher} loading={loading} samples={samples}
              onRawQueryChange={setRawQuery} onOverrideNameChange={setOverrideName} onTopFamiliesChange={setTopFamilies}
              onMarginThresholdChange={setMarginThreshold} onHideConflictsChange={setHideConflicts} onResolveBridgeChange={setResolveBridge}
              onCompareMatcherChange={setCompareMatcher} onSubmit={() => void runPrediction(rawQuery, overrideName, catalogMode)}
              onSelectPreset={(item) => { setRawQuery(item.raw_query); setOverrideName(''); void runPrediction(item.raw_query, '', catalogMode); }}
            />
            <LiveResultsSection result={result} error={error} showDebugAll={showDebugAll} onToggleDebug={() => setShowDebugAll((prev) => !prev)} />
          </div>
        )}

        {activeTab === 'batch' && (
          <BatchTestTab catalogMode={catalogMode} curatedSamples={samples} topFamilies={topFamilies} hideConflicts={hideConflicts} />
        )}
        {activeTab === 'validation' && <ValidationMetricsTab status={status} />}
      </div>
    </main>
  );
}
