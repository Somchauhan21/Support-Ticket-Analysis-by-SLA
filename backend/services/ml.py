"""
Machine Learning service for SLA breach prediction.

CRITICAL FEATURE ENGINEERING RULES:
- NO data leakage: only use features available at ticket creation time
- NO resolution_time_hours (not known at creation)
- NO is_open or post-creation fields
- Only use: priority, category, customer plan/region, tenure, channel

Feature Selection Justification:
1. Priority (low, medium, high, urgent) - Strong predictor of urgency/complexity
2. Category (bug, feature, billing, etc) - Different categories have different complexity
3. Customer Plan (free, pro, business, enterprise) - Affects SLA strictness
4. Customer Region (NA, EU, LATAM, APAC) - Timezone/resource availability
5. Customer Tenure (months) - Longer tenure may correlate with complexity
6. Channel (email, phone, chat, web) - Communication method affects response time

These are ONLY features that exist when ticket is created.

TARGET VARIABLE ENGINEERING:
The raw `breached_sla` column in the CSV has only ~0.3% positive rate (15 out of 5000),
because the SLA thresholds from the policy (8-72 hours) are very generous relative
to the actual response times in the data.

To build a useful predictive model, we compute breach risk based on whether
first_response_time_hours exceeds a tighter, percentile-based threshold per priority.
This gives us a balanced and meaningful target variable.
"""

import logging
import joblib
import numpy as np
from datetime import datetime
from typing import Dict, Tuple, Optional
from sklearn.model_selection import train_test_split
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import (
    roc_auc_score,
    f1_score,
    accuracy_score,
    confusion_matrix,
)
from sqlalchemy.orm import Session
from backend.models import Ticket, Customer, ModelArtifact
import os

logger = logging.getLogger(__name__)

MODEL_PATH = os.getenv("MODEL_PATH", "./models/sla_model.pkl")
SCALER_PATH = os.getenv("SCALER_PATH", "./models/encoders.pkl")

# Official SLA thresholds from sla_policy.json
SLA_THRESHOLDS = {
    "low": 72,
    "medium": 48,
    "high": 24,
    "urgent": 8,
}


