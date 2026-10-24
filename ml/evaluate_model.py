"""
Evaluate trained triage + department models against a held-out CSV.

Usage:
    python -m ml.evaluate_model --csv ml/datasets/test_data.csv --models-dir ml/models
"""
import argparse
import json
import os

import joblib
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix

from ml.train_model import TEXT_COL, TRIAGE_LABEL, DEPT_LABEL, _prepare


def _eval_one(model, X, y):
    pred = model.predict(X)
    labels = sorted(y.unique())
    cm = confusion_matrix(y, pred, labels=labels).tolist()
    report = classification_report(y, pred, output_dict=True, zero_division=0)
    return {
        "labels": labels,
        "confusion_matrix": cm,
        "classification_report": report,
    }


def evaluate(csv_path: str, models_dir: str, out_path: str = None) -> dict:
    df = _prepare(pd.read_csv(csv_path))
    X = df[TEXT_COL]

    triage_model = joblib.load(os.path.join(models_dir, "triage_model.joblib"))
    dept_model = joblib.load(os.path.join(models_dir, "department_model.joblib"))

    triage_eval = _eval_one(triage_model, X, df[TRIAGE_LABEL])
    dept_eval = _eval_one(dept_model, X, df[DEPT_LABEL])

    out = {
        "n_test": int(len(df)),
        "triage": triage_eval,
        "department": dept_eval,
    }

    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)
    return out


def _cli():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True, help="Test CSV")
    ap.add_argument("--models-dir", required=True, help="Directory with joblib models")
    ap.add_argument("--out", default=None, help="Optional output JSON")
    args = ap.parse_args()
    r = evaluate(args.csv, args.models_dir, args.out)
    print("Triage per class:")
    for k, v in r["triage"]["classification_report"].items():
        if isinstance(v, dict) and "precision" in v:
            print(f"  {k}: precision={v['precision']:.2f} recall={v['recall']:.2f} f1={v['f1-score']:.2f}")
    print()
    print("Department per class:")
    for k, v in r["department"]["classification_report"].items():
        if isinstance(v, dict) and "precision" in v:
            print(f"  {k}: precision={v['precision']:.2f} recall={v['recall']:.2f} f1={v['f1-score']:.2f}")


if __name__ == "__main__":
    _cli()