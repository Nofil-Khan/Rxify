import type { RxRankBatchItemResult } from '../../lib/rxrankApi';
import { BridgeBadge } from './BridgeBadge';

interface BatchResultsTableProps {
  results: RxRankBatchItemResult[];
}

/** Side-by-side table comparing batch V5 predictions against Postgres bridge and baseline matcher. */
export function BatchResultsTable({ results }: BatchResultsTableProps) {
  if (results.length === 0) return null;

  return (
    <section className="glass-panel p-5 overflow-x-auto" aria-label="Batch comparison results">
      <table className="w-full text-left border-collapse text-xs">
        <thead>
          <tr className="border-b border-mint-400/15 font-mono text-[11px] uppercase text-mint-300/65">
            <th className="py-2 pr-3">Raw OCR Query</th>
            <th className="py-2 pr-3">Expected / Actual</th>
            <th className="py-2 pr-3">RxRank V5 Top-1</th>
            <th className="py-2 pr-3">V5 Score</th>
            <th className="py-2 pr-3">PG Bridge</th>
            <th className="py-2">Current Matcher (Tiers 1-4)</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-mint-400/10">
          {results.map((r, idx) => (
            <tr key={`${r.input.raw_query}-${idx}`} className="hover:bg-bg-2/40">
              <td className="py-3 pr-3 font-mono text-mint-300">
                <div>{r.input.raw_query}</div>
                <div className="text-[10px] text-mint-300/60">parsed: {r.search_name}</div>
              </td>
              <td className="py-3 pr-3 text-mint-300/80">{r.input.actual ?? '—'}</td>
              <td className="py-3 pr-3">
                {r.top1 ? (
                  <div>
                    <span className="font-medium text-mint-400">{r.top1.brand_name}</span>
                    <div className="text-[10px] text-mint-300/60">{r.top1.source}</div>
                  </div>
                ) : (
                  <span className="text-warning-text">No candidate</span>
                )}
              </td>
              <td className="py-3 pr-3 font-mono text-mint-300">
                {r.top1 ? r.top1.ml_score.toFixed(3) : '—'}
              </td>
              <td className="py-3 pr-3">
                <BridgeBadge bridge={r.top1?.bridge ?? null} />
              </td>
              <td className="py-3 text-[11px]">
                {r.current_matcher_comparison ? (
                  <div>
                    <span className="font-mono text-mint-300">{r.current_matcher_comparison.status}</span>
                    {r.current_matcher_comparison.matched_name && (
                      <div className="text-mint-300/75">
                        {r.current_matcher_comparison.matched_name} #{r.current_matcher_comparison.medicine_id}
                      </div>
                    )}
                  </div>
                ) : (
                  '—'
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