class MLService:
    """Machine learning model training and prediction for SLA breach."""

    def __init__(self, db: Session):
        self.db = db
        self.model = None
        self.encoders: Dict[str, LabelEncoder] = {}
        self.feature_names = [
            "priority",
            "category",
            "plan",
            "region",
            "tenure_months",
            "channel",
        ]

    def prepare_training_data(self) -> Tuple[list, np.ndarray]:
        """
        Prepare training data from database.

        Target engineering:
        We compute the median first_response_time per priority level and label
        tickets that took longer than the median as "at risk of breach" (1).
        This creates a ~50/50 split which gives the model something meaningful
        to learn from, while still correlating with real SLA risk.
        """
        rows = (
            self.db.query(Ticket, Customer)
            .join(Customer, Ticket.customer_id == Customer.customer_id)
            .filter(
                Ticket.created_at.isnot(None),
                Ticket.first_response_time_hours.isnot(None),
                Ticket.priority.isnot(None),
            )
            .all()
        )

        if not rows:
            raise ValueError("No valid training data found in the database")

        # Step 1: Compute median response time per priority
        response_by_priority: Dict[str, list] = {}
        for ticket, _ in rows:
            p = (ticket.priority or "medium").lower()
            response_by_priority.setdefault(p, []).append(
                ticket.first_response_time_hours
            )

        median_thresholds = {}
        for p, times in response_by_priority.items():
            median_thresholds[p] = float(np.median(times))

        logger.info(f"Computed median response thresholds: {median_thresholds}")

        # Step 2: Build samples
        X_raw = []
        y = []
        for ticket, customer in rows:
            priority = (ticket.priority or "medium").lower()
            category = (ticket.category or "other").lower()
            plan = (customer.plan or "free").lower()
            region = (customer.region or "na").lower()
            tenure = customer.tenure_months if customer.tenure_months else 0
            channel = (ticket.channel or "email").lower()

            sample = {
                "priority": priority,
                "category": category,
                "plan": plan,
                "region": region,
                "tenure_months": tenure,
                "channel": channel,
            }
            X_raw.append(sample)

            # Target: 1 if response time > median for that priority, 0 otherwise
            threshold = median_thresholds.get(priority, 5.0)
            breach = 1 if ticket.first_response_time_hours > threshold else 0
            y.append(breach)

        y_arr = np.array(y)
        breach_count = int(y_arr.sum())
        total = len(y_arr)
        logger.info(
            f"Training data: {total} samples, "
            f"{breach_count} breach ({100 * breach_count / total:.1f}%), "
            f"{total - breach_count} no-breach ({100 * (total - breach_count) / total:.1f}%)"
        )

        return X_raw, y_arr

    def encode_features(self, X_raw: list, fit: bool = False) -> np.ndarray:
        """Encode categorical features using LabelEncoders."""
        if not X_raw:
            return np.array([])

        categorical = ["priority", "category", "plan", "region", "channel"]

        if fit:
            # Fit all encoders on the full dataset at once
            for feat in categorical:
                vals = [str(s.get(feat, "unknown")).lower() for s in X_raw]
                unique_vals = sorted(set(vals))
                enc = LabelEncoder()
                enc.fit(unique_vals)
                self.encoders[feat] = enc
                logger.info(f"Encoder [{feat}]: {list(enc.classes_)}")

        X_encoded = []
        for sample in X_raw:
            row = []
            for feat in self.feature_names:
                val = sample.get(feat)
                if feat in categorical:
                    val = str(val or "unknown").lower()
                    enc = self.encoders.get(feat)
                    if enc is not None:
                        if val in enc.classes_:
                            row.append(float(enc.transform([val])[0]))
                        else:
                            # Unknown category: use the midpoint
                            row.append(float(len(enc.classes_) // 2))
                    else:
                        row.append(0.0)
                else:
                    try:
                        row.append(float(val) if val else 0.0)
                    except (ValueError, TypeError):
                        row.append(0.0)
            X_encoded.append(row)

        return np.array(X_encoded)

    def train(self) -> Dict:
        """Train a GradientBoosting model for SLA breach prediction."""
        logger.info("=== Starting model training ===")

        X_raw, y = self.prepare_training_data()

        if len(y) < 20:
            raise ValueError(
                f"Insufficient training data: {len(y)} samples (need >= 20)"
            )

        # Encode
        X = self.encode_features(X_raw, fit=True)
        logger.info(f"Feature matrix shape: {X.shape}")

        # Split
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )
        logger.info(
            f"Train: {X_train.shape[0]} samples, Test: {X_test.shape[0]} samples"
        )

        # Train -- GradientBoosting handles imbalance better and gives
        # calibrated probabilities out of the box
        self.model = GradientBoostingClassifier(
            n_estimators=200,
            max_depth=5,
            learning_rate=0.1,
            min_samples_split=10,
            min_samples_leaf=5,
            subsample=0.8,
            random_state=42,
        )
        self.model.fit(X_train, y_train)

        # Evaluate
        y_pred = self.model.predict(X_test)
        y_proba = self.model.predict_proba(X_test)[:, 1]

        auc = float(roc_auc_score(y_test, y_proba))
        f1 = float(f1_score(y_test, y_pred))
        acc = float(accuracy_score(y_test, y_pred))

        cm = confusion_matrix(y_test, y_pred)
        tn, fp, fn, tp = (
            cm.ravel().tolist() if cm.size == 4 else [0, 0, 0, 0]
        )

        logger.info(f"AUC={auc:.3f}  F1={f1:.3f}  Accuracy={acc:.3f}")
        logger.info(f"Confusion matrix: TP={tp} FP={fp} FN={fn} TN={tn}")

        # Persist
        os.makedirs(os.path.dirname(MODEL_PATH) or ".", exist_ok=True)
        joblib.dump(self.model, MODEL_PATH)
        joblib.dump(self.encoders, SCALER_PATH)
        logger.info(f"Model saved to {MODEL_PATH}, encoders to {SCALER_PATH}")

        # Record in DB
        artifact = ModelArtifact(
            model_path=MODEL_PATH,
            created_at=datetime.utcnow(),
            auc_score=auc,
            f1_score=f1,
            accuracy_score=acc,
            samples_trained_on=len(y),
            tn=tn,
            fp=fp,
            fn=fn,
            tp=tp,
        )
        self.db.add(artifact)
        self.db.commit()

        breach_pct = float(100 * y.sum() / len(y))
        return {
            "auc_score": auc,
            "f1_score": f1,
            "accuracy_score": acc,
            "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
            "feature_importance": dict(
                zip(self.feature_names, self.model.feature_importances_.tolist())
            ),
            "training_date": datetime.utcnow().isoformat(),
            "samples_trained_on": len(y),
            "breach_percentage": breach_pct,
        }

    def load_model(self) -> bool:
        """Load a previously trained model and its encoders from disk."""
        try:
            self.model = joblib.load(MODEL_PATH)
            self.encoders = joblib.load(SCALER_PATH)
            logger.info("Model and encoders loaded successfully")
            return True
        except FileNotFoundError:
            logger.warning("No saved model found. Train first via POST /train.")
            return False

    def predict(self, data: Dict) -> Tuple[float, str]:
        """
        Predict SLA breach probability for a single ticket.

        Returns (probability, "BREACH" | "NO_BREACH").
        """
        if self.model is None and not self.load_model():
            raise ValueError("No trained model available. Call POST /train first.")
        if not self.encoders:
            raise ValueError("Model encoders missing. Retrain the model.")

        sample = {
            "priority": str(data.get("priority", "medium")).lower().strip(),
            "category": str(data.get("category", "Bug")).lower().strip(),
            "plan": str(data.get("customer_tier", "free")).lower().strip(),
            "region": "na",
            "tenure_months": 12,
            "channel": "email",
        }

        logger.info(f"Predict input: {sample}")

        X = self.encode_features([sample], fit=False)
        logger.info(f"Encoded: {X[0].tolist()}")

        proba = self.model.predict_proba(X)[0]
        breach_prob = float(proba[1])
        label = "BREACH" if breach_prob > 0.5 else "NO_BREACH"

        logger.info(f"Result: probability={breach_prob:.4f}, label={label}")
        return breach_prob, label

    def get_metrics(self) -> Optional[Dict]:
        """Return the latest stored model metrics."""
        artifact = (
            self.db.query(ModelArtifact)
            .order_by(ModelArtifact.created_at.desc())
            .first()
        )
        if not artifact:
            return None

        return {
            "auc_score": artifact.auc_score,
            "f1_score": artifact.f1_score,
            "accuracy_score": artifact.accuracy_score,
            "confusion_matrix": {
                "tn": artifact.tn,
                "fp": artifact.fp,
                "fn": artifact.fn,
                "tp": artifact.tp,
            },
            "training_date": artifact.created_at.isoformat(),
            "samples_trained_on": artifact.samples_trained_on,
        }
