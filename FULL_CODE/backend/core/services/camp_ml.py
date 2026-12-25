"""Inference wrapper for the Neon-trained Medical Camp Requirement Predictor (.pkl)."""

from __future__ import annotations

import json
import math
import pickle
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

ML_DIR = Path(__file__).resolve().parents[2] / "ml_models"
MODEL_PATH = ML_DIR / "camp_predictor.pkl"
METRICS_PATH = ML_DIR / "camp_model_metrics.json"


@lru_cache(maxsize=1)
def load_camp_artifact() -> dict[str, Any]:
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Trained camp model not found at {MODEL_PATH}")
    try:
        with MODEL_PATH.open("rb") as fh:
            return pickle.load(fh)
    except Exception:
        return joblib.load(MODEL_PATH)


def clear_model_cache() -> None:
    load_camp_artifact.cache_clear()


def get_model_metadata() -> dict[str, Any]:
    if METRICS_PATH.exists():
        return json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    artifact = load_camp_artifact()
    return artifact.get("metrics", {})


def _derive_engineered_features(raw: dict[str, Any]) -> dict[str, float]:
    """Compute derived public-health ratios so both partial UI inputs and full Neon rows work seamlessly."""
    data: dict[str, float] = {}
    for k, v in raw.items():
        try:
            data[k] = float(v) if v is not None and v != "" else float("nan")
        except (TypeError, ValueError):
            data[k] = float("nan")

    def num(key: str, default: float = 0.0) -> float:
        val = data.get(key)
        return default if val is None or math.isnan(val) else val

    pop = max(1.0, num("population", 800.0))
    preg = num("pregnant_women_count", round(pop * 0.03))
    hrp = num("high_risk_pregnancy_count", 0.0)
    ncd = num("ncd_patients_count", round(pop * 0.04))
    unctrl_ncd = num("uncontrolled_ncd_count", 0.0)
    maln = num("malnutrition_cases", 0.0)
    sam = num("sam_cases", round(maln * 0.3))
    severe_anc = num("severe_anaemia_anc_count", round(hrp * 0.2))
    esc = num("recent_danger_escalations_30d", 0.0)
    asha = num("asha_count", 1.0)

    if math.isnan(data.get("hrp_rate_pct", float("nan"))):
        data["hrp_rate_pct"] = round((hrp / max(1.0, preg)) * 100.0, 1) if preg > 0 else 0.0
    if math.isnan(data.get("severe_anaemia_anc_count", float("nan"))):
        data["severe_anaemia_anc_count"] = severe_anc
    if math.isnan(data.get("sam_cases", float("nan"))):
        data["sam_cases"] = sam
    if math.isnan(data.get("uncontrolled_ncd_rate_pct", float("nan"))):
        data["uncontrolled_ncd_rate_pct"] = round((unctrl_ncd / max(1.0, ncd)) * 100.0, 1) if ncd > 0 else 0.0
    if math.isnan(data.get("population_per_asha", float("nan"))):
        data["population_per_asha"] = round(pop / max(1.0, asha), 1)
    if math.isnan(data.get("clinical_burden_index", float("nan"))):
        data["clinical_burden_index"] = round(
            (3.0 * hrp + 4.0 * sam + 2.0 * maln + 1.5 * unctrl_ncd + 2.5 * esc)
            / max(0.25, pop / 1000.0),
            2,
        )
    if math.isnan(data.get("missed_visits_count", float("nan"))):
        data["missed_visits_count"] = round(hrp * 1.2 + maln * 1.0 + unctrl_ncd * 0.3 + esc * 0.8)
    return data


def _recommend_camp_type(features: dict[str, float]) -> str:
    scores = {
        "ANC_PMSMA": features.get("high_risk_pregnancy_count", 0) * 3.0
        + features.get("severe_anaemia_anc_count", 0) * 4.0
        + features.get("pregnant_women_count", 0) * 0.2,
        "IMMUNIZATION_VHSND": features.get("overdue_vaccine_pct", 0) * 0.3 + features.get("children_under_5", 0) * 0.08,
        "NUTRITION_SAM": features.get("malnutrition_cases", 0) * 3.0 + features.get("sam_cases", 0) * 4.0,
        "NCD_SCREENING": features.get("uncontrolled_ncd_count", 0) * 1.6 + features.get("ncd_patients_count", 0) * 0.12,
    }
    top = max(scores, key=lambda k: scores[k])
    return top if scores[top] > 2.5 else "GENERAL_MULTI"


