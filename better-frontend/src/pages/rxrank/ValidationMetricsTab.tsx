import type { RxRankStatusResponse } from '../../lib/rxrankApi';

interface ValidationMetricsTabProps {
  status: RxRankStatusResponse | null;
}

function pct(val: string | number | undefined): string {
  if (val === undefined || val === '') return 'n/a';
  const n = Number(val);
  return Number.isFinite(n) ? `${(n * 100).toFixed(2)}%` : 'n/a';
}

/** Displays V5 training metadata, scenario-level Hit@K accuracy, and documented limitations. */
export function ValidationMetricsTab({ status }: ValidationMetricsTabProps) {
  if (!status) {
    return (
      <div className="glass-panel p-6 text-sm text-mint-300/70">
        Loading model status and validation metrics...
      </div>
    );
  }

  const val = status.validation_summary;
  const meta = status.metadata;

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="glass-panel p-4">
          <span className="text-[11px] font-mono uppercase text-mint-300/65">Validation Hit@1</span>
          <div className="text-2xl font-mono font-bold text-mint-400 mt-1">{pct(val.ml_plausible_hit1)}</div>
          <span className="text-[11px] text-mint-300/65">Baseline: {pct(val.baseline_plausible_hit1)}</span>
        </div>
        <div className="glass-panel p-4">
          <span className="text-[11px] font-mono uppercase text-mint-300/65">Validation Hit@3</span>
          <div className="text-2xl font-mono font-bold text-mint-400 mt-1">{pct(val.ml_plausible_hit3)}</div>
          <span className="text-[11px] text-mint-300/65">{val.queries_with_plausible_candidates ?? 0} positive queries</span>
        </div>
        <div className="glass-panel p-4">
          <span className="text-[11px] font-mono uppercase text-mint-300/65">Exact Source Top-1</span>
          <div className="text-2xl font-mono font-bold text-mint-300 mt-1">{pct(val.ml_exact_source_top1)}</div>
          <span className="text-[11px] text-mint-300/65">{meta.validation_pairs?.toLocaleString() ?? '0'} pairs</span>
        </div>
        <div className="glass-panel p-4">
          <span className="text-[11px] font-mono uppercase text-mint-300/65">Model Algorithm</span>
          <div className="text-sm font-mono font-semibold text-mint-300 mt-1 break-all">
            {meta.algorithm ?? 'logistic_regression'}
          </div>
          <span className="text-[11px] text-mint-300/65">{meta.version ?? 'rxrank_v5'}</span>
        </div>
      </div>

      <section className="glass-panel p-5 overflow-x-auto space-y-3" aria-label="Validation by scenario">
        <h2 className="text-base font-serif font-semibold text-mint-300">
          Validation Breakdown by Synthetic OCR Scenario
        </h2>
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="border-b border-mint-400/15 font-mono text-[11px] uppercase text-mint-300/65">
              <th className="py-2 pr-3">Scenario</th>
              <th className="py-2 pr-3">Queries</th>
              <th className="py-2 pr-3">ML Hit@1</th>
              <th className="py-2 pr-3">RapidFuzz Baseline</th>
              <th className="py-2 pr-3">ML Hit@3</th>
              <th className="py-2">Exact Source Top-1</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-mint-400/10 font-mono">
            {status.validation_by_scenario.map((row) => (
              <tr key={row.scenario} className="hover:bg-bg-2/40">
                <td className="py-2 pr-3 text-mint-300">{row.scenario}</td>
                <td className="py-2 pr-3 text-mint-300/75">{row.queries}</td>
                <td className="py-2 pr-3 text-mint-400 font-semibold">{pct(row.ml_plausible_hit1)}</td>
                <td className="py-2 pr-3 text-mint-300/75">{pct(row.baseline_plausible_hit1)}</td>
                <td className="py-2 pr-3 text-mint-300">{pct(row.ml_plausible_hit3)}</td>
                <td className="py-2 text-mint-300/80">{pct(row.ml_exact_source_top1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {meta.limitations && meta.limitations.length > 0 && (
        <section className="glass-panel p-5 space-y-2">
          <h2 className="text-base font-serif font-semibold text-warning-text">Model Scope &amp; Limitations</h2>
          <ul className="list-disc pl-5 space-y-1 text-xs text-mint-300/80">
            {meta.limitations.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
