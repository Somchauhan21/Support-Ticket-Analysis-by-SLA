'use client';

import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { AlertTriangle, CheckCircle, Loader2 } from 'lucide-react';

interface DataLoaderProps {
  onSuccess: () => void;
}

export default function DataLoader({ onSuccess }: DataLoaderProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ticketsFile, setTicketsFile] = useState<File | null>(null);
  const [customersFile, setCustomersFile] = useState<File | null>(null);
  const [results, setResults] = useState<any>(null);

  const handleLoad = async () => {
    if (!ticketsFile || !customersFile) {
      setError('Please select both CSV files');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      // Load customers first
      const customerForm = new FormData();
      customerForm.append('file', customersFile);
      const customerRes = await fetch('http://localhost:8000/api/load/customers', {
        method: 'POST',
        body: customerForm,
      });

      if (!customerRes.ok) {
        throw new Error('Failed to load customers');
      }

      const customerData = await customerRes.json();

      // Load tickets
      const ticketForm = new FormData();
      ticketForm.append('file', ticketsFile);
      const ticketRes = await fetch('http://localhost:8000/api/load/tickets', {
        method: 'POST',
        body: ticketForm,
      });

      if (!ticketRes.ok) {
        throw new Error('Failed to load tickets');
      }

      const ticketData = await ticketRes.json();

      setResults({
        customers: customerData,
        tickets: ticketData,
      });

      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load data');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-bold">Load Data</h2>

      {error && (
        <Alert variant="destructive">
          <AlertTriangle className="h-4 w-4" />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {results && (
        <Alert className="border-green-200 bg-green-50">
          <CheckCircle className="h-4 w-4 text-green-600" />
          <AlertDescription className="text-green-800">
            <strong>Data loaded successfully!</strong>
            <div className="mt-2 space-y-1 text-sm">
              <p>Customers: {results.customers.valid_rows} loaded</p>
              <p>Tickets: {results.tickets.valid_rows} loaded ({results.tickets.invalid_rows} invalid)</p>
              <p>Priority Distribution: {JSON.stringify(results.tickets.priority_distribution)}</p>
            </div>
          </AlertDescription>
        </Alert>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium mb-2">Customers CSV</label>
          <input
            type="file"
            accept=".csv"
            onChange={(e) => setCustomersFile(e.target.files?.[0] || null)}
            className="w-full border border-border rounded px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium mb-2">Tickets CSV</label>
          <input
            type="file"
            accept=".csv"
            onChange={(e) => setTicketsFile(e.target.files?.[0] || null)}
            className="w-full border border-border rounded px-3 py-2 text-sm"
          />
        </div>
      </div>

      <Button
        onClick={handleLoad}
        disabled={loading}
        className="w-full"
      >
        {loading ? (
          <>
            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            Loading...
          </>
        ) : (
          'Load Data'
        )}
      </Button>
    </div>
  );
}
