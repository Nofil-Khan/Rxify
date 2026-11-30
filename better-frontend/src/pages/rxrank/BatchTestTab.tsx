import { useState } from 'react';
import { Play, ListChecks } from 'lucide-react';
import {
  predictRxRankBatch,
  type CatalogMode,
  type OcrSampleItem,
  type RxRankBatchItemResult,
} from '../../lib/rxrankApi';
import { BatchResultsTable } from './BatchResultsTable';

interface BatchTestTabProps {
  catalogMode: CatalogMode;
  curatedSamples: OcrSampleItem[];
  topFamilies: number;
  hideConflicts: boolean;
}

/** Batch benchmark runner comparing Raw OCR -> V5 Top-1 -> PG Bridge -> Current Matcher. */
export function BatchTestTab({
  catalogMode,
  curatedSamples,
  topFamilies,
  hideConflicts,
}: BatchTestTabProps) {
  const [rawLines, setRawLines] = useState<string>(
    curatedSamples.slice(0, 8).map((s) => s.raw_query).join('\n'),
  );
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<RxRankBatchItemResult[]>([]);

  const handleLoadAllCurated = () => {
    setRawLines(curatedSamples.map((s) => s.raw_query).join('\n'));
  };

  const handleRunBatch = async () => {
    const lines = rawLines.split('\n').map((l) => l.trim()).filter(Boolean);
    if (lines.length === 0) return;

    const actualMap = new Map(curatedSamples.map((s) => [s.raw_query.toLowerCase(), s.actual ?? null]));
    setRunning(true);
    setError(null);
    try {
      const data = await predictRxRankBatch({
        queries: lines.slice(0, 50).map((q) => ({
          raw_query: q,
          actual: actualMap.get(q.toLowerCase()) ?? null,
        })),
        catalog_mode: catalogMode,
        top_families: topFamilies,
        hide_conflicts: hideConflicts,
        compare_current_matcher: true,
      });
      setResults(data.results);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Batch evaluation failed');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-5">
      <section className="glass-panel p-5 space-y-3" aria-label="Batch OCR test input">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <label htmlFor="rxrank-batch-lines" className="text-sm font-serif font-semibold text-mint-300">
            Batch Raw OCR Strings (one per line, max 50)
          </label>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={handleLoadAllCurated}
              className="px-3 py-1.5 rounded-xl bg-bg-2/80 border border-mint-400/20 text-xs text-mint-300 hover:bg-bg-2 flex items-center gap-1.5 focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
            >
              <ListChecks className="w-3.5 h-3.5 text-mint-400" aria-hidden="true" />
              Load All Curated OCR Cases
            </button>
            <button
              type="button"
              onClick={handleRunBatch}
              disabled={running || !rawLines.trim()}
              className="px-4 py-1.5 rounded-xl bg-emerald-500 text-bg-0 text-xs font-semibold hover:bg-mint-400 disabled:opacity-50 flex items-center gap-1.5 focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
            >
              <Play className="w-3.5 h-3.5" aria-hidden="true" />
              {running ? 'Running Batch...' : 'Run Batch Comparison'}
            </button>
          </div>
        </div>

        <textarea
          id="rxrank-batch-lines"
          rows={6}
          value={rawLines}
          onChange={(e) => setRawLines(e.target.value)}
          className="w-full rounded-xl bg-bg-0/80 border border-mint-400/25 p-3 text-xs font-mono text-mint-300 focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
        />
        {error && <p className="text-xs text-danger-text">{error}</p>}
      </section>

      <BatchResultsTable results={results} />
    </div>
  );
}
