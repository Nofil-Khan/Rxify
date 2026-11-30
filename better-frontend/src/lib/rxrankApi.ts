/* ─── RxRank V5 Isolated Testing Lab API Client ──────────────────────────── */

const BASE_URL = import.meta.env.VITE_API_URL ?? '';

export type CatalogMode = 'combined' | 'cdci' | 'postgres_rxnorm';
export type CatalogSource = 'cdci' | 'postgres_rxnorm';
export type EvidenceStatus = 'MATCH' | 'CONFLICT' | 'UNKNOWN';
export type BridgeStatus =
  | 'direct'
  | 'bridged'
  | 'unbridged_no_salt'
  | 'unbridged_missing_catalog'
  | 'unbridged_strength_or_form_mismatch'
  | 'not_attempted';

export interface BridgeResolution {
  status: BridgeStatus;
  medicine_id: number | null;
  matched_brand_name: string | null;
  matched_generic_name: string | null;
  matched_strength: string | null;
  matched_form: string | null;
  rxcui: string | null;
  stocked_dispensaries: number;
  total_available_units: number;
  reason: string;
}

export interface RxRankCandidate {
  rank: number;
  source: CatalogSource;
  source_id: string;
  postgres_medicine_id: number | null;
  brand_name: string;
  product_name: string;
  product_key: string;
  generic_name: string;
  strength_mg: string | null;
  strength_display: string | null;
  form: string | null;
  form_display: string | null;
  is_branded: boolean;
  ml_score: number;
  name_similarity: number;
  full_name_similarity: number;
  strength_status: EvidenceStatus;
  form_status: EvidenceStatus;
  is_conflict: boolean;
  bridge: BridgeResolution | null;
}

export interface CurrentMatcherComparison {
  status: string;
  medicine_id?: number | null;
  matched_name?: string | null;
  strength?: string | null;
  form?: string | null;
  confidence?: number;
  method?: string;
  reason?: string;
}

export interface RxRankPredictResponse {
  raw_query: string;
  catalog_mode: CatalogMode;
  search_name: string;
  auto_extracted_name: string;
  observed_strength_mg: string | null;
  observed_form: string | null;
  sources_searched: CatalogSource[];
  total_families_indexed: number;
  total_candidates_retrieved: number;
  compatible_candidates_count: number;
  status_hint: string;
  status_message: string;
  rival_gap: number | null;
  inference_ms: number;
  leading_products: RxRankCandidate[];
  candidates: RxRankCandidate[];
  all_candidates_debug: RxRankCandidate[];
  current_matcher_comparison: CurrentMatcherComparison | null;
}

export interface RxRankPredictRequest {
  raw_query: string;
  catalog_mode: CatalogMode;
  override_name?: string | null;
  top_families: number;
  hide_conflicts: boolean;
  margin_threshold: number;
  limit?: number;
  resolve_bridge: boolean;
  compare_current_matcher: boolean;
}

export interface OcrSampleItem {
  raw_query: string;
  actual?: string;
  source_rx?: string;
  name?: string;
  dosage?: string | null;
  current_match_status?: string | null;
  current_match_name?: string | null;
  current_medicine_id?: number | null;
}

export interface OcrSamplesResponse {
  curated: OcrSampleItem[];
  db_recent: OcrSampleItem[];
}

export interface RxRankScenarioRow {
  scenario: string;
  queries: string;
  queries_with_plausible_candidates: string;
  ml_plausible_hit1: string;
  baseline_plausible_hit1: string;
  ml_plausible_hit3: string;
  ml_exact_source_top1: string;
}

export interface RxRankStatusResponse {
  model_available: boolean;
  cdci_catalog_available: boolean;
  is_loaded: boolean;
  loaded_sources: Record<string, { families: number; entries: number }>;
  metadata: {
    version?: string;
    trained_utc?: string;
    algorithm?: string;
    training_pairs?: number;
    validation_pairs?: number;
    limitations?: string[];
  };
  validation_summary: {
    queries?: number;
    candidate_pairs?: number;
    queries_with_plausible_candidates?: number;
    queries_without_plausible_candidates?: number;
    ml_plausible_hit1?: number;
    baseline_plausible_hit1?: number;
    ml_plausible_hit3?: number;
    ml_exact_source_top1?: number;
  };
  validation_by_scenario: RxRankScenarioRow[];
}

