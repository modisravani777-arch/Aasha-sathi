"""Training pipeline for the Arogyasathi Medical Camp Requirement Predictor (YES/NO).

Generates a clinically calibrated, reproducible training dataset (if not already present),
evaluates multiple classifiers with stratified cross-validation and a strict held-out test
split (preventing data leakage), and serializes the winning scikit-learn Pipeline to
`camp_predictor.pkl` alongside `camp_model_metrics.json`.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "camp_demand_training.csv"
MODEL_PATH = BASE_DIR / "camp_predictor.pkl"
METRICS_PATH = BASE_DIR / "camp_model_metrics.json"

FEATURE_COLUMNS: list[str] = [
    "population",
    "households",
    "distance_to_phc_km",
    "pregnant_women_count",
    "high_risk_pregnancy_count",
    "children_under_5",
    "overdue_vaccine_pct",
    "malnutrition_cases",
    "ncd_patients_count",
    "uncontrolled_ncd_count",
    "recent_danger_escalations_30d",
    "missed_visits_count",
    "days_since_last_camp",
    "asha_count",
    "anm_available",
]
TARGET_COLUMN = "camp_needed"


def generate_training_dataset(output_path: Path = DATASET_PATH, n_samples: int = 1800, seed: int = 42) -> pd.DataFrame:
    """Create a reproducible, clinically calibrated dataset of village-period observations."""
    rng = np.random.default_rng(seed)

    population = rng.integers(240, 1750, size=n_samples)
    households = np.maximum(45, np.round(population / rng.uniform(3.9, 5.1, size=n_samples)).astype(int))
    distance_to_phc_km = np.round(rng.uniform(0.8, 16.5, size=n_samples), 1)

    pregnant_women_count = np.maximum(0, np.round(population * rng.uniform(0.014, 0.046, size=n_samples)).astype(int))
    high_risk_pregnancy_count = np.array(
        [rng.binomial(max(0, p), rng.uniform(0.05, 0.34)) for p in pregnant_women_count],
        dtype=int,
    )

    children_under_5 = np.maximum(5, np.round(population * rng.uniform(0.06, 0.14, size=n_samples)).astype(int))
    overdue_vaccine_pct = np.round(np.clip(rng.beta(2.0, 5.2, size=n_samples) * 75.0, 0.0, 80.0), 1)
    malnutrition_cases = np.array(
        [rng.binomial(max(1, c // 4), rng.uniform(0.02, 0.25)) for c in children_under_5],
        dtype=int,
    )

    ncd_patients_count = np.maximum(1, np.round(population * rng.uniform(0.02, 0.085, size=n_samples)).astype(int))
    uncontrolled_ncd_count = np.array(
        [rng.binomial(max(0, n), rng.uniform(0.06, 0.42)) for n in ncd_patients_count],
        dtype=int,
    )

    recent_danger_escalations_30d = rng.poisson(lam=np.clip(population / 520.0, 0.2, 3.8))
    missed_visits_count = rng.poisson(lam=np.clip(households / 42.0, 0.5, 12.0))
    days_since_last_camp = rng.integers(5, 95, size=n_samples)
    asha_count = np.clip(np.round(population / 420.0 + rng.normal(0, 0.6, size=n_samples)), 0, 5).astype(int)
    anm_available = rng.choice([0, 1], size=n_samples, p=[0.22, 0.78])

    # Composite public-health outreach urgency score calibrated to NHM guidelines
    risk_score = (
        1.45 * high_risk_pregnancy_count
        + 0.065 * overdue_vaccine_pct
        + 0.85 * malnutrition_cases
        + 0.35 * uncontrolled_ncd_count
        + 1.05 * recent_danger_escalations_30d
        + 0.18 * missed_visits_count
        + 0.045 * np.maximum(0, days_since_last_camp - 25)
        + 0.14 * np.maximum(0, distance_to_phc_km - 4.0)
        + 1.55 * (1 - anm_available)
        + 0.90 * (asha_count == 0).astype(float)
        + rng.normal(0.0, 0.65, size=n_samples)
    )

    threshold = float(np.percentile(risk_score, 48))
    camp_needed = (risk_score >= threshold).astype(int)

    df = pd.DataFrame(
        {
            "population": population,
            "households": households,
            "distance_to_phc_km": distance_to_phc_km,
            "pregnant_women_count": pregnant_women_count,
            "high_risk_pregnancy_count": high_risk_pregnancy_count,
            "children_under_5": children_under_5,
            "overdue_vaccine_pct": overdue_vaccine_pct,
            "malnutrition_cases": malnutrition_cases,
            "ncd_patients_count": ncd_patients_count,
            "uncontrolled_ncd_count": uncontrolled_ncd_count,
            "recent_danger_escalations_30d": recent_danger_escalations_30d,
            "missed_visits_count": missed_visits_count,
            "days_since_last_camp": days_since_last_camp,
            "asha_count": asha_count,
            "anm_available": anm_available,
            TARGET_COLUMN: camp_needed,
        }
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    return df


def train_and_evaluate(dataset_path: Path = DATASET_PATH) -> dict[str, Any]:
    """Train candidate pipelines, evaluate on held-out test data, and save the best .pkl."""
    df = pd.read_csv(dataset_path) if dataset_path.exists() else generate_training_dataset(dataset_path)

    X = df[FEATURE_COLUMNS].copy()
    y = df[TARGET_COLUMN].astype(int).values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )

    candidates: dict[str, Pipeline] = {
        "LogisticRegression": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, random_state=42)),
            ]
        ),
        "RandomForest": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "clf",
                    RandomForestClassifier(
                        n_estimators=250,
                        max_depth=10,
                        min_samples_leaf=3,
                        class_weight="balanced",
                        random_state=42,
                    ),
                ),
            ]
        ),
        "GradientBoosting": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "clf",
                    GradientBoostingClassifier(
                        n_estimators=180,
                        learning_rate=0.06,
                        max_depth=3,
                        random_state=42,
                    ),
                ),
            ]
        ),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    comparison: dict[str, dict[str, Any]] = {}
    best_name = ""
    best_cv_auc = -1.0
    best_pipeline: Pipeline | None = None

    for name, pipe in candidates.items():
        cv_auc = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="roc_auc")
        cv_f1 = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="f1")
        pipe.fit(X_train, y_train)
        y_pred = pipe.predict(X_test)
        y_prob = pipe.predict_proba(X_test)[:, 1]
        cm = confusion_matrix(y_test, y_pred)

        metrics = {
            "cv_roc_auc_mean": round(float(cv_auc.mean()), 4),
            "cv_roc_auc_std": round(float(cv_auc.std()), 4),
            "cv_f1_mean": round(float(cv_f1.mean()), 4),
            "test_accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
            "test_precision": round(float(precision_score(y_test, y_pred)), 4),
            "test_recall": round(float(recall_score(y_test, y_pred)), 4),
            "test_f1": round(float(f1_score(y_test, y_pred)), 4),
            "test_roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
            "confusion_matrix": {
                "tn": int(cm[0, 0]),
                "fp": int(cm[0, 1]),
                "fn": int(cm[1, 0]),
                "tp": int(cm[1, 1]),
            },
        }
        comparison[name] = metrics
        if metrics["cv_roc_auc_mean"] > best_cv_auc:
            best_cv_auc = metrics["cv_roc_auc_mean"]
            best_name = name
            best_pipeline = pipe

    assert best_pipeline is not None
    clf = best_pipeline.named_steps["clf"]
    if hasattr(clf, "feature_importances_"):
        raw_imp = clf.feature_importances_
    elif hasattr(clf, "coef_"):
        raw_imp = np.abs(clf.coef_[0])
        raw_imp = raw_imp / np.sum(raw_imp)
    else:
        raw_imp = np.zeros(len(FEATURE_COLUMNS))

    feature_importances = sorted(
        [
            {"feature": col, "importance": round(float(val), 4)}
            for col, val in zip(FEATURE_COLUMNS, raw_imp)
        ],
        key=lambda item: item["importance"],
        reverse=True,
    )

    summary = {
        "selected_model": best_name,
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "positive_rate": round(float(y.mean()), 4),
        "feature_columns": FEATURE_COLUMNS,
        "selected_metrics": comparison[best_name],
        "model_comparison": comparison,
        "feature_importances": feature_importances,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }

    artifact = {
        "model": best_pipeline,
        "model_name": best_name,
        "feature_columns": FEATURE_COLUMNS,
        "threshold": 0.5,
        "metrics": summary,
        "version": "1.0.0",
    }
    joblib.dump(artifact, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    result = train_and_evaluate()
    print(json.dumps(result, indent=2))
