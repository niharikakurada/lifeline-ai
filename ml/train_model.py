"""
Train baseline triage + department classifiers from complaint text only.

Usage:
    python -m ml.train_model --csv ml/datasets/training_data.csv --out-dir ml/models
"""
import argparse
import json
import os

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.pipeline import Pipeline


TEXT_COL = "complaint"
TRIAGE_LABEL = "triage_label"
DEPT_LABEL = "department_label"


def _build_pipeline():
    return Pipeline([
        ("tfidf", TfidfVectorizer(
            max_features=5000,
            ngram_range=(1, 2),
            lowercase=True,
        )),
        ("clf", LogisticRegression(max_iter=2000, class_weight="balanced")),
    ])


def _prepare(df):
    for c in [TEXT_COL, TRIAGE_LABEL, DEPT_LABEL]:
        if c not in df.columns:
            raise ValueError(f"Missing required column: {c}")
    df[TEXT_COL] = df[TEXT_COL].fillna("").astype(str)
    df[TRIAGE_LABEL] = df[TRIAGE_LABEL].astype(str)
    df[DEPT_LABEL] = df[DEPT_LABEL].astype(str)
    return df


def _metrics(model, X, y):
    pred = model.predict(X)
    labels = sorted(y.unique())
    cm = confusion_matrix(y, pred, labels=labels).tolist()
    report = classification_report(y, pred, output_dict=True, zero_division=0)
    per_class_recall = {c: report[c]["recall"] for c in labels if c in report}
    return {
        "labels": labels,
        "confusion_matrix": cm,
        "per_class_recall": per_class_recall,
    }


def train(csv_path: str, out_dir: str, random_state: int = 42) -> dict:
    df = _prepare(pd.read_csv(csv_path))
    os.makedirs(out_dir, exist_ok=True)

    X = df[TEXT_COL]

    # ---------------- Triage ----------------
    y_triage = df[TRIAGE_LABEL]
    triage_model = _build_pipeline()
    triage_model.fit(X, y_triage)
    triage_metrics = _metrics(triage_model, X, y_triage)
    joblib.dump(triage_model, os.path.join(out_dir, "triage_model.joblib"))

    # ---------------- Department ----------------
    y_dept = df[DEPT_LABEL]
    dept_model = _build_pipeline()
    dept_model.fit(X, y_dept)
    dept_metrics = _metrics(dept_model, X, y_dept)
    joblib.dump(dept_model, os.path.join(out_dir, "department_model.joblib"))

    metrics = {
        "trained_at": pd.Timestamp.utcnow().isoformat(),
        "n_train": int(len(df)),
        "triage": {
            "labels": triage_metrics["labels"],
            "confusion_matrix": triage_metrics["confusion_matrix"],
            "per_class_recall": triage_metrics["per_class_recall"],
        },
        "department": {
            "labels": dept_metrics["labels"],
            "confusion_matrix": dept_metrics["confusion_matrix"],
            "per_class_recall": dept_metrics["per_class_recall"],
        },
    }
    with open(os.path.join(out_dir, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2, ensure_ascii=False)

    return {
        "triage_labels": triage_metrics["labels"],
        "triage_recall": triage_metrics["per_class_recall"],
        "dept_labels": dept_metrics["labels"],
        "dept_count": int(y_dept.nunique()),
        "n_train": int(len(df)),
    }


def _cli():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    m = train(args.csv, args.out_dir)
    print(json.dumps(m, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    _cli()