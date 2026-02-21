'use client';

import { useState, useEffect } from 'react';
import { Button } from '@/components/ui/button';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { AlertTriangle, Loader2 } from 'lucide-react';

interface StatsData {
  total_tickets: number;
  sla_breach_rate: number;
  median_resolution_hours: number | null;
  p95_resolution_hours: number | null;
  daily_volume: Array<{ date: string; count: number }>;
  top_categories: Array<{ category: string; count: number }>;
  problem_customers: Array<{ customer_id: string; breach_rate: number; total_tickets: number }>;
}

export default function AnalyticsPanel() {
  const [stats, setStats] = useState<StatsData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [filters, setFilters] = useState({
    startDate: '',
    endDate: '',
    category: '',
    priority: '',
  });

  const fetchStats = async () => {
    setLoading(true);
    setError(null);

    try {
      const params = new URLSearchParams();
      if (filters.startDate) params.append('start', filters.startDate);
      if (filters.endDate) params.append('end', filters.endDate);
      if (filters.category) params.append('category', filters.category);
      if (filters.priority) params.append('priority', filters.priority);

      const res = await fetch(
        `http://localhost:8000/api/stats/overview?${params}`,
        { method: 'GET' }
      );

      if (!res.ok) {
        throw new Error('Failed to fetch stats');
      }

      const data = await res.json();
      setStats(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch statistics');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStats();
  }, []);

  return (
    <div className="space-y-6 bg-card border border-border rounded-lg p-6">
      <h2 className="text-2xl font-bold">Analytics Dashboard</h2>

      {error && (
        <Alert variant="destructive">
          <AlertTriangle className="h-4 w-4" />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {/* Filters */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
        <div>
          <label className="text-sm font-medium">Start Date</label>
          <input
            type="date"
            value={filters.startDate}
            onChange={(e) =>
              setFilters({ ...filters, startDate: e.target.value })
            }
            className="w-full border border-border rounded px-3 py-2 text-sm mt-1"
          />
        </div>
        <div>
          <label className="text-sm font-medium">End Date</label>
          <input
            type="date"
            value={filters.endDate}
            onChange={(e) =>
              setFilters({ ...filters, endDate: e.target.value })
            }
            className="w-full border border-border rounded px-3 py-2 text-sm mt-1"
          />
        </div>
        <div>
          <label className="text-sm font-medium">Category</label>
          <input
            type="text"
            placeholder="e.g., Bug"
            value={filters.category}
            onChange={(e) =>
              setFilters({ ...filters, category: e.target.value })
            }
            className="w-full border border-border rounded px-3 py-2 text-sm mt-1"
          />
        </div>
        <div>
          <label className="text-sm font-medium">Priority</label>
          <select
            value={filters.priority}
            onChange={(e) =>
              setFilters({ ...filters, priority: e.target.value })
            }
            className="w-full border border-border rounded px-3 py-2 text-sm mt-1"
          >
            <option value="">All</option>
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
            <option value="urgent">Urgent</option>
          </select>
        </div>
      </div>

      <Button onClick={fetchStats} disabled={loading} className="w-full">
        {loading ? (
          <>
            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            Loading...
          </>
        ) : (
          'Apply Filters'
        )}
      </Button>

      {stats && (
        <div className="space-y-6">
          {/* Key Metrics */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="border border-border rounded-lg p-4 bg-background">
              <p className="text-sm text-muted-foreground">Total Tickets</p>
              <p className="text-2xl font-bold">{stats.total_tickets}</p>
            </div>
            <div className="border border-border rounded-lg p-4 bg-background">
              <p className="text-sm text-muted-foreground">SLA Breach Rate</p>
              <p className="text-2xl font-bold text-red-600">
                {(stats.sla_breach_rate * 100).toFixed(1)}%
              </p>
            </div>
            <div className="border border-border rounded-lg p-4 bg-background">
              <p className="text-sm text-muted-foreground">Median Resolution Time</p>
              <p className="text-2xl font-bold">
                {stats.median_resolution_hours ? `${stats.median_resolution_hours.toFixed(1)}h` : 'N/A'}
              </p>
            </div>
            <div className="border border-border rounded-lg p-4 bg-background">
              <p className="text-sm text-muted-foreground">p95 Resolution Time</p>
              <p className="text-2xl font-bold">
                {stats.p95_resolution_hours ? `${stats.p95_resolution_hours.toFixed(1)}h` : 'N/A'}
              </p>
            </div>
          </div>

          {/* Top Categories */}
          <div className="border border-border rounded-lg p-4">
            <h3 className="font-bold mb-3">Top Categories</h3>
            <div className="space-y-2">
              {stats.top_categories.length > 0 ? (
                stats.top_categories.map((cat) => (
                  <div key={cat.category} className="flex justify-between items-center">
                    <span>{cat.category}</span>
                    <span className="font-mono text-sm bg-background px-2 py-1 rounded">
                      {cat.count}
                    </span>
                  </div>
                ))
              ) : (
                <p className="text-muted-foreground">No data</p>
              )}
            </div>
          </div>

          {/* Problem Customers */}
          <div className="border border-border rounded-lg p-4">
            <h3 className="font-bold mb-3">Problem Customers (Highest Breach Rate)</h3>
            <div className="space-y-2">
              {stats.problem_customers.length > 0 ? (
                stats.problem_customers.map((cust) => (
                  <div key={cust.customer_id} className="flex justify-between items-center">
                    <div>
                      <span className="font-mono">{cust.customer_id}</span>
                      <p className="text-xs text-muted-foreground">
                        {cust.total_tickets} tickets
                      </p>
                    </div>
                    <span className="text-red-600 font-bold">
                      {(cust.breach_rate * 100).toFixed(1)}%
                    </span>
                  </div>
                ))
              ) : (
                <p className="text-muted-foreground">No problem customers</p>
              )}
            </div>
          </div>

          {/* Daily Volume */}
          <div className="border border-border rounded-lg p-4">
            <h3 className="font-bold mb-3">Daily Ticket Volume</h3>
            <div className="space-y-1 text-sm max-h-64 overflow-y-auto">
              {stats.daily_volume.length > 0 ? (
                stats.daily_volume.map((day) => (
                  <div key={day.date} className="flex justify-between">
                    <span>{day.date}</span>
                    <span className="font-mono">{day.count}</span>
                  </div>
                ))
              ) : (
                <p className="text-muted-foreground">No data</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
