import { Info } from 'lucide-react';
import type { RxRankPredictResponse } from '../../lib/rxrankApi';
import { CandidateTable } from './CandidateTable';
import { TelemetryStrip } from './TelemetryStrip';

interface LiveResultsSectionProps {
  result: RxRankPredictResponse | null;
  error: string | null;
  showDebugAll: boolean;
  onToggleDebug: () => void;
}

/** Renders Live Query results: telemetry, warning notice, leader families, and debug pool. */
export function LiveResultsSection({
  result,
  error,
  showDebugAll,
  onToggleDebug,
}: LiveResultsSectionProps) {
  return (
    <div className="space-y-5">
      {error && (
        <div className="glass-panel p-4 border-danger-text/40 text-sm text-danger-text" role="alert">
          {error}
        </div>
      )}

      {result && (
        <div className="space-y-5">
          <TelemetryStrip result={result} />
          <div className="glass-panel p-4 flex items-center gap-2.5 text-xs text-mint-300/90">
            <Info className="w-4 h-4 text-mint-400 shrink-0" aria-hidden="true" />
            <span>{result.status_message}</span>
          </div>
          <CandidateTable title="Strongest Competing Product Families" candidates={result.leading_products} />
          <CandidateTable title="Ranked Formulation Candidates" candidates={result.candidates} />
          <div>
            <button
              type="button"
              onClick={onToggleDebug}
              className="glass-chip px-3.5 py-2 text-xs font-mono text-mint-300/80 hover:text-mint-300 focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
            >
              {showDebugAll ? 'Hide' : 'Show'} Raw Unfiltered Candidates ({result.all_candidates_debug.length})
            </button>
            {showDebugAll && (
              <div className="mt-3">
                <CandidateTable title="Debug: All Retrieved Pairs" candidates={result.all_candidates_debug} />
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
