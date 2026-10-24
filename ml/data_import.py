"""
Import the organizer-provided dataset with configurable column mapping.

Usage:
    python -m ml.data_import --csv ml/datasets/opd.csv --out ml/datasets/clean.csv
"""
import argparse
import json
import os
from typing import Dict

import pandas as pd


REQUIRED_CANONICAL_COLUMNS = [
    "complaint", "age", "sex",
    "systolic_bp", "diastolic_bp", "pulse",
    "temperature_c", "respiratory_rate", "spo2",
    "triage_label",
]

DEFAULT_MAPPING = {
    "complaint": "complaint",
    "age": "age",
    "sex": "sex",
    "systolic_bp": "systolic_bp",
    "diastolic_bp": "diastolic_bp",
    "pulse": "pulse",
    "temperature_c": "temperature_c",
    "respiratory_rate": "respiratory_rate",
    "spo2": "spo2",
    "triage_label": "triage_label",
    "department_label": "department_label",
    "emergency_flag": "emergency_flag",
}


def load_mapping(path: str) -> Dict[str, str]:
    if not path or not os.path.exists(path):
        return DEFAULT_MAPPING
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def import_dataset(csv_path: str, out_path: str, mapping_path: str = None) -> Dict:
    mapping = load_mapping(mapping_path)
    df = pd.read_csv(csv_path)

    missing_sources = [src for src in mapping.values() if src not in df.columns and src]
    if missing_sources:
        raise ValueError(f"Source CSV is missing mapped columns: {missing_sources}")

    out = pd.DataFrame()
    for canonical, src in mapping.items():
        if src and src in df.columns:
            out[canonical] = df[src]

    missing_required = [c for c in REQUIRED_CANONICAL_COLUMNS if c not in out.columns]
    if missing_required:
        raise ValueError(f"After mapping, missing required columns: {missing_required}")

    report = {
        "rows_in": int(len(df)),
        "rows_out": int(len(out)),
        "missing_values_per_column": {c: int(out[c].isna().sum()) for c in out.columns},
        "duplicates_removed": int(out.duplicated().sum()),
    }
    out = out.drop_duplicates().reset_index(drop=True)

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    out.to_csv(out_path, index=False)
    return report


def _cli():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True, help="Path to organizer CSV")
    ap.add_argument("--out", required=True, help="Path to cleaned CSV")
    ap.add_argument("--mapping", default=None, help="Optional JSON column mapping")
    args = ap.parse_args()
    report = import_dataset(args.csv, args.out, args.mapping)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    _cli()