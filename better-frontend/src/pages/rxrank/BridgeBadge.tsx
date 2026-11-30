import { CheckCircle2, AlertTriangle, HelpCircle, Package } from 'lucide-react';
import type { BridgeResolution } from '../../lib/rxrankApi';

interface BridgeBadgeProps {
  bridge: BridgeResolution | null;
}

/** Displays conservative PostgreSQL inventory bridge status cleanly without hiding gaps. */
export function BridgeBadge({ bridge }: BridgeBadgeProps) {
  if (!bridge) {
    return <span className="text-xs font-mono text-mint-300/50">—</span>;
  }

  if (bridge.status === 'direct' || bridge.status === 'bridged') {
    const isDirect = bridge.status === 'direct';
    return (
      <div className="space-y-1">
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-mono bg-emerald-500/15 text-mint-400 border border-emerald-500/30">
          <CheckCircle2 className="w-3 h-3 shrink-0" aria-hidden="true" />
          {isDirect ? 'DIRECT PG' : 'BRIDGED'} · #{bridge.medicine_id}
        </span>
        <div className="text-[11px] text-mint-300/75 leading-tight">
          {bridge.matched_brand_name ?? bridge.matched_generic_name} ({bridge.matched_strength ?? '—'})
        </div>
        <div className="text-[10px] font-mono text-mint-400/80 flex items-center gap-1">
          <Package className="w-3 h-3 shrink-0" aria-hidden="true" />
          {bridge.stocked_dispensaries > 0
            ? `${bridge.total_available_units} units across ${bridge.stocked_dispensaries} disp.`
            : '0 units stocked in dispensaries'}
        </div>
      </div>
    );
  }

  const isMissing = bridge.status === 'unbridged_missing_catalog';
  const Icon = isMissing ? HelpCircle : AlertTriangle;
  const label =
    bridge.status === 'unbridged_strength_or_form_mismatch'
      ? 'UNBRIDGED: DOSE / FORM'
      : isMissing
        ? 'UNBRIDGED: NOT IN PG'
        : 'UNBRIDGED: NO SALT';

  return (
    <div className="space-y-1" title={bridge.reason}>
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-mono bg-warning-text/15 text-warning-text border border-warning-text/30">
        <Icon className="w-3 h-3 shrink-0" aria-hidden="true" />
        {label}
      </span>
      <p className="text-[10px] text-mint-300/60 line-clamp-2 max-w-[220px]">{bridge.reason}</p>
    </div>
  );
}
