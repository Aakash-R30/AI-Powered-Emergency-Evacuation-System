import json
from pathlib import Path
from typing import Any, Dict, Optional

import joblib
import pandas as pd

from app.core.config import settings

RISK_LABELS = ["low", "medium", "high", "critical"]
DEFAULT_HAZARD_WEIGHTS = {
    "fire": 5.0,
    "flood": 4.0,
    "earthquake": 3.0,
    "gas_leakage": 6.0,
    "blackout": 2.0,
    "chemical_spill": 5.0,
}


class RiskPredictorService:
    """Loads trained scikit-learn risk classification models and evaluates hazard risk."""

    def __init__(self):
        self.models_dir = Path(settings.ML_MODELS_DIR)
        self.eval_dir = self.models_dir.parent / "evaluation"
        self._best_model = None
        self._rf_model = None
        self._gb_model = None
        self._metrics: Optional[Dict[str, Any]] = None

    def ensure_models_ready(self) -> None:
        best_path = self.models_dir / "best_risk_model.joblib"
        if not best_path.exists():
            # Train on demand if artifacts are not yet generated
            import sys
            ml_training_dir = str(self.models_dir.parent / "training")
            if ml_training_dir not in sys.path:
                sys.path.insert(0, ml_training_dir)
            from train_risk_models import train_and_evaluate

            train_and_evaluate(
                models_dir=self.models_dir,
                datasets_dir=self.models_dir.parent / "datasets",
                eval_dir=self.eval_dir,
            )

        if self._best_model is None and best_path.exists():
            self._best_model = joblib.load(best_path)
        rf_path = self.models_dir / "random_forest_risk_model.joblib"
        gb_path = self.models_dir / "gradient_boosting_risk_model.joblib"
        if self._rf_model is None and rf_path.exists():
            self._rf_model = joblib.load(rf_path)
        if self._gb_model is None and gb_path.exists():
            self._gb_model = joblib.load(gb_path)

    def get_evaluation_metrics(self) -> Dict[str, Any]:
        self.ensure_models_ready()
        metrics_file = self.eval_dir / "risk_model_metrics.json"
        if metrics_file.exists():
            return json.loads(metrics_file.read_text(encoding="utf-8"))
        return {"experimental_notice": "No evaluation metrics found."}

    def predict(
        self,
        hazard_type: str,
        intensity: float,
        distance_from_source: float,
        time_since_detection_min: float = 2.0,
        ventilation_index: float = 0.5,
        temperature_delta_c: float = 12.0,
        local_crowd_density: int = 2,
        hazard_weight: Optional[float] = None,
        model_choice: str = "best",
    ) -> Dict[str, Any]:
        self.ensure_models_ready()
        weight = hazard_weight if hazard_weight is not None else DEFAULT_HAZARD_WEIGHTS.get(hazard_type, 4.0)

        row = pd.DataFrame(
            [
                {
                    "hazard_type": hazard_type,
                    "intensity": float(intensity),
                    "distance_from_source": float(distance_from_source),
                    "time_since_detection_min": float(time_since_detection_min),
                    "ventilation_index": float(ventilation_index),
                    "temperature_delta_c": float(temperature_delta_c),
                    "local_crowd_density": int(local_crowd_density),
                    "hazard_weight": float(weight),
                }
            ]
        )

        model = self._best_model
        used_model = "best_model"
        if model_choice == "random_forest" and self._rf_model is not None:
            model = self._rf_model
            used_model = "random_forest"
        elif model_choice == "gradient_boosting" and self._gb_model is not None:
            model = self._gb_model
            used_model = "gradient_boosting"

        pred_class = int(model.predict(row)[0])
        proba = model.predict_proba(row)[0].tolist()
        # Expected score weighted across class centers [12.5, 37.5, 62.5, 87.5]
        centers = [12.5, 37.5, 62.5, 87.5]
        estimated_score = round(sum(p * c for p, c in zip(proba, centers)), 2)

        return {
            "predicted_level": RISK_LABELS[pred_class],
            "predicted_class_index": pred_class,
            "estimated_risk_score": estimated_score,
            "class_probabilities": {lbl: round(float(p), 4) for lbl, p in zip(RISK_LABELS, proba)},
            "model_used": used_model,
            "is_experimental_synthetic": True,
            "disclaimer": (
                "Experimental prediction from a model trained on synthetic simulation data; "
                "not a validated physical disaster model."
            ),
        }


risk_predictor = RiskPredictorService()
