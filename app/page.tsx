'use client';

import { useState } from 'react';
import DashboardContainer from '@/components/DashboardContainer';
import DataLoader from '@/components/DataLoader';
import AnalyticsPanel from '@/components/AnalyticsPanel';
import ModelTraining from '@/components/ModelTraining';
import PredictionPanel from '@/components/PredictionPanel';

export default function Home() {
  const [dataLoaded, setDataLoaded] = useState(false);
  const [activeTab, setActiveTab] = useState('analytics');

  return (
    <DashboardContainer>
      <div className="space-y-6">
        {/* Header */}
        <div className="border-b border-border pb-4">
          <h1 className="text-3xl font-bold text-foreground mb-2">
            SLA Breach Prediction System
          </h1>
          <p className="text-muted-foreground">
            Analyze support tickets, predict SLA breaches, and identify problem customers
          </p>
        </div>

        {/* Data Loader */}
        {!dataLoaded && (
          <div className="bg-card border border-border rounded-lg p-6">
            <DataLoader onSuccess={() => setDataLoaded(true)} />
          </div>
        )}

        {/* Tabs */}
        {dataLoaded && (
          <>
            <div className="flex gap-2 border-b border-border">
              <button
                onClick={() => setActiveTab('analytics')}
                className={`px-4 py-2 font-medium ${
                  activeTab === 'analytics'
                    ? 'border-b-2 border-primary text-primary'
                    : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                Analytics
              </button>
              <button
                onClick={() => setActiveTab('model')}
                className={`px-4 py-2 font-medium ${
                  activeTab === 'model'
                    ? 'border-b-2 border-primary text-primary'
                    : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                Model Training
              </button>
              <button
                onClick={() => setActiveTab('predict')}
                className={`px-4 py-2 font-medium ${
                  activeTab === 'predict'
                    ? 'border-b-2 border-primary text-primary'
                    : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                Predictions
              </button>
            </div>

            {/* Analytics Tab */}
            {activeTab === 'analytics' && (
              <AnalyticsPanel />
            )}

            {/* Model Training Tab */}
            {activeTab === 'model' && (
              <ModelTraining />
            )}

            {/* Predictions Tab */}
            {activeTab === 'predict' && (
              <PredictionPanel />
            )}
          </>
        )}
      </div>
    </DashboardContainer>
  );
}
