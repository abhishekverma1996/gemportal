import { useState, useMemo, useEffect } from 'react';
import { TrendingDown, Loader2, ChevronDown, ChevronUp } from 'lucide-react';

interface Contract {
  organisation: string;
  brand: string;
  model: string;
  unit_price: number;
  contract_date: string;
}

interface CategoryData {
  summary: {
    min_price: number;
    avg_price: number;
    max_price: number;
    contracts_count: number;
  };
  contracts: Contract[];
}

interface ContractInsightsProps {
  bidCategories: string[];
}

export function ContractInsights({ bidCategories }: ContractInsightsProps) {
  const [contractData, setContractData] = useState<Record<string, CategoryData>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedCategory, setExpandedCategory] = useState<string | null>(null);
  const [showTimeoutMessage, setShowTimeoutMessage] = useState(false);

  // Timer to show timeout message after 3 seconds
  useEffect(() => {
    let timer: NodeJS.Timeout;
    if (loading) {
      timer = setTimeout(() => {
        setShowTimeoutMessage(true);
      }, 3000); // Show message after 3 seconds
    } else {
      setShowTimeoutMessage(false);
    }
    
    return () => {
      if (timer) clearTimeout(timer);
    };
  }, [loading]);

  const fetchContractInsights = async () => {
    setLoading(true);
    setError(null);
    setContractData({}); // Clear previous data while loading
    
    try {
      const response = await fetch('/api/contracts/insights', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          bid_categories: bidCategories
        })
      });

      if (!response.ok) {
        throw new Error(`API request failed with status ${response.status}`);
      }

      const data = await response.json();
      setContractData(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An unknown error occurred');
      console.error('Error fetching contract insights:', err);
    } finally {
      setLoading(false);
    }
  };

  const toggleCategory = (category: string) => {
    setExpandedCategory(expandedCategory === category ? null : category);
  };

  // Helper function to calculate median
  const calculateMedian = (prices: number[]): number => {
    if (prices.length === 0) return 0;
    const sorted = [...prices].sort((a, b) => a - b);
    const mid = Math.floor(sorted.length / 2);
    return sorted.length % 2 !== 0 
      ? sorted[mid] 
      : (sorted[mid - 1] + sorted[mid]) / 2;
  };

  // Helper function to format date
  const formatDate = (dateString: string): string => {
    if (!dateString) return '—';
    
    // Try to parse the date in DD-MM-YYYY format
    const dateMatch = dateString.match(/^(\d{2})-(\d{2})-(\d{4})$/);
    if (dateMatch) {
      return dateString; // Already in correct format
    }
    
    // If not in DD-MM-YYYY, try to parse as other formats and convert
    try {
      const date = new Date(dateString);
      if (isNaN(date.getTime())) return '—'; // Invalid date
      
      const day = String(date.getDate()).padStart(2, '0');
      const month = String(date.getMonth() + 1).padStart(2, '0');
      const year = date.getFullYear();
      
      return `${day}-${month}-${year}`;
    } catch {
      return '—';
    }
  };

  // Calculate median for each category
  const categoriesWithMedian = useMemo(() => {
    const result: Record<string, CategoryData & { median_price: number }> = {};
    
    Object.entries(contractData).forEach(([category, data]) => {
      const unitPrices = data.contracts
        .map(c => c.unit_price)
        .filter(price => typeof price === 'number' && !isNaN(price) && price > 0);
      
      const median = calculateMedian(unitPrices);
      
      result[category] = {
        ...data,
        median_price: median
      };
    });
    
    return result;
  }, [contractData]);

  return (
    <div className="mt-6">
      <div className="mb-4">
        <button
          onClick={fetchContractInsights}
          disabled={loading}
          className="flex items-center gap-2 bg-primary hover:bg-primary/90 text-primary-foreground px-4 py-2 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {loading ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading Historical Contract Prices...
            </>
          ) : (
            <>
              <TrendingDown className="h-4 w-4" />
              View Historical Contract Prices
            </>
          )}
        </button>
      </div>

      {error && (
        <div className="bg-destructive/10 border border-destructive text-destructive p-4 rounded-lg mb-4">
          Error: {error}
        </div>
      )}

      {/* Timeout message */}
      {loading && showTimeoutMessage && (
        <div className="text-sm text-muted-foreground mb-4 animate-pulse">
          Fetching recent contract references...
        </div>
      )}

      {(Object.keys(contractData).length > 0 || (!loading && Object.keys(contractData).length > 0)) && (
        <div className="space-y-4">
          <h3 className="text-lg font-semibold flex items-center gap-2">
            <TrendingDown className="h-5 w-5 text-primary" />
            Historical Contract Prices
          </h3>
          
          {/* Disclaimer */}
          <div className="text-sm text-muted-foreground bg-muted p-3 rounded-lg">
            Prices shown are for reference only based on past publicly available contracts.
            This tool does not submit bids or guarantee outcomes.
          </div>
          
          {Object.entries(categoriesWithMedian).map(([category, data]) => (
            <div key={category} className="border rounded-lg overflow-hidden">
              <button
                className="w-full flex justify-between items-center p-4 bg-muted hover:bg-muted/80 transition-colors text-left"
                onClick={() => toggleCategory(category)}
              >
                <div>
                  <h4 className="font-medium">{category}</h4>
                  <p className="text-sm text-muted-foreground">
                    {data.summary.contracts_count} contracts found
                  </p>
                </div>
                <div className="flex items-center gap-4">
                  <div className="text-right">
                    <div className="text-sm font-medium">Median: ₹{data.median_price.toLocaleString()}</div>
                    <div className="text-xs text-muted-foreground">Avg: ₹{data.summary.avg_price.toLocaleString(undefined, { maximumFractionDigits: 2 })}</div>
                    <div className="text-xs">Min: ₹{data.summary.min_price.toLocaleString()} | Max: ₹{data.summary.max_price.toLocaleString()}</div>
                  </div>
                  {expandedCategory === category ? (
                    <ChevronUp className="h-5 w-5" />
                  ) : (
                    <ChevronDown className="h-5 w-5" />
                  )}
                </div>
              </button>
              
              {expandedCategory === category && (
                <div className="p-4 bg-background">
                  <div className="overflow-x-auto">
                    <table className="w-full">
                      <thead className="bg-muted">
                        <tr>
                          <th className="text-left py-2 px-3">Organisation</th>
                          <th className="text-left py-2 px-3">Brand</th>
                          <th className="text-left py-2 px-3">Model</th>
                          <th className="text-left py-2 px-3">Unit Price</th>
                          <th className="text-left py-2 px-3">Contract Date</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.contracts.slice(0, 10).map((contract, index) => (
                          <tr key={index} className="border-b hover:bg-muted/50">
                            <td className="py-2 px-3">{contract.organisation}</td>
                            <td className="py-2 px-3">{contract.brand}</td>
                            <td className="py-2 px-3">{contract.model}</td>
                            <td className="py-2 px-3">₹{contract.unit_price.toLocaleString()}</td>
                            <td className="py-2 px-3">{formatDate(contract.contract_date)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}