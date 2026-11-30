import { Sparkles } from 'lucide-react';
import type { OcrSampleItem } from '../../lib/rxrankApi';

interface SampleChipsBarProps {
  samples: OcrSampleItem[];
  onSelect: (item: OcrSampleItem) => void;
}

/** Quick-fill pills populated from real stored Gemini OCR medication cases. */
export function SampleChipsBar({ samples, onSelect }: SampleChipsBarProps) {
  if (samples.length === 0) return null;

  return (
    <div className="space-y-1.5 pt-1 border-t border-mint-400/10">
      <span className="text-[11px] font-mono text-mint-300/70 flex items-center gap-1.5">
        <Sparkles className="w-3.5 h-3.5 text-mint-400" aria-hidden="true" />
        Quick-Load Real Gemini OCR Cases (click to score):
      </span>
      <div className="flex flex-wrap gap-1.5">
        {samples.slice(0, 12).map((s) => (
          <button
            key={s.raw_query}
            type="button"
            onClick={() => onSelect(s)}
            title={s.actual ? `Actual: ${s.actual}` : undefined}
            className="px-2.5 py-1 rounded-lg bg-bg-2/60 border border-mint-400/15 text-xs text-mint-300/90 hover:border-mint-400/45 hover:bg-bg-2 transition-colors focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
          >
            {s.raw_query}
          </button>
        ))}
      </div>
    </div>
  );
}
