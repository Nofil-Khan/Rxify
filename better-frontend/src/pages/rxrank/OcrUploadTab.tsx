import { useState, type ChangeEvent } from 'react';
import { Upload, Sparkles } from 'lucide-react';
import {
  uploadPrescriptionToRxRank,
  type CatalogMode,
  type OcrPredictResponse,
} from '../../lib/rxrankApi';
import { OcrMedicationCard } from './OcrMedicationCard';

interface OcrUploadTabProps {
  catalogMode: CatalogMode;
  topFamilies: number;
  marginThreshold: number;
  hideConflicts: boolean;
  resolveBridge: boolean;
  compareMatcher: boolean;
  onInspectInLiveLab: (composedQuery: string, searchName: string) => void;
}

/** Stateless prescription uploader: Gemini Vision OCR -> RxRank V5 -> Conservative PG Bridge. */
export function OcrUploadTab({
  catalogMode,
  topFamilies,
  marginThreshold,
  hideConflicts,
  resolveBridge,
  compareMatcher,
  onInspectInLiveLab,
}: OcrUploadTabProps) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<OcrPredictResponse | null>(null);

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(file ? URL.createObjectURL(file) : null);
    setError(null);
  };

  const handleRunOcrAndRank = async () => {
    if (!selectedFile) return;
    setRunning(true);
    setError(null);
    try {
      const res = await uploadPrescriptionToRxRank({
        file: selectedFile,
        catalogMode,
        topFamilies,
        hideConflicts,
        marginThreshold,
        resolveBridge,
        compareMatcher,
      });
      setResponse(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'OCR + RxRank extraction failed');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-5">
      <section className="glass-panel p-5 grid grid-cols-1 lg:grid-cols-12 gap-5 items-center" aria-label="Upload prescription image for Gemini OCR and RxRank V5">
        <div className="lg:col-span-7 space-y-3">
          <h2 className="text-base font-serif font-semibold text-mint-300 flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-mint-400" aria-hidden="true" />
            Upload Prescription Image (Gemini Vision OCR + RxRank V5)
          </h2>
          <p className="text-xs text-mint-300/75">
            Runs stateless Gemini OCR on your uploaded photo and immediately ranks every extracted medication with V5 ({catalogMode}) — nothing is saved to prescriptions or patient history.
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <input
              id="rxrank-ocr-file"
              type="file"
              accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
              onChange={handleFileChange}
              aria-label="Choose prescription image file"
              className="block text-xs text-mint-300 file:mr-3 file:py-2 file:px-3.5 file:rounded-xl file:border file:border-mint-400/25 file:bg-bg-2 file:text-xs file:font-mono file:text-mint-300 hover:file:bg-bg-2/80 focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
            />
            <button
              type="button"
              onClick={handleRunOcrAndRank}
              disabled={!selectedFile || running}
              className="px-4 py-2 rounded-xl bg-emerald-500 text-bg-0 text-xs font-semibold hover:bg-mint-400 disabled:opacity-50 flex items-center gap-1.5 focus-visible:ring-2 focus-visible:ring-mint-400 focus-visible:outline-none"
            >
              <Upload className="w-3.5 h-3.5" aria-hidden="true" />
              {running ? 'Running Gemini OCR + V5...' : 'Extract & Rank Medicines'}
            </button>
          </div>
          {error && <p className="text-xs text-danger-text" role="alert">{error}</p>}
        </div>

        <div className="lg:col-span-5 flex justify-center">
          {previewUrl ? (
            <img src={previewUrl} alt="Uploaded prescription preview" width={360} height={240} loading="lazy" className="max-h-56 w-auto rounded-2xl border border-mint-400/25 object-contain bg-bg-0/60" />
          ) : (
            <div className="w-full h-40 rounded-2xl border border-dashed border-mint-400/25 flex items-center justify-center text-xs font-mono text-mint-300/45">
              Prescription preview appears here
            </div>
          )}
        </div>
      </section>

      {response && (
        <div className="space-y-4">
          <div className="glass-panel p-4 grid grid-cols-2 lg:grid-cols-5 gap-3 text-xs font-mono">
            <div><span className="text-mint-300/60 block">Doctor</span>{response.doctor_name ?? '—'}</div>
            <div><span className="text-mint-300/60 block">Clinic</span>{response.clinic_name ?? '—'}</div>
            <div><span className="text-mint-300/60 block">Diagnosis</span>{response.diagnosis ?? '—'}</div>
            <div><span className="text-mint-300/60 block">Medicines Found</span><span className="text-mint-400 font-bold">{response.medication_count}</span></div>
            <div><span className="text-mint-300/60 block">Timings</span>OCR {response.ocr_ms} ms · V5 {response.ranking_total_ms} ms</div>
          </div>

          {response.medications.map((med, idx) => (
            <OcrMedicationCard key={`${med.raw_name}-${idx}`} index={idx} item={med} onInspectInLiveLab={onInspectInLiveLab} />
          ))}
        </div>
      )}
    </div>
  );
}
