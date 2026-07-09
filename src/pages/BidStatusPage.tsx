import { useState } from 'react';
import { getFullApiUrl } from '@/lib/api-config';

type BidResult = {
  bid_no: string;
  showbid_id: string;
  bid_id?: number | null;
  total_applied?: number | null;
  total_qualified?: number | null;
  total_disqualified?: number | null;
  is_financial_open?: boolean | null;
  is_result_complete?: boolean | null;
  winner_name?: string | null;
  participants?: Array<{
    seller_name?: string | null;
    technical_status?: string | null;
    price?: string | null;
    rank?: string | null;
    is_winner?: boolean | null;
    is_my_company?: boolean | null;
  }>;
  fetched_at?: string;
};

export default function BidStatusPage() {
  const [input, setInput] = useState('');
  const [useShowBidId, setUseShowBidId] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<BidResult | null>(null);

  const formatFetchedAt = (value?: string) => {
    if (!value) return 'Just now';
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return value;
    return parsed.toLocaleString('en-IN', {
      year: 'numeric',
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const yesNoBadge = (value?: boolean | null) => (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${
        value ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
      }`}
    >
      {value ? 'Yes' : 'No'}
    </span>
  );

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const inputValue = input.trim();

    if (!inputValue) {
      setError('Please enter a valid GEM bid number or ShowBid ID.');
      setResult(null);
      return;
    }

    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const token = localStorage.getItem('token');

      // If using ShowBid ID directly, call different endpoint
      if (useShowBidId) {
        // Direct ShowBid ID lookup
        const response = await fetch(
          getFullApiUrl(`bid-result/by-showbid/${encodeURIComponent(inputValue)}`),
          {
            headers: token ? { Authorization: `Bearer ${token}` } : {},
          }
        );

        if (!response.ok) {
          const text = await response.text();
          throw new Error(text || `Failed to fetch bid status (${response.status})`);
        }

        const payload = await response.json();
        if (!payload?.success) {
          throw new Error(payload?.message || 'Failed to fetch bid status');
        }

        setResult(payload.data as BidResult);
      } else {
        // Regular bid number lookup (existing logic)
        const response = await fetch(
          getFullApiUrl(`bid-result?bid_no=${encodeURIComponent(inputValue)}`),
          {
            headers: token ? { Authorization: `Bearer ${token}` } : {},
          }
        );

        if (!response.ok) {
          const text = await response.text();
          throw new Error(text || `Failed to fetch bid status (${response.status})`);
        }

        const payload = await response.json();
        if (!payload?.success) {
          throw new Error(payload?.message || 'Failed to fetch bid status');
        }

        setResult(payload.data as BidResult);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch bid status');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="mb-6 border-b border-border pb-4">
        <h1 className="text-2xl font-semibold text-foreground">Bid Status</h1>
        <p className="text-sm text-muted-foreground">
          Enter a GEM bid number to fetch the latest result-view status. Some bids update after technical/financial evaluation.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="rounded-xl border border-border bg-card p-6">
        <div className="mb-4 flex items-center gap-2">
          <input
            type="checkbox"
            id="useShowBidId"
            checked={useShowBidId}
            onChange={(e) => setUseShowBidId(e.target.checked)}
            className="h-4 w-4 rounded border-border text-primary focus:ring-primary"
          />
          <label htmlFor="useShowBidId" className="text-sm font-medium text-foreground cursor-pointer select-none">
            Use ShowBid ID directly (without bid number lookup)
          </label>
        </div>

        <label htmlFor="bidNo" className="block text-sm font-medium text-foreground">
          {useShowBidId ? 'ShowBid ID' : 'GEM Bid Number'}
        </label>
        <div className="mt-2 flex flex-col gap-3 sm:flex-row sm:items-center">
          <input
            id="bidNo"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={useShowBidId ? '8973336' : 'GEM/2026/B/7182474'}
            className="flex-1 rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none focus:border-primary"
          />
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center justify-center rounded-lg bg-primary px-6 py-2 text-sm font-semibold text-white transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-70"
          >
            {loading ? 'Fetching...' : 'Get Status'}
          </button>
        </div>
        {error ? (
          <p className="mt-3 text-sm text-destructive">{error}</p>
        ) : null}

        {!useShowBidId && (
          <p className="mt-2 text-xs text-muted-foreground">
            ℹ Enter GEM bid number (e.g., GEM/2026/B/7228037). System will find ShowBid ID from database.
          </p>
        )}
        {useShowBidId && (
          <p className="mt-2 text-xs text-muted-foreground">
            ℹ Enter ShowBid ID directly (e.g., 8973336). Skips database lookup and fetches from GeM website.
          </p>
        )}
      </form>

      {result ? (
        <div className="rounded-xl border border-border bg-card p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1">
              <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">BID SNAPSHOT</p>
              <p className="text-xl font-semibold text-foreground">{result.bid_no}</p>
              <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <span className="rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground">ShowBid ID: {result.showbid_id}</span>
                <span className="rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground">
                  Fetched: {formatFetchedAt(result.fetched_at)}
                </span>
              </div>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className="text-muted-foreground">Financial Open</span>
              {yesNoBadge(result.is_financial_open)}
              <span className="text-muted-foreground">Result Complete</span>
              {yesNoBadge(result.is_result_complete)}
            </div>
          </div>

          <div className="mt-5 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <div className="rounded-lg bg-muted p-3">
              <p className="text-xs uppercase text-muted-foreground">Applied</p>
              <p className="text-2xl font-semibold text-foreground">{result.total_applied ?? '-'}</p>
            </div>
            <div className="rounded-lg bg-muted p-3">
              <p className="text-xs uppercase text-muted-foreground">Qualified</p>
              <p className="text-2xl font-semibold text-foreground">{result.total_qualified ?? '-'}</p>
            </div>
            <div className="rounded-lg bg-muted p-3">
              <p className="text-xs uppercase text-muted-foreground">Disqualified</p>
              <p className={`text-2xl font-semibold ${
                Number(result.total_disqualified ?? 0) === 0 ? 'text-green-600' : 'text-red-600'
              }`}>
                {result.total_disqualified ?? '-'}
              </p>
            </div>
            <div className="rounded-lg bg-muted p-3">
              <p className="text-xs uppercase text-muted-foreground">Winner (L1)</p>
              <p className="text-sm font-medium text-foreground whitespace-normal break-words">
                {result.winner_name ? `👑 ${result.winner_name}` : '-'}
              </p>
            </div>
            <div className="rounded-lg bg-muted p-3">
              <p className="text-xs uppercase text-muted-foreground">Financial</p>
              <div className="mt-1">{yesNoBadge(result.is_financial_open)}</div>
            </div>
            <div className="rounded-lg bg-muted p-3">
              <p className="text-xs uppercase text-muted-foreground">Complete</p>
              <div className="mt-1">{yesNoBadge(result.is_result_complete)}</div>
            </div>
          </div>

          {result.participants?.length ? (
            <div className="mt-6">
              <div className="flex items-center justify-between">
                <p className="text-lg font-semibold text-foreground">Participants</p>
                <p className="rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground">
                  Total: {result.participants.length}
                </p>
              </div>
              <div className="mt-2 max-h-[420px] overflow-x-auto rounded-xl border border-border">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 bg-muted/50 text-xs font-medium uppercase text-muted-foreground">
                    <tr>
                      <th className="px-3 py-2 font-medium">Seller</th>
                      <th className="px-3 py-2 font-medium">Technical</th>
                      <th className="px-3 py-2 font-medium">Price</th>
                      <th className="px-3 py-2 font-medium">Rank</th>
                      <th className="px-3 py-2 font-medium">Winner</th>
                      <th className="px-3 py-2 font-medium">My Company</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.participants.map((p, idx) => (
                      <tr
                        key={`${p.seller_name || 'seller'}-${idx}`}
                        className={`border-b border-border transition-colors hover:bg-muted/30 ${
                          p.is_my_company ? 'bg-blue-50/30' : ''
                        }`}
                      >
                        <td className="px-3 py-2">{p.seller_name || '-'}</td>
                        <td className="px-3 py-2">
                          <span
                            className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                              p.technical_status === 'Qualified'
                                ? 'bg-green-100 text-green-700'
                                : p.technical_status === 'Disqualified'
                                ? 'bg-red-100 text-red-700'
                                : 'bg-slate-100 text-slate-600'
                            }`}
                          >
                            {p.technical_status || '-'}
                          </span>
                        </td>
                        <td className="px-3 py-2">{p.price || '-'}</td>
                        <td className={`px-3 py-2 ${p.rank === 'L1' ? 'font-bold text-primary' : 'text-foreground'}`}>
                          {p.rank || '-'}
                        </td>
                        <td className={`px-3 py-2 ${p.is_winner ? 'font-medium text-green-600' : 'text-muted-foreground'}`}>
                          {p.is_winner ? 'Yes' : 'No'}
                        </td>
                        <td className={`px-3 py-2 ${p.is_my_company ? 'font-medium text-green-600' : 'text-muted-foreground'}`}>
                          {p.is_my_company ? 'Yes' : 'No'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
