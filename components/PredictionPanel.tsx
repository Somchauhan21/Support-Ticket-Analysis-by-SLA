'use client';

import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { AlertTriangle, AlertCircle } from 'lucide-react';

interface PredictionResult {
  probability: number;
  prediction: string;
  confidence: number;
}

export default function PredictionPanel() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<PredictionResult | null>(null);
  const [formData, setFormData] = useState({
    priority: 'medium',
    category: 'Bug',
    customer_tier: 'free',
    created_at: new Date().toISOString().split('T')[0],
  });

  const handlePredict = async () => {
    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const res = await fetch('http://localhost:8000/api/predict', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          priority: formData.priority,
          category: formData.category,
          customer_tier: formData.customer_tier,
          created_at: `${formData.created_at}T00:00:00Z`,
        }),
      });

      if (!res.ok) {
        throw new Error('Prediction failed');
      }

      const data = await res.json();
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Prediction failed');
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    setFormData({
      priority: 'medium',
      category: 'Bug',
      customer_tier: 'free',
      created_at: new Date().toISOString().split('T')[0],
    });
    setResult(null);
    setError(null);
  };

  return (
    <div className="space-y-6 bg-card border border-border rounded-lg p-6">
      <h2 className="text-2xl font-bold">Predict SLA Breach</h2>

      <div className="bg-amber-50 border border-amber-200 rounded-lg p-4">
        <h3 className="font-semibold text-amber-900 mb-2">How It Works</h3>
        <p className="text-sm text-amber-800">
          This model predicts whether a support ticket will breach its SLA based on the priority,
          category, and customer plan. The prediction uses only features available at ticket creation
          time, ensuring no data leakage.
        </p>
      </div>

      {error && (
        <Alert variant="destructive">
          <AlertTriangle className="h-4 w-4" />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {/* Input Form */}
      <div className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium mb-2">Priority</label>
            <select
              value={formData.priority}
              onChange={(e) => {
                setFormData({ ...formData, priority: e.target.value });
                setResult(null);
              }}
              className="w-full border border-border rounded px-3 py-2 text-sm"
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="urgent">Urgent</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium mb-2">Category</label>
            <input
              type="text"
              placeholder="e.g., Bug, Billing, Feature"
              value={formData.category}
              onChange={(e) => {
                setFormData({ ...formData, category: e.target.value });
                setResult(null);
              }}
              className="w-full border border-border rounded px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-sm font-medium mb-2">Customer Plan</label>
            <select
              value={formData.customer_tier}
              onChange={(e) => {
                setFormData({ ...formData, customer_tier: e.target.value });
                setResult(null);
              }}
              className="w-full border border-border rounded px-3 py-2 text-sm"
            >
              <option value="free">Free</option>
              <option value="pro">Pro</option>
              <option value="business">Business</option>
              <option value="enterprise">Enterprise</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium mb-2">Created Date</label>
            <input
              type="date"
              value={formData.created_at}
              onChange={(e) => {
                setFormData({ ...formData, created_at: e.target.value });
                setResult(null);
              }}
              className="w-full border border-border rounded px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div className="flex gap-3">
          <Button onClick={handlePredict} disabled={loading} className="flex-1">
            {loading ? 'Predicting...' : 'Predict SLA Breach'}
          </Button>
          {result && (
            <Button onClick={handleReset} variant="outline" className="flex-1">
              Clear
            </Button>
          )}
        </div>
      </div>

      {/* Results */}
      {result && (
        <div className="space-y-4">
          <div
            className={`border-2 rounded-lg p-6 text-center ${
              result.prediction === 'BREACH'
                ? 'border-red-200 bg-red-50'
                : 'border-green-200 bg-green-50'
            }`}
          >
            <div className="flex items-center justify-center mb-3">
              {result.prediction === 'BREACH' ? (
                <AlertCircle className="h-8 w-8 text-red-600" />
              ) : (
                <AlertCircle className="h-8 w-8 text-green-600" />
              )}
            </div>

            <p
              className={`text-lg font-bold ${
                result.prediction === 'BREACH'
                  ? 'text-red-700'
                  : 'text-green-700'
              }`}
            >
              {result.prediction === 'BREACH' ? 'WILL BREACH SLA' : 'NO SLA BREACH'}
            </p>

            <p className="text-sm mt-2 font-mono">
              Probability: {(result.probability * 100).toFixed(1)}%
            </p>
          </div>

          {/* Prediction Details */}
          <div className="border border-border rounded-lg p-4 space-y-2">
            <h3 className="font-bold">Prediction Details</h3>
            <div className="text-sm space-y-1">
              <p>
                <strong>Priority:</strong> {formData.priority}
              </p>
              <p>
                <strong>Category:</strong> {formData.category}
              </p>
              <p>
                <strong>Customer Plan:</strong> {formData.customer_tier}
              </p>
              <p>
                <strong>Confidence Score:</strong>{' '}
                <span className="font-mono">
                  {(result.confidence * 100).toFixed(1)}%
                </span>
              </p>
            </div>
          </div>

          {/* Recommendation */}
          <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
            <h3 className="font-semibold text-blue-900 mb-2">Recommendation</h3>
            <p className="text-sm text-blue-800">
              {result.prediction === 'BREACH'
                ? 'This ticket is predicted to breach its SLA. Consider escalating and prioritizing this ticket.'
                : 'This ticket is unlikely to breach its SLA. Standard handling should be sufficient.'}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
