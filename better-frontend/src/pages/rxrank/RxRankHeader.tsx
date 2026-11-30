import { FlaskConical, ArrowRight, Layers, ShieldAlert } from 'lucide-react';
import type { CatalogMode, RxRankStatusResponse } from '../../lib/rxrankApi';

interface RxRankHeaderProps {
  catalogMode: CatalogMode;
  onModeChange: (mode: CatalogMode) => void;
  status: RxRankStatusResponse | null;
}

const MODE_OPTIONS: { id: CatalogMode; label: string; hint: string }[] = [
  { id: 'combined', label: 'Combined (CDCI + Postgres)', hint: 'All sources merged' },
  { id: 'cdci', label: 'CDCI Only (93.7k)', hint: 'Training catalog parity' },
  { id: 'postgres_rxnorm', label: 'Postgres RxNorm (12.1k)', hint: 'App inventory catalog' },
];

/** Top header showing pipeline isolation status and selectable catalog adapters. */
export function RxRankHeader({ catalogMode, onModeChange, status }: RxRankHeaderProps) {
  const hit1 = status?.validation_summary.ml_plausible_hit1;

  return (
    <header className="glass-panel p-6 flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="glass-chip px-3 py-1 text-xs font-mono text-mint-300 flex items-center gap-1.5">
            <FlaskConical className="w-3.5 h-3.5 text-mint-400" aria-hidden="true" />
            ISOLATED TESTING ROUTE · /rxrank-v5
          </span>
          {hit1 !== undefined && (
            <span className="glass-chip px-3 py-1 text-xs font-mono text-emerald-500">
              V5 Hit@1: {(hit1 * 100).toFixed(2)}%
            </span>
          )}
        </div>
        <h1 className="text-2xl sm:text-3xl font-serif font-semibold text-mint-300 tracking-tight">
          RxRank V5 Candidate Reranker &amp; Inventory Bridge Lab
        </h1>
        <p className="text-xs sm:text-sm text-mint-300/75 flex flex-wrap items-center gap-1.5">
          <span>1. Catalog Adapters</span>
          <ArrowRight className="w-3.5 h-3.5 text-mint-400" aria-hidden="true" />
          <span>2. Unified Retriever (Unchanged V5 Model)</span>
          <ArrowRight className="w-3.5 h-3.5 text-mint-400" aria-hidden="true" />
          <span>3. Conservative PG Inventory Bridge</span>
        </p>
      </div>

      <div className="flex flex-col gap-2">
        <span className="text-[11px] font-mono uppercase tracking-wider text-mint-300/70 flex items-center gap-1.5">
          <Layers className="w-3.5 h-3.5 text-mint-400" aria-hidden="true" />
          Active Catalog Source
        </span>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Catalog adapter mode">
          {MODE_OPTIONS.map((opt) => {
            const active = catalogMode === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                aria-pressed={active}
                onClick={() => onModeChange(opt.id)}
                title={opt.hint}
                className={`px-3.5 py-2 rounded-xl text-xs font-medium transition-colors focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none ${
                  active
                    ? 'bg-emerald-500 text-bg-0 font-semibold'
                    : 'bg-bg-2/70 text-mint-300/85 border border-mint-400/20 hover:bg-bg-2'
                }`}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
        <div className="flex items-center gap-1.5 text-[11px] text-warning-text">
          <ShieldAlert className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
          <span>Main app prescription ingestion &amp; dispensary workflows are completely untouched.</span>
        </div>
      </div>
    </header>
  );
}
