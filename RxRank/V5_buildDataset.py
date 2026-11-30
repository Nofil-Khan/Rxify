"""RxRank V5 synthetic OCR-like dataset generator.

Run from RxRank project root:
  python rxrank_v5_build_dataset.py

Dependencies: pandas, pyarrow, numpy, rapidfuzz, scikit-learn
"""
from __future__ import annotations

import argparse
import json
import random
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process
from sklearn.model_selection import GroupShuffleSplit


MASS_RE = re.compile(
    r"(?<![\w.])(\d+(?:\.\d+)?)\s*(micrograms?|mcg|µg|μg|mg|g)\b",
    re.I
)

# Quick verification
tests = [
    "Sugistran l2.5 mg oral capsule",
    "Inzu SR l.5 mg prolonged-release oral tablet",
    "Sugistran 12.5 mg oral capsule",
    "Inzu SR 1.5 mg oral tablet",
]

for text in tests:
    match = MASS_RE.search(text)
    print(text, "->", match.group(1) if match else "UNKNOWN")


UNIT_MG = {
    "microgram": Decimal("0.001"), "micrograms": Decimal("0.001"),
    "mcg": Decimal("0.001"), "µg": Decimal("0.001"),
    "μg": Decimal("0.001"), "mg": Decimal("1"), "g": Decimal("1000"),
}
FORM_REGEX = [
    ("powder_for_injection", re.compile(r"\bpowder for (?:solution|suspension) for injection\b|\binj(?:ection)?\s+powder\b", re.I)),
    ("solution_for_injection", re.compile(r"\bsolution for injection\b", re.I)),
    ("eye_drops", re.compile(r"\beye\s+(?:drops?|gtts)\b", re.I)),
    ("tablet", re.compile(r"\b(?:tablets?|tabs?)\b", re.I)),
    ("capsule", re.compile(r"\b(?:capsules?|caps?)\b", re.I)),
    ("suspension", re.compile(r"\b(?:suspensions?|susp)\b", re.I)),
    ("syrup", re.compile(r"\b(?:syrups?|syp)\b", re.I)),
    ("cream", re.compile(r"\bcreams?\b", re.I)),
    ("ointment", re.compile(r"\bointments?\b", re.I)),
]
SCENARIOS = [
    ("complete_clean", 12),
    ("name_typo", 16),
    ("strength_ocr", 10),
    ("form_abbreviation", 6),
    ("missing_strength", 16),
    ("missing_form", 14),
    ("missing_both", 12),
    ("partial_name", 8),
    ("mixed_ocr", 6),
]
WEAK_SCENARIOS = ["raw_unparsed", "raw_name_typo", "missing_both", "partial_name"]


def clean(value):
    if value is None or pd.isna(value):
        return None
    s = str(value).strip()
    return s if s and s.casefold() not in {"none", "null", "nan", "<na>"} else None


def strength_key(value):
    s = clean(value)
    if s is None:
        return None
    try:
        n = Decimal(s)
        return str(n.normalize()) if n.is_finite() else None
    except InvalidOperation:
        return None


def observed_strength(text):
    matches = list(MASS_RE.finditer(text))
    if len(matches) != 1:
        return None
    match = matches[0]
    if re.match(r"\s*/", text[match.end():]):
        return None
    value = Decimal(match.group(1)) * UNIT_MG[match.group(2).casefold()]
    return str(value.normalize())


def observed_form(text):
    for label, pattern in FORM_REGEX:
        if pattern.search(text):
            return label
    return None


def comparison(q_value, cand_value):

    def is_missing(value):
        if value is None or pd.isna(value):
            return True

        if isinstance(value, str):
            return value.strip().casefold() in {
                "", "none", "null", "nan", "<na>"
            }

        return False

    if is_missing(q_value) or is_missing(cand_value):
        return "UNKNOWN"

    return "MATCH" if q_value == cand_value else "CONFLICT"


# Sanity checks
assert comparison(None, "500") == "UNKNOWN"
assert comparison(float("nan"), "500") == "UNKNOWN"
assert comparison("500", "500") == "MATCH"
assert comparison("250", "500") == "CONFLICT"

print("Comparison tests passed.")



