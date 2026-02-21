'use client';

import React from 'react';

interface DashboardContainerProps {
  children: React.ReactNode;
}

export default function DashboardContainer({ children }: DashboardContainerProps) {
  return (
    <main className="min-h-screen bg-background">
      <div className="max-w-7xl mx-auto p-6">
        {children}
      </div>
    </main>
  );
}