export interface RxRankBatchItemResult {
  input: { raw_query: string; override_name?: string | null; actual?: string | null };
  top1: RxRankCandidate | null;
  search_name: string;
  observed_strength_mg: string | null;
  observed_form: string | null;
  status_hint: string;
  rival_gap: number | null;
  inference_ms: number;
  current_matcher_comparison: CurrentMatcherComparison | null;
}

export interface OcrMedicationPrediction {
  raw_name: string;
  normalised_name: string | null;
  dosage: string | null;
  form: string | null;
  frequency: string | null;
  frequency_raw: string | null;
  duration: string | null;
  instructions: string | null;
  extraction_confidence: string | null;
  composed_query: string;
  search_name: string;
  observed_strength_mg: string | null;
  observed_form: string | null;
  status_hint: string;
  status_message: string;
  rival_gap: number | null;
  inference_ms: number;
  leading_products: RxRankCandidate[];
  top_candidates: RxRankCandidate[];
  current_matcher_comparison: CurrentMatcherComparison | null;
}

export interface OcrPredictResponse {
  filename: string | null;
  ocr_ms: number;
  ranking_total_ms: number;
  doctor_name: string | null;
  clinic_name: string | null;
  diagnosis: string | null;
  issue_date: string | null;
  notes: string | null;
  catalog_mode: CatalogMode;
  medication_count: number;
  medications: OcrMedicationPrediction[];
}

async function parseJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      message = data.detail ?? message;
    } catch {
      // ignore parse fallback
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export async function fetchRxRankStatus(): Promise<RxRankStatusResponse> {
  const res = await fetch(`${BASE_URL}/api/rxrank-v5/status`);
  return parseJson<RxRankStatusResponse>(res);
}

export async function predictRxRank(payload: RxRankPredictRequest): Promise<RxRankPredictResponse> {
  const res = await fetch(`${BASE_URL}/api/rxrank-v5/predict`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return parseJson<RxRankPredictResponse>(res);
}

export async function predictRxRankBatch(payload: {
  queries: { raw_query: string; override_name?: string | null; actual?: string | null }[];
  catalog_mode: CatalogMode;
  top_families: number;
  hide_conflicts: boolean;
  compare_current_matcher: boolean;
}): Promise<{ catalog_mode: CatalogMode; count: number; results: RxRankBatchItemResult[] }> {
  const res = await fetch(`${BASE_URL}/api/rxrank-v5/predict-batch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return parseJson(res);
}

export async function fetchOcrSamples(): Promise<OcrSamplesResponse> {
  const res = await fetch(`${BASE_URL}/api/rxrank-v5/ocr-samples`);
  return parseJson<OcrSamplesResponse>(res);
}

export async function uploadPrescriptionToRxRank(params: {
  file: File;
  catalogMode: CatalogMode;
  topFamilies: number;
  hideConflicts: boolean;
  marginThreshold: number;
  resolveBridge: boolean;
  compareMatcher: boolean;
}): Promise<OcrPredictResponse> {
  const form = new FormData();
  form.append('file', params.file);
  form.append('catalog_mode', params.catalogMode);
  form.append('top_families', String(params.topFamilies));
  form.append('hide_conflicts', String(params.hideConflicts));
  form.append('margin_threshold', String(params.marginThreshold));
  form.append('resolve_bridge', String(params.resolveBridge));
  form.append('compare_current_matcher', String(params.compareMatcher));

  const res = await fetch(`${BASE_URL}/api/rxrank-v5/ocr-predict`, {
    method: 'POST',
    body: form,
  });
  return parseJson<OcrPredictResponse>(res);
}