def spelling_noise(value, rng):
    if len(value) < 3:
        return value
    letters = list(value)
    operation = rng.choice(["delete", "swap", "replace", "insert", "ocr"])
    i = rng.randrange(len(letters))
    if operation == "delete":
        letters.pop(i)
    elif operation == "swap" and i < len(letters) - 1:
        letters[i], letters[i + 1] = letters[i + 1], letters[i]
    elif operation == "replace":
        letters[i] = rng.choice("abcdefghijklmnopqrstuvwxyz")
    elif operation == "insert":
        letters.insert(i, rng.choice("abcdefghijklmnopqrstuvwxyz"))
    else:
        substitutions = {"l": "I", "i": "l", "o": "0", "O": "0", "s": "5", "a": "o"}
        eligible = [j for j, c in enumerate(letters) if c in substitutions]
        if eligible:
            j = rng.choice(eligible)
            letters[j] = substitutions[letters[j]]
        else:
            letters[i] = rng.choice("abcdefghijklmnopqrstuvwxyz")
    return "".join(letters)


def corrupt_strength(raw, rng):
    m = MASS_RE.search(raw)
    if m is None:
        return raw
    number_start, number_end = m.span(1)
    valid = [(j, c) for j, c in enumerate(raw[number_start:number_end], number_start)
             if c in "0123456789"]
    if not valid:
        return raw
    j, digit = rng.choice(valid)
    replacements = {"0": "O", "1": "l", "2": "Z", "3": "B", "4": "A",
                    "5": "S", "6": "G", "7": "T", "8": "B", "9": "g"}
    return raw[:j] + replacements[digit] + raw[j + 1:]


def abbreviate_form(raw):
    patterns = [
        (r"\btablets?\b", "tab"),
        (r"\bcapsules?\b", "cap"),
        (r"\bsuspensions?\b", "susp"),
        (r"\bsyrups?\b", "syp"),
        (r"\beye drops?\b", "eye gtts"),
    ]
    for pattern, alias in patterns:
        if re.search(pattern, raw, flags=re.I):
            return re.sub(pattern, alias, raw, count=1, flags=re.I)
    return raw


def compact_spaces(text):
    return re.sub(r"\s+", " ", text).strip(" ,;-_")


def generate_query(source, scenario, rng):
    product = source["product_name"]
    brand = source["brand_name"]
    # Brand names generally begin with product_name; never assume this silently.
    if brand.casefold().startswith(product.casefold()):
        suffix = brand[len(product):]
    else:
        suffix = " " + brand  # Preserve raw text, flag unusual records below.

    supported_strength = source["strength_key"] is not None
    supported_form = source["normalized_form"] is not None
    name = product
    text = compact_spaces(name + suffix)

    if scenario in {"name_typo", "raw_name_typo", "mixed_ocr"}:
        name = spelling_noise(name, rng)
        text = compact_spaces(name + suffix)
    elif scenario == "partial_name":
        # Preserve only a fragment of the visible name; never use the full
        # true product string as the retrieval query.
        length = max(2, min(len(name) - 1, rng.randint(2, 5)))
        name = name[:length]
        text = compact_spaces(name + suffix)

    if scenario == "strength_ocr" or scenario == "mixed_ocr":
        text = corrupt_strength(text, rng)
    elif scenario == "form_abbreviation":
        text = abbreviate_form(text)
    elif scenario == "missing_strength":
        # Controlled dropout is available only for a single supported mass.
        text = compact_spaces(MASS_RE.sub("", text, count=1))
    elif scenario == "missing_form":
        # Keep the observed strength, and remove all dosage-form/release
        # qualifiers rather than leaving a misleading 'oral film-coated'.
        match = MASS_RE.search(text)
        strength_surface = match.group(0) if match else ""
        text = compact_spaces(name + " " + strength_surface)
    elif scenario == "missing_both":
        text = name

    return {
        "query_text": text,
        "query_name_text": name,
        "scenario": scenario,
        "observed_strength_mg": observed_strength(text),
        "observed_form": observed_form(text),
        "source_strength_supported": supported_strength,
        "source_form_supported": supported_form,
        "brand_starts_with_product": brand.casefold().startswith(product.casefold()),
    }


