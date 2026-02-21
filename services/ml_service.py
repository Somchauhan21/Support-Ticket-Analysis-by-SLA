"""
Machine Learning service for SLA breach prediction
Strict data leakage prevention - only uses creation-time features
"""

import logging
import pickle
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    auc, confusion_matrix, f1_score, precision_score, 
    recall_score, accuracy_score, roc_curve, roc_auc_score
)
from sklearn.preprocessing import LabelEncoder
from sqlalchemy.orm import Session

from config import settings
from models import Ticket, Customer, TrainingMetrics

logger = logging.getLogger(__name__)


class MLModel:
    """
    SLA Breach Prediction Model
    
    CRITICAL: Data Leakage Prevention
    - Only features available at ticket CREATION time are used
    - NO post-resolution fields (resolved_at, resolution_time_hours)
    - Features: priority, category, customer tier, creation hour/day/week, customer tenure
    """
    
    def __init__(self):
        self.model: Optional[RandomForestClassifier] = None
        self.feature_names: List[str] = []
        self.encoders: Dict[str, LabelEncoder] = {}
        self.is_trained = False
        self.model_path = Path(settings.model_dir) / f"{settings.model_name}.pkl"
    
    def get_feature_names(self) -> List[str]:
        """Return list of features used by model"""
        return [
            "priority_encoded",
            "category_encoded",
            "customer_tier_encoded",
            "customer_region_encoded",
            "hour_of_day",
            "day_of_week",
            "is_weekend",
            "customer_tenure_days"
        ]
    
    def prepare_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Engineer features from creation-time data only
        NO LEAKAGE: All features are available at ticket creation
        
        Args:
            df: DataFrame with columns: priority, category, customer_tier, customer_region, created_at, customer_created_at
        """
        features = pd.DataFrame()
        
        # 1. Encode categorical features
        for col in ['priority', 'category', 'customer_tier', 'customer_region']:
            if col not in self.encoders:
                self.encoders[col] = LabelEncoder()
                features[f'{col}_encoded'] = self.encoders[col].fit_transform(df[col])
            else:
                features[f'{col}_encoded'] = self.encoders[col].transform(df[col])
        
        # 2. Temporal features from creation time
        created_at = pd.to_datetime(df['created_at'])
        features['hour_of_day'] = created_at.dt.hour
        features['day_of_week'] = created_at.dt.dayofweek
        features['is_weekend'] = (created_at.dt.dayofweek >= 5).astype(int)
        
        # 3. Customer tenure (customer age at ticket creation)
        customer_created = pd.to_datetime(df['customer_created_at'])
        features['customer_tenure_days'] = (created_at - customer_created).dt.total_seconds() / (24 * 3600)
        
        # Fill any NaN values
        features = features.fillna(features.mean(numeric_only=True))
        
        return features[self.get_feature_names()]
    
    def train(self, db: Session, test_size: float = 0.2, random_state: int = 42) -> Dict[str, Any]:
        """
        Train the model on historical data
        
        Args:
            db: Database session
            test_size: Fraction of data to use for testing
            random_state: Seed for reproducibility
            
        Returns:
            Dictionary with training metrics
        """
        logger.info("Starting model training...")
        
        # Fetch training data: tickets with resolved_at (they have outcome)
        tickets = db.query(Ticket).filter(
            Ticket.resolved_at.isnot(None),
            Ticket.created_timestamp_valid == True
        ).all()
        
        if len(tickets) == 0:
            logger.error("No training data available (no resolved tickets)")
            return {"error": "No training data available"}
        
        logger.info(f"Training on {len(tickets)} resolved tickets")
        
        # Build feature dataframe with NO LEAKAGE
        records = []
        for ticket in tickets:
            customer = ticket.customer
            records.append({
                'priority': ticket.priority,
                'category': ticket.category,
                'customer_tier': customer.tier,
                'customer_region': customer.region,
                'created_at': ticket.created_at,
                'customer_created_at': customer.created_at,
                'is_sla_breach': ticket.is_sla_breach
            })
        
        df = pd.DataFrame(records)
        X = self.prepare_features(df)
        y = df['is_sla_breach'].astype(int)
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, 
            test_size=test_size,
            random_state=random_state,
            stratify=y,
            shuffle=True
        )
        
        logger.info(f"Train set: {len(X_train)} samples ({y_train.sum()} breaches)")
        logger.info(f"Test set: {len(X_test)} samples ({y_test.sum()} breaches)")
        
        # Train model
        self.model = RandomForestClassifier(
            n_estimators=settings.n_estimators,
            max_depth=settings.max_depth,
            min_samples_split=settings.min_samples_split,
            class_weight='balanced',  # Handle class imbalance
            random_state=random_state,
            n_jobs=-1
        )
        
        self.model.fit(X_train, y_train)
        self.feature_names = self.get_feature_names()
        
        # Evaluate
        y_pred = self.model.predict(X_test)
        y_pred_proba = self.model.predict_proba(X_test)[:, 1]
        
        # Calculate metrics
        tn, fp, fn, tp = confusion_matrix(y_test, y_pred).ravel()
        
        metrics = {
            "auc_score": float(roc_auc_score(y_test, y_pred_proba)),
            "f1_score": float(f1_score(y_test, y_pred)),
            "precision": float(precision_score(y_test, y_pred, zero_division=0)),
            "recall": float(recall_score(y_test, y_pred, zero_division=0)),
            "accuracy": float(accuracy_score(y_test, y_pred)),
            "true_positives": int(tp),
            "true_negatives": int(tn),
            "false_positives": int(fp),
            "false_negatives": int(fn),
            "total_samples": len(X_test),
            "breach_samples": int(y_test.sum()),
            "non_breach_samples": len(X_test) - int(y_test.sum())
        }
        
        logger.info(f"✓ Training complete")
        logger.info(f"  AUC: {metrics['auc_score']:.4f}")
        logger.info(f"  F1:  {metrics['f1_score']:.4f}")
        logger.info(f"  Precision: {metrics['precision']:.4f}")
        logger.info(f"  Recall: {metrics['recall']:.4f}")
        
        # Save model and metadata
        self._save_model(metrics)
        
        # Store metrics in database
        self._store_metrics(db, metrics)
        
        self.is_trained = True
        return metrics
    
    def predict(self, priority: str, category: str, customer_tier: str, 
                customer_region: str, created_at: datetime) -> Dict[str, Any]:
        """
        Predict SLA breach for a new ticket
        
        Args:
            priority: Ticket priority
            category: Ticket category
            customer_tier: Customer plan tier
            customer_region: Customer region
            created_at: Ticket creation timestamp
            
        Returns:
            Dictionary with prediction and probability
        """
        if not self.is_trained or self.model is None:
            return {
                "error": "Model not trained",
                "probability": None,
                "prediction": None
            }
        
        # Create feature vector using SAME features as training
        # Assume customer created_at as now (conservative estimate)
        df = pd.DataFrame({
            'priority': [priority],
            'category': [category],
            'customer_tier': [customer_tier],
            'customer_region': [customer_region],
            'created_at': [created_at],
            'customer_created_at': [datetime.utcnow()]  # Fresh customer
        })
        
        X = self.prepare_features(df)
        
        # Get prediction and probability
        prediction = self.model.predict(X)[0]
        probability = self.model.predict_proba(X)[0, 1]
        
        return {
            "probability": float(probability),
            "prediction": "BREACH" if prediction == 1 else "NO_BREACH",
            "confidence": float(max(probability, 1 - probability))
        }
    
    def _save_model(self, metrics: Dict):
        """Save model and metadata to disk"""
        try:
            # Save model
            with open(self.model_path, 'wb') as f:
                pickle.dump({
                    'model': self.model,
                    'encoders': self.encoders,
                    'feature_names': self.feature_names,
                    'metrics': metrics,
                    'trained_at': datetime.utcnow().isoformat()
                }, f)
            logger.info(f"✓ Model saved to {self.model_path}")
        except Exception as e:
            logger.error(f"Failed to save model: {e}")
    
    def load_model(self) -> bool:
        """Load model from disk"""
        try:
            if not self.model_path.exists():
                logger.warning(f"Model file not found: {self.model_path}")
                return False
            
            with open(self.model_path, 'rb') as f:
                data = pickle.load(f)
                self.model = data['model']
                self.encoders = data['encoders']
                self.feature_names = data['feature_names']
                self.is_trained = True
            
            logger.info(f"✓ Model loaded from {self.model_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            return False
    
    def _store_metrics(self, db: Session, metrics: Dict):
        """Store training metrics in database"""
        try:
            training_record = TrainingMetrics(
                trained_at=datetime.utcnow(),
                total_samples=metrics['total_samples'],
                breach_samples=metrics['breach_samples'],
                non_breach_samples=metrics['non_breach_samples'],
                auc_score=metrics['auc_score'],
                f1_score=metrics['f1_score'],
                precision=metrics['precision'],
                recall=metrics['recall'],
                accuracy=metrics['accuracy'],
                true_positives=metrics['true_positives'],
                true_negatives=metrics['true_negatives'],
                false_positives=metrics['false_positives'],
                false_negatives=metrics['false_negatives'],
                model_version="1.0.0",
                model_path=str(self.model_path),
                feature_names=self.feature_names,
                hyperparameters={
                    "n_estimators": settings.n_estimators,
                    "max_depth": settings.max_depth,
                    "min_samples_split": settings.min_samples_split,
                    "class_weight": "balanced"
                }
            )
            db.add(training_record)
            db.commit()
            logger.info("✓ Training metrics stored in database")
        except Exception as e:
            logger.error(f"Failed to store training metrics: {e}")
            db.rollback()
    
    def get_feature_importance(self) -> Optional[Dict[str, float]]:
        """Get feature importance from trained model"""
        if not self.is_trained or self.model is None:
            return None
        
        importances = dict(zip(
            self.feature_names,
            self.model.feature_importances_.tolist()
        ))
        
        return dict(sorted(importances.items(), key=lambda x: x[1], reverse=True))


# Global model instance
_model_instance = None


def get_model() -> MLModel:
    """Get or create global model instance"""
    global _model_instance
    if _model_instance is None:
        _model_instance = MLModel()
        _model_instance.load_model()
    return _model_instance
