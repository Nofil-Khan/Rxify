import type { RxRankPredictResponse } from '../../lib/rxrankApi';

interface TelemetryStripProps {
  result: RxRankPredictResponse;
}

/** Compact summary strip displaying extracted V5 attributes and baseline comparison. */
export function TelemetryStrip({ result }: TelemetryStripProps) {
  return (
    <section className="grid grid-cols-2 lg:grid-cols-5 gap-3" aria-label="Extraction telemetry">
      <div className="glass-panel p-4">
        <span className="text-[11px] font-mono text-mint-300/65">Parsed Name</span>
        <div className="text-sm font-mono font-semibold text-mint-400 mt-1">{result.search_name}</div>
      </div>
      <div className="glass-panel p-4">
        <span className="text-[11px] font-mono text-mint-300/65">Observed Strength / Form</span>
        <div className="text-sm font-mono text-mint-300 mt-1">
          {result.observed_strength_mg ? `${result.observed_strength_mg} mg` : 'UNKNOWN'} ·{' '}
          {result.observed_form ?? 'UNKNOWN'}
        </div>
      </div>
      <div className="glass-panel p-4">
        <span className="text-[11px] font-mono text-mint-300/65">Retrieved / Compatible</span>
        <div className="text-sm font-mono text-mint-300 mt-1">
          {result.total_candidates_retrieved} / {result.compatible_candidates_count} ({result.inference_ms} ms)
        </div>
      </div>
      <div className="glass-panel p-4">
        <span className="text-[11px] font-mono text-mint-300/65">Families Indexed</span>
        <div className="text-sm font-mono text-mint-300 mt-1">
          {result.total_families_indexed.toLocaleString()}
        </div>
      </div>
      <div className="glass-panel p-4">
        <span className="text-[11px] font-mono text-mint-300/65">Current 5-Tier Matcher</span>
        <div className="text-xs font-mono text-mint-300 mt-1">
          {result.current_matcher_comparison
            ? `${result.current_matcher_comparison.status}: ${result.current_matcher_comparison.matched_name ?? '—'}`
            : 'Skipped'}
        </div>
      </div>
    </section>
  );
}
