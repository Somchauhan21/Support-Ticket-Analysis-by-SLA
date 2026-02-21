'use client';

import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { AlertTriangle, CheckCircle, Loader2 } from 'lucide-react';

interface Metrics {
  auc_score: number;
  f1_score: number;
  accuracy_score: number;
  confusion_matrix: {
    tn: number;
    fp: number;
    fn: number;
    tp: number;
  };
  feature_importance?: Record<string, number>;
  training_date: string;
  samples_trained_on: number;
}

export default function ModelTraining() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [showMetrics, setShowMetrics] = useState(false);

  const handleTrain = async () => {
    setLoading(true);
    setError(null);

    try {
      const res = await fetch('http://localhost:8000/api/train', {
        method: 'POST',
      });

      if (!res.ok) {
        throw new Error('Training failed');
      }

      const data = await res.json();
      setMetrics(data.metrics);
      setShowMetrics(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Training failed');
    } finally {
      setLoading(false);
    }
  };

  const handleFetchMetrics = async () => {
    setLoading(true);
    setError(null);

    try {
      const res = await fetch('http://localhost:8000/api/model/metrics', {
        method: 'GET',
      });

      if (!res.ok) {
        throw new Error('Failed to fetch metrics');
      }

      const data = await res.json();
      setMetrics(data);
      setShowMetrics(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch metrics');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6 bg-card border border-border rounded-lg p-6">
      <h2 className="text-2xl font-bold">Model Training</h2>

      <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
        <h3 className="font-semibold text-blue-900 mb-2">About the Model</h3>
        <ul className="text-sm text-blue-800 space-y-1 list-disc list-inside">
          <li><strong>Algorithm:</strong> Random Forest Classifier</li>
          <li><strong>Features:</strong> priority, category, plan, region, tenure_months, channel</li>
          <li><strong>Target:</strong> SLA breach based on first response time</li>
          <li><strong>No Data Leakage:</strong> Only uses features available at ticket creation</li>
        </ul>
      </div>

      {error && (
        <Alert variant="destructive">
          <AlertTriangle className="h-4 w-4" />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {showMetrics && metrics && (
        <Alert className="border-green-200 bg-green-50">
          <CheckCircle className="h-4 w-4 text-green-600" />
          <AlertDescription className="text-green-800">
            Model training completed successfully!
          </AlertDescription>
        </Alert>
      )}

      <div className="flex gap-3">
        <Button onClick={handleTrain} disabled={loading} className="flex-1">
          {loading ? (
            <>
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              Training...
            </>
          ) : (
            'Train New Model'
          )}
        </Button>
        <Button onClick={handleFetchMetrics} disabled={loading} variant="outline" className="flex-1">
          {loading ? (
            <>
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              Loading...
            </>
          ) : (
            'Load Latest Metrics'
          )}
        </Button>
      </div>

      {showMetrics && metrics && (
        <div className="space-y-6">
          {/* Performance Metrics */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="border border-border rounded-lg p-4 bg-background">
              <p className="text-sm text-muted-foreground">AUC Score</p>
              <p className="text-3xl font-bold text-blue-600">
                {metrics.auc_score.toFixed(3)}
              </p>
              <p className="text-xs text-muted-foreground mt-1">
                Excellent: 0.95+, Good: 0.85+
              </p>
            </div>
            <div className="border border-border rounded-lg p-4 bg-background">
              <p className="text-sm text-muted-foreground">F1 Score</p>
              <p className="text-3xl font-bold text-green-600">
                {metrics.f1_score.toFixed(3)}
              </p>
              <p className="text-xs text-muted-foreground mt-1">
                Harmonic mean of precision & recall
              </p>
            </div>
            <div className="border border-border rounded-lg p-4 bg-background">
              <p className="text-sm text-muted-foreground">Accuracy</p>
              <p className="text-3xl font-bold text-purple-600">
                {(metrics.accuracy_score * 100).toFixed(1)}%
              </p>
              <p className="text-xs text-muted-foreground mt-1">
                Overall correct predictions
              </p>
            </div>
          </div>

          {/* Confusion Matrix */}
          <div className="border border-border rounded-lg p-4">
            <h3 className="font-bold mb-3">Confusion Matrix</h3>
            <div className="grid grid-cols-2 gap-4">
              <div className="border border-border rounded p-3 bg-background text-center">
                <p className="text-xs text-muted-foreground">True Negatives</p>
                <p className="text-2xl font-bold">{metrics.confusion_matrix.tn}</p>
              </div>
              <div className="border border-red-200 rounded p-3 bg-red-50 text-center">
                <p className="text-xs text-red-700">False Positives</p>
                <p className="text-2xl font-bold text-red-600">
                  {metrics.confusion_matrix.fp}
                </p>
              </div>
              <div className="border border-orange-200 rounded p-3 bg-orange-50 text-center">
                <p className="text-xs text-orange-700">False Negatives</p>
                <p className="text-2xl font-bold text-orange-600">
                  {metrics.confusion_matrix.fn}
                </p>
              </div>
              <div className="border border-green-200 rounded p-3 bg-green-50 text-center">
                <p className="text-xs text-green-700">True Positives</p>
                <p className="text-2xl font-bold text-green-600">
                  {metrics.confusion_matrix.tp}
                </p>
              </div>
            </div>
          </div>

          {/* Training Info */}
          <div className="border border-border rounded-lg p-4 bg-background">
            <p className="text-sm">
              <strong>Samples Trained On:</strong> {metrics.samples_trained_on}
            </p>
            <p className="text-sm mt-2">
              <strong>Training Date:</strong>{' '}
              {new Date(metrics.training_date).toLocaleString()}
            </p>
          </div>

          {/* Feature Importance */}
          {metrics.feature_importance && (
            <div className="border border-border rounded-lg p-4">
              <h3 className="font-bold mb-3">Feature Importance</h3>
              <div className="space-y-2">
                {Object.entries(metrics.feature_importance)
                  .sort((a, b) => b[1] - a[1])
                  .map(([feature, importance]) => (
                    <div key={feature} className="flex items-center">
                      <span className="w-24 text-sm font-mono">{feature}</span>
                      <div className="flex-1 bg-background rounded h-6 overflow-hidden">
                        <div
                          className="bg-gradient-to-r from-blue-400 to-blue-600 h-full"
                          style={{ width: `${importance * 100}%` }}
                        />
                      </div>
                      <span className="w-16 text-right text-sm font-mono">
                        {(importance * 100).toFixed(1)}%
                      </span>
                    </div>
                  ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
