import { FlaskConical } from 'lucide-react';
import type { OcrMedicationPrediction } from '../../lib/rxrankApi';
import { BridgeBadge } from './BridgeBadge';

interface OcrMedicationCardProps {
  index: number;
  item: OcrMedicationPrediction;
  onInspectInLiveLab: (composedQuery: string, searchName: string) => void;
}

/** Displays one Gemini-extracted medicine alongside its V5 top candidates and PG bridge. */
export function OcrMedicationCard({ index, item, onInspectInLiveLab }: OcrMedicationCardProps) {
  const top1 = item.top_candidates[0] ?? null;

  return (
    <article className="glass-panel p-5 space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between border-b border-mint-400/15 pb-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="glass-chip px-2.5 py-0.5 text-[11px] font-mono text-mint-400">
              #{index + 1} · GEMINI RAW
            </span>
            <h3 className="text-base font-semibold text-mint-300 font-mono">{item.raw_name}</h3>
            {item.extraction_confidence && (
              <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-full bg-bg-2 text-mint-300/80 border border-mint-400/15">
                conf: {item.extraction_confidence}
              </span>
            )}
          </div>
          <p className="text-xs text-mint-300/75 font-mono">
            Dosage: {item.dosage ?? '—'} · Form: {item.form ?? '—'} · Freq: {item.frequency ?? item.frequency_raw ?? '—'}
            {item.duration ? ` · ${item.duration}` : ''}
          </p>
          <p className="text-[11px] text-mint-300/60 font-mono">
            V5 Query: <span className="text-mint-300/90">{item.composed_query}</span> → parsed:{' '}
            <span className="text-mint-400">{item.search_name}</span> ({item.inference_ms} ms)
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {item.current_matcher_comparison && (
            <div className="px-2.5 py-1.5 rounded-xl bg-bg-2/70 border border-mint-400/15 text-[11px] font-mono">
              <span className="text-mint-300/60">Old Matcher: </span>
              <span className="text-mint-300">{item.current_matcher_comparison.status}</span>
              {item.current_matcher_comparison.matched_name && (
                <span className="text-mint-400"> ({item.current_matcher_comparison.matched_name})</span>
              )}
            </div>
          )}
          <button
            type="button"
            onClick={() => onInspectInLiveLab(item.composed_query, item.search_name)}
            className="px-3 py-1.5 rounded-xl bg-emerald-500/15 border border-emerald-500/35 text-xs font-mono text-mint-400 hover:bg-emerald-500/25 flex items-center gap-1.5 focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
          >
            <FlaskConical className="w-3.5 h-3.5" aria-hidden="true" />
            Tune in Live Lab
          </button>
        </div>
      </div>

      {top1 ? (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-mint-400/10 font-mono text-[10px] uppercase text-mint-300/60">
                <th className="py-1.5 pr-3">#</th>
                <th className="py-1.5 pr-3">Source</th>
                <th className="py-1.5 pr-3">V5 Candidate</th>
                <th className="py-1.5 pr-3">Score</th>
                <th className="py-1.5 pr-3">Dose / Form</th>
                <th className="py-1.5">PG Inventory Bridge</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-mint-400/10">
              {item.top_candidates.map((c) => (
                <tr key={`${c.source}-${c.source_id}-${c.rank}`} className={c.rank === 1 ? 'bg-emerald-500/5' : ''}>
                  <td className="py-2 pr-3 font-mono text-mint-400">{c.rank}</td>
                  <td className="py-2 pr-3 font-mono text-[10px] text-mint-300/80">{c.source}</td>
                  <td className="py-2 pr-3">
                    <div className="font-medium text-mint-300">{c.brand_name}</div>
                    <div className="text-[11px] text-mint-300/60">{c.generic_name}</div>
                  </td>
                  <td className="py-2 pr-3 font-mono font-semibold text-mint-400">{c.ml_score.toFixed(4)}</td>
                  <td className="py-2 pr-3 font-mono text-[10px] text-mint-300/75">
                    {c.strength_status} / {c.form_status}
                  </td>
                  <td className="py-2">
                    <BridgeBadge bridge={c.bridge} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-xs text-warning-text">{item.status_message}</p>
      )}
    </article>
  );
}