def prepare_catalog(frame):
    required = ["brand_id", "brand_name", "product_name", "generic_id",
                "normalized_strength", "normalized_form"]
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise ValueError(f"catalog.parquet is missing required columns: {missing}")

    df = frame[required].copy()
    for col in required:
        df[col] = df[col].map(clean)
    df = df.dropna(subset=["brand_id", "brand_name", "product_name", "generic_id"])
    df = df[df["product_name"].str.len() >= 3].copy()
    duplicates = int(df["brand_id"].duplicated().sum())
    if duplicates:
        print(f"Warning: removing {duplicates} duplicate brand_id rows")
        df = df.drop_duplicates("brand_id")
    df["product_key"] = df["product_name"].str.casefold()
    df["strength_key"] = df["normalized_strength"].map(strength_key)
    df["form_key"] = df["normalized_form"]
    df["fully_supported"] = df["strength_key"].notna() & df["form_key"].notna()
    return df.reset_index(drop=True)


def sample_sources(df, max_sources, rng):
    # Include some unsupported formulations; do not restrict the experiment
    # entirely to the previous clean, easily parsed catalog subset.
    good = df[df["fully_supported"]]
    weak = df[~df["fully_supported"]]
    good_target = min(len(good), round(max_sources * 0.85))
    weak_target = min(len(weak), max_sources - good_target)
    remain = max_sources - good_target - weak_target
    good_target += min(remain, len(good) - good_target)
    remain = max_sources - good_target - weak_target
    weak_target += min(remain, len(weak) - weak_target)
    picks = []
    if good_target:
        picks.append(good.sample(n=good_target, random_state=rng.randrange(2**31)))
    if weak_target:
        picks.append(weak.sample(n=weak_target, random_state=rng.randrange(2**31)))
    if not picks:
        raise ValueError("No usable catalog sources after filtering")
    return pd.concat(picks, ignore_index=True)


def assign_splits(sources, seed):
    groups = sources["product_key"]
    if groups.nunique() < 10:
        raise ValueError("At least 10 distinct product families are needed for the splits")
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=seed)
    train_idx, hold_idx = next(splitter.split(sources, groups=groups))
    hold = sources.iloc[hold_idx]
    splitter2 = GroupShuffleSplit(n_splits=1, test_size=0.50, random_state=seed + 1)
    val_i, test_i = next(splitter2.split(hold, groups=hold["product_key"]))
    split = pd.Series(index=sources.index, dtype="string")
    split.iloc[train_idx] = "train"
    split.iloc[hold_idx[val_i]] = "validation"
    split.iloc[hold_idx[test_i]] = "test"
    sources = sources.copy()
    sources["split"] = split
    assert sources.groupby("product_key")["split"].nunique().max() == 1
    return sources


def choose_scenarios(source, count, rng):
    if source["fully_supported"]:
        names, weights = zip(*SCENARIOS)
        # Sample without replacement when feasible; avoids identical duplicate
        # queries from the same source formulation.
        candidates = list(names)
        candidate_weights = list(weights)
        selected = []
        for _ in range(count):
            if not candidates:
                candidates, candidate_weights = list(names), list(weights)
            index = rng.choices(range(len(candidates)), weights=candidate_weights, k=1)[0]
            selected.append(candidates.pop(index))
            candidate_weights.pop(index)
        return selected
    return [rng.choice(WEAK_SCENARIOS) for _ in range(count)]


def generate_queries(sources, count, ood_fraction, seed):
    rng = random.Random(seed + 17)
    rows = []
    n = 0
    for source in sources.to_dict("records"):
        for scenario in choose_scenarios(source, count, rng):
            q = generate_query(source, scenario, rng)
            q.update({
                "query_id": f"V5Q{n:07d}",
                "split": source["split"],
                "source_brand_id": source["brand_id"],
                "source_product_key": source["product_key"],
                "source_generic_id": source["generic_id"],
                "source_strength_mg": source["strength_key"],
                "source_form": source["form_key"],
                "truth_origin": "catalog_synthetic",
            })
            rows.append(q)
            n += 1
    # A small controlled negative set: fabricated names which cannot have
    # an exact catalog source. These are not representative of real unknown meds.
    n_ood = round(n * ood_fraction)
    for j in range(n_ood):
        split = rng.choices(["train", "validation", "test"], weights=[80, 10, 10])[0]
        token = "".join(rng.choice("qxzwjv") for _ in range(rng.randint(6, 10)))
        name = f"{token}{j}"
        text = rng.choice([name, name + " 500 mg", name + " 250 mg tablet"])
        rows.append({
            "query_id": f"V5Q{n+j:07d}", "query_text": text,
            "query_name_text": name, "scenario": "synthetic_out_of_catalog",
            "observed_strength_mg": observed_strength(text),
            "observed_form": observed_form(text), "split": split,
            "source_brand_id": None, "source_product_key": None,
            "source_generic_id": None, "source_strength_mg": None,
            "source_form": None, "source_strength_supported": False,
            "source_form_supported": False, "brand_starts_with_product": None,
            "truth_origin": "synthetic_out_of_catalog",
        })
    return pd.DataFrame(rows)


