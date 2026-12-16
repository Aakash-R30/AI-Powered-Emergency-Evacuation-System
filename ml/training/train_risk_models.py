"""
ML Risk Prediction & Crowd Congestion Pipeline.

Trains and compares Random Forest and Gradient Boosting classifiers on a
synthetic emergency hazard dataset. Clearly marks outputs as experimental
synthetic-trained models rather than validated physical disaster models.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

HAZARD_TYPES = ["fire", "flood", "earthquake", "gas_leakage", "blackout", "chemical_spill"]
HAZARD_WEIGHTS = {
    "fire": 5.0,
    "flood": 4.0,
    "earthquake": 3.0,
    "gas_leakage": 6.0,
    "blackout": 2.0,
    "chemical_spill": 5.0,
}
RISK_LABELS = ["low", "medium", "high", "critical"]


def generate_synthetic_dataset(n_samples: int = 3600, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    hazard_type = rng.choice(HAZARD_TYPES, size=n_samples)
    intensity = rng.uniform(0.1, 1.0, size=n_samples)
    distance = rng.uniform(0.0, 25.0, size=n_samples)
    time_since = rng.uniform(0.0, 45.0, size=n_samples)
    ventilation = rng.uniform(0.1, 1.0, size=n_samples)  # 1.0 = well ventilated
    temperature_delta = rng.uniform(0.0, 75.0, size=n_samples)
    crowd_density = rng.integers(0, 12, size=n_samples)

    weights = np.array([HAZARD_WEIGHTS[h] for h in hazard_type])
    # Synthetic physical-inspired risk score (0..100) + controlled noise
    decay = np.exp(-distance / (4.5 + intensity * 6.0))
    growth = np.minimum(1.6, 1.0 + (time_since / 40.0) * 0.6)
    vent_mitigation = np.where(
        np.isin(hazard_type, ["gas_leakage", "fire", "chemical_spill"]),
        1.0 - 0.28 * ventilation,
        1.0,
    )
    raw_score = (
        weights * 11.5 * intensity * decay * growth * vent_mitigation
        + (temperature_delta * 0.22)
        + (crowd_density * 1.1)
        + rng.normal(0.0, 4.5, size=n_samples)
    )
    risk_score = np.clip(raw_score, 0.0, 100.0)

    # Risk classes: 0=low (<25), 1=medium (25..50), 2=high (50..75), 3=critical (>=75)
    risk_class = np.digitize(risk_score, bins=[25.0, 50.0, 75.0])

    return pd.DataFrame(
        {
            "hazard_type": hazard_type,
            "intensity": np.round(intensity, 4),
            "distance_from_source": np.round(distance, 3),
            "time_since_detection_min": np.round(time_since, 2),
            "ventilation_index": np.round(ventilation, 3),
            "temperature_delta_c": np.round(temperature_delta, 2),
            "local_crowd_density": crowd_density,
            "hazard_weight": weights,
            "risk_score_target": np.round(risk_score, 2),
            "risk_class": risk_class,
        }
    )


def train_and_evaluate(models_dir: Path, datasets_dir: Path, eval_dir: Path) -> Dict[str, Any]:
    models_dir.mkdir(parents=True, exist_ok=True)
    datasets_dir.mkdir(parents=True, exist_ok=True)
    eval_dir.mkdir(parents=True, exist_ok=True)

    df = generate_synthetic_dataset(n_samples=3600, seed=42)
    dataset_path = datasets_dir / "synthetic_hazard_risk_dataset.csv"
    df.to_csv(dataset_path, index=False)

    feature_cols = [
        "hazard_type",
        "intensity",
        "distance_from_source",
        "time_since_detection_min",
        "ventilation_index",
        "temperature_delta_c",
        "local_crowd_density",
        "hazard_weight",
    ]
    X = df[feature_cols]
    y = df["risk_class"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.22, random_state=42, stratify=y
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["hazard_type"]),
            (
                "num",
                "passthrough",
                [
                    "intensity",
                    "distance_from_source",
                    "time_since_detection_min",
                    "ventilation_index",
                    "temperature_delta_c",
                    "local_crowd_density",
                    "hazard_weight",
                ],
            ),
        ]
    )

    models = {
        "random_forest": RandomForestClassifier(
            n_estimators=140, max_depth=12, random_state=42, n_jobs=-1
        ),
        "gradient_boosting": GradientBoostingClassifier(
            n_estimators=120, learning_rate=0.08, max_depth=4, random_state=42
        ),
    }

    metrics_summary: Dict[str, Any] = {
        "experimental_notice": (
            "Models are trained on synthetic simulation data for experimental hazard risk estimation. "
            "Predictions must not be treated as validated physical disaster forecasts."
        ),
        "dataset_samples": len(df),
        "train_samples": len(X_train),
        "test_samples": len(X_test),
        "labels": RISK_LABELS,
        "models": {},
    }

    best_name = ""
    best_f1 = -1.0
    best_pipeline = None

    for name, clf in models.items():
        pipe = Pipeline(steps=[("prep", preprocessor), ("clf", clf)])
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)

        acc = float(accuracy_score(y_test, preds))
        prec = float(precision_score(y_test, preds, average="weighted", zero_division=0))
        rec = float(recall_score(y_test, preds, average="weighted", zero_division=0))
        f1 = float(f1_score(y_test, preds, average="weighted", zero_division=0))
        cm = confusion_matrix(y_test, preds, labels=[0, 1, 2, 3]).tolist()

        model_path = models_dir / f"{name}_risk_model.joblib"
        joblib.dump(pipe, model_path)

        metrics_summary["models"][name] = {
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1_score": round(f1, 4),
            "confusion_matrix": cm,
            "artifact": str(model_path.name),
        }

        if f1 > best_f1:
            best_f1 = f1
            best_name = name
            best_pipeline = pipe

    metrics_summary["best_model"] = best_name
    if best_pipeline is not None:
        joblib.dump(best_pipeline, models_dir / "best_risk_model.joblib")

    metrics_path = eval_dir / "risk_model_metrics.json"
    metrics_path.write_text(json.dumps(metrics_summary, indent=2), encoding="utf-8")
    return metrics_summary


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    summary = train_and_evaluate(
        models_dir=root / "models",
        datasets_dir=root / "datasets",
        eval_dir=root / "evaluation",
    )
    print(json.dumps(summary, indent=2))