def _simple_camp_label(camp_type: str) -> str:
    return {
        "ANC_PMSMA": "Mothers Checkup Camp",
        "IMMUNIZATION_VHSND": "Child Vaccine Camp",
        "NUTRITION_SAM": "Child Nutrition Camp",
        "NCD_SCREENING": "BP & Sugar Checkup Camp",
        "GENERAL_MULTI": "General Health Camp",
    }.get(camp_type, "General Health Camp")


def _top_reasons(features: dict[str, float]) -> list[str]:
    """Plain-language reasons easy for village workers to understand."""
    reasons: list[str] = []
    hrp = features.get("high_risk_pregnancy_count", 0)
    sev_anc = features.get("severe_anaemia_anc_count", 0)
    ov = features.get("overdue_vaccine_pct", 0)
    maln = features.get("malnutrition_cases", 0)
    ncd = features.get("uncontrolled_ncd_count", 0)
    esc = features.get("recent_danger_escalations_30d", 0)
    days = features.get("days_since_last_camp", 0)
    anm_ok = features.get("anm_available", 1)
    asha = features.get("asha_count", 1)
    dist = features.get("distance_to_phc_km", 0)

    if hrp >= 2:
        reasons.append(f"{int(hrp)} pregnant mothers need doctor checkup")
    if sev_anc >= 1:
        reasons.append(f"{int(sev_anc)} mother(s) have very low blood (Hb < 7)")
    if maln >= 1:
        reasons.append(f"{int(maln)} young children are underweight / weak")
    if ov >= 20:
        reasons.append(f"Many children ({ov:.0f}%) missed vaccines")
    if ncd >= 4:
        reasons.append(f"{int(ncd)} adults have high BP or sugar")
    if esc >= 2:
        reasons.append(f"{int(esc)} emergency health alerts recently")
    if days >= 40:
        reasons.append(f"No camp for {int(days)} days")
    if anm_ok == 0:
        reasons.append("No nurse (ANM) available right now")
    if asha == 0:
        reasons.append("No ASHA worker assigned here")
    if dist >= 7:
        reasons.append(f"Far from hospital ({dist:.1f} km away)")
    if not reasons:
        reasons.append("Health numbers look safe right now")
    return reasons[:4]


def predict_camp_needed(features: dict[str, Any]) -> dict[str, Any]:
    artifact = load_camp_artifact()
    model = artifact["model"]
    feature_cols: list[str] = artifact["feature_columns"]
    threshold: float = float(artifact.get("threshold", 0.5))

    derived = _derive_engineered_features(features)
    clean: dict[str, float] = {col: derived.get(col, float("nan")) for col in feature_cols}

    frame = pd.DataFrame([clean], columns=feature_cols)
    prob = float(model.predict_proba(frame)[0][1])
    needed = prob >= threshold
    rec_type = _recommend_camp_type(derived)

    return {
        "camp_needed": "YES" if needed else "NO",
        "prediction": bool(needed),
        "probability": round(prob, 4),
        "confidence_pct": round((prob if needed else 1.0 - prob) * 100.0, 1),
        "risk_score_pct": round(prob * 100.0, 1),
        "recommended_camp_type": rec_type,
        "recommended_camp_label": _simple_camp_label(rec_type),
        "priority": "HIGH" if prob >= 0.78 else ("MEDIUM" if prob >= 0.50 else "LOW"),
        "status_label": "Need Camp Urgently" if prob >= 0.78 else ("Plan Camp Soon" if prob >= 0.50 else "All Good / Safe"),
        "reasons": _top_reasons(derived),
        "model_name": artifact.get("model_name", "Unknown"),
        "model_version": artifact.get("version", "2.0.0-neon"),
        "features_used": {k: (None if math.isnan(v) else round(v, 2)) for k, v in clean.items()},
    }