def retrieve_pairs(catalog, queries, k):
    # One unique normalized product name -> all catalog formulations.
    # Importantly, candidate retrieval NEVER uses source_brand_id.
    families = {
        key: group.to_dict("records")
        for key, group in catalog.groupby("product_key", sort=False)
    }
    product_choices = list(families)
    rows = []
    coverage = []

    total = len(queries)
    for i, query in enumerate(queries.to_dict("records"), start=1):
        name = query["query_name_text"].casefold()
        scored_families = process.extract(
            name, product_choices, scorer=fuzz.ratio, limit=k
        )
        found_source = False
        for product_key, score, _ in scored_families:
            for cand in families[product_key]:
                exact = (query["source_brand_id"] is not None and
                         cand["brand_id"] == query["source_brand_id"])
                same_product = (query["source_product_key"] is not None and
                                cand["product_key"] == query["source_product_key"])
                same_generic = (query["source_generic_id"] is not None and
                                cand["generic_id"] == query["source_generic_id"])
                strength_status = comparison(
                    query["observed_strength_mg"], cand["strength_key"]
                )
                form_status = comparison(
                    query["observed_form"], cand["form_key"]
                )
                conflict = (strength_status == "CONFLICT" or
                            form_status == "CONFLICT")
                supported = (strength_status == "MATCH" or form_status == "MATCH")
                attribute_evidence = (
                    "CONFLICT" if conflict else
                    "SUPPORTED_FIELDS_MATCH" if supported else
                    "INSUFFICIENT_EVIDENCE"
                )
                rows.append({
                    "query_id": query["query_id"], "split": query["split"],
                    "scenario": query["scenario"],
                    "candidate_brand_id": cand["brand_id"],
                    "candidate_generic_id": cand["generic_id"],
                    "candidate_product_name": cand["product_name"],
                    "candidate_brand_name": cand["brand_name"],
                    "candidate_strength_mg": cand["strength_key"],
                    "candidate_form": cand["form_key"],
                    "name_similarity": score / 100.0,
                    "full_name_similarity": fuzz.ratio(
                        query["query_text"].casefold(),
                        cand["brand_name"].casefold()
                    ) / 100.0,
                    "strength_status": strength_status,
                    "form_status": form_status,
                    "attribute_evidence": attribute_evidence,
                    # These are separate targets, not synonyms.
                    "exact_source_label": int(exact),
                    "same_product_label": int(same_product),
                    "same_generic_label": int(same_generic),
                    "plausible_same_product_label": int(same_product and not conflict),
                })
                found_source = found_source or exact
        coverage.append({
            "query_id": query["query_id"],
            "source_retrieved": found_source if query["source_brand_id"] is not None else None,
        })
        if i % 500 == 0 or i == total:
            print(f"Retrieved candidates for {i:,}/{total:,} queries", flush=True)
    pairs = pd.DataFrame(rows)
    query_coverage = pd.DataFrame(coverage)
    return pairs, query_coverage


