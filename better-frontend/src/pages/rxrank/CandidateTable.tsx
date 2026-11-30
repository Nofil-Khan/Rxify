import type { EvidenceStatus, RxRankCandidate } from '../../lib/rxrankApi';
import { BridgeBadge } from './BridgeBadge';

interface CandidateTableProps {
  title: string;
  candidates: RxRankCandidate[];
  emptyMessage?: string;
}

function evidenceClass(status: EvidenceStatus): string {
  if (status === 'MATCH') return 'bg-emerald-500/15 text-mint-400 border-emerald-500/30';
  if (status === 'CONFLICT') return 'bg-danger-text/15 text-danger-text border-danger-text/30';
  return 'bg-bg-2/80 text-mint-300/65 border-mint-400/15';
}

/** Ranked candidates grid showing V5 ranking evidence alongside Inventory Bridge state. */
export function CandidateTable({ title, candidates, emptyMessage }: CandidateTableProps) {
  return (
    <div className="glass-panel p-5 space-y-3 overflow-hidden">
      <div className="flex items-center justify-between">
        <h2 className="text-base font-serif font-semibold text-mint-300">{title}</h2>
        <span className="text-xs font-mono text-mint-300/60">{candidates.length} rows</span>
      </div>

      {candidates.length === 0 ? (
        <p className="text-sm text-mint-300/70 py-6 text-center">
          {emptyMessage ?? 'No candidates to display.'}
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-mint-400/15 font-mono text-[11px] uppercase tracking-wider text-mint-300/65">
                <th className="py-2.5 pr-3">#</th>
                <th className="py-2.5 pr-3">Source</th>
                <th className="py-2.5 pr-3">Candidate Formulation</th>
                <th className="py-2.5 pr-3">V5 Score</th>
                <th className="py-2.5 pr-3">Name / Full</th>
                <th className="py-2.5 pr-3">Strength</th>
                <th className="py-2.5 pr-3">Form</th>
                <th className="py-2.5">PG Inventory Bridge</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-mint-400/10">
              {candidates.map((c) => (
                <tr key={`${c.source}-${c.source_id}-${c.rank}`} className="hover:bg-bg-2/40">
                  <td className="py-3 pr-3 font-mono text-mint-400">{c.rank}</td>
                  <td className="py-3 pr-3">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-mono border ${
                        c.source === 'cdci'
                          ? 'bg-bg-2 text-mint-300 border-mint-400/25'
                          : 'bg-emerald-500/15 text-mint-400 border-emerald-500/35'
                      }`}
                    >
                      {c.source === 'cdci' ? 'CDCI' : 'PG RXNORM'}
                    </span>
                  </td>
                  <td className="py-3 pr-3 min-w-[230px]">
                    <div className="font-medium text-mint-300">{c.brand_name}</div>
                    <div className="text-[11px] text-mint-300/65">
                      Product: <span className="text-mint-300/90">{c.product_name}</span> · Salt: {c.generic_name}
                    </div>
                  </td>
                  <td className="py-3 pr-3 font-mono font-semibold text-mint-400">
                    {c.ml_score.toFixed(4)}
                  </td>
                  <td className="py-3 pr-3 font-mono text-mint-300/80">
                    {c.name_similarity.toFixed(2)} / {c.full_name_similarity.toFixed(2)}
                  </td>
                  <td className="py-3 pr-3 space-y-1">
                    <span className={`inline-block px-2 py-0.5 rounded-full border text-[10px] font-mono ${evidenceClass(c.strength_status)}`}>
                      {c.strength_status}
                    </span>
                    <div className="text-[10px] text-mint-300/60 font-mono">
                      {c.strength_display ?? c.strength_mg ?? '—'}
                    </div>
                  </td>
                  <td className="py-3 pr-3 space-y-1">
                    <span className={`inline-block px-2 py-0.5 rounded-full border text-[10px] font-mono ${evidenceClass(c.form_status)}`}>
                      {c.form_status}
                    </span>
                    <div className="text-[10px] text-mint-300/60">
                      {c.form ?? c.form_display ?? '—'}
                    </div>
                  </td>
                  <td className="py-3 min-w-[210px]">
                    <BridgeBadge bridge={c.bridge} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