def save_outputs(queries, pairs, output, catalog, args):
    output = Path(output)
    data = output / "data"
    reports = output / "reports"
    models = output / "models"
    for folder in [data, reports, models]:
        folder.mkdir(parents=True, exist_ok=True)
    queries.to_parquet(data / "queries.parquet", index=False)
    pairs.to_parquet(data / "candidate_pairs.parquet", index=False)
    for split in ["train", "validation", "test"]:
        queries[queries["split"] == split].to_parquet(
            data / f"{split}_queries.parquet", index=False
        )
        pairs[pairs["split"] == split].to_parquet(
            data / f"{split}_pairs.parquet", index=False
        )
    summary = (
        queries.groupby(["split", "scenario"], dropna=False)
        .agg(queries=("query_id", "size"),
             source_recall=("source_retrieved", "mean"),
             avg_candidate_rows=("candidate_rows", "mean"))
        .reset_index()
    )
    summary.to_csv(reports / "data_quality_summary.csv", index=False)
    metadata = {
        "version": "rxrank_v5_synthetic_dataset_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_catalog": str(args.catalog),
        "catalog_rows": len(catalog),
        "query_rows": len(queries),
        "candidate_pair_rows": len(pairs),
        "configuration": {
            "seed": args.seed,
            "max_sources": args.max_sources,
            "queries_per_source": args.queries_per_source,
            "retrieval_top_product_families": args.retrieval_k,
            "synthetic_ood_fraction": args.ood_fraction,
            "split": "Grouped by normalized product_name BEFORE augmentation (80/10/10 families)",
        },
        "limitations": [
            "Synthetic text corruptions do not reproduce real handwriting or Gemini OCR distributions.",
            "The query_name_text field is generator-provided synthetic segmentation, not a deployed name extractor.",
            "Source brand ID is synthetic provenance, not necessarily identifiable from incomplete queries.",
            "plausible_same_product_label is a heuristic; not a clinical or therapeutic equivalence judgment.",
            "Unsupported dosage/strength representations remain UNKNOWN, not conflicts.",
            "Synthetic out-of-catalog strings are deliberately artificial and not representative of real OOD drug names.",
            "Validation/test are newly split synthetic product families, not an independently collected real-world test set.",
            "Do not expose CDCI derived data publicly without reviewing the upstream license and territorial restrictions.",
        ],
    }
    (output / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print("\nDATASET CREATED:", output.resolve())
    print(f"Catalog: {len(catalog):,} rows")
    print(f"Queries: {len(queries):,} | Candidate pairs: {len(pairs):,}")
    print("\nQueries by split:\n", queries["split"].value_counts().to_string())
    print("\nLabel balance:\n", pairs[["exact_source_label", "plausible_same_product_label"]].sum().to_string())
    print("\nQuality summary:\n", summary.to_string(index=False))


def main():
    parser = argparse.ArgumentParser(description="Build sparse/noisy RxRank V5 training data")
    parser.add_argument("--catalog", default="Artifacts/datasets/catalog.parquet")
    parser.add_argument("--output", default="Artifacts/rxrank_v5")
    parser.add_argument("--max-sources", type=int, default=2500)
    parser.add_argument("--queries-per-source", type=int, default=3)
    parser.add_argument("--retrieval-k", type=int, default=10)
    parser.add_argument("--ood-fraction", type=float, default=0.03)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.max_sources < 20 or args.queries_per_source < 1 or args.retrieval_k < 2:
        parser.error("Use --max-sources >= 20, --queries-per-source >= 1, --retrieval-k >= 2")
    if not 0 <= args.ood_fraction <= 0.25:
        parser.error("--ood-fraction must be within [0, 0.25]")
    catalog_path = Path(args.catalog)
    if not catalog_path.exists():
        raise FileNotFoundError(f"Catalog not found: {catalog_path.resolve()}. Run from the RxRank project root.")
    print("Loading reference catalog...")
    catalog = prepare_catalog(pd.read_parquet(catalog_path))
    rng = random.Random(args.seed)
    sources = sample_sources(catalog, args.max_sources, rng)
    sources = assign_splits(sources, args.seed)
    print(f"Selected {len(sources):,} sources across {sources['product_key'].nunique():,} product families")
    queries = generate_queries(sources, args.queries_per_source, args.ood_fraction, args.seed)
    pairs, coverage = retrieve_pairs(catalog, queries, args.retrieval_k)
    queries = queries.merge(coverage, on="query_id", how="left", validate="one_to_one")
    queries["candidate_rows"] = pairs.groupby("query_id").size().reindex(queries["query_id"]).to_numpy()
    save_outputs(queries, pairs, args.output, catalog, args)


if __name__ == "__main__":
    main()
