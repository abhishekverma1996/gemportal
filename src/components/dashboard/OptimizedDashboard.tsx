import React, { useState, useEffect } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Loader2, TrendingUp, Calendar, Clock, AlertTriangle } from 'lucide-react';
import type { MasterBid, BidStats } from '@/types/bid';
import { useApiData } from '@/hooks/useApiData';

const getDaysLeftLabel = (endDate: string) => {
  if (!endDate || endDate === 'N/A') return null;

  const parsed = new Date(endDate.replace(/-/g, '/'));
  if (Number.isNaN(parsed.getTime())) return null;

  const today = new Date();
  today.setHours(0, 0, 0, 0);
  parsed.setHours(0, 0, 0, 0);

  const diff = Math.ceil((parsed.getTime() - today.getTime()) / (1000 * 60 * 60 * 24));
  return diff <= 0 ? 'Expired' : `${diff} Days Left`;
};

interface OptimizedDashboardProps {
  userId: number | null;
}

const OptimizedDashboard = ({ userId }: OptimizedDashboardProps) => {
  const { relevantBids, stats, loading: apiLoading, error } = useApiData(userId);
  
  const [summaryLoading, setSummaryLoading] = useState(true);
  const [currentPage, setCurrentPage] = useState(1);

  // Load dashboard summary first (instant)
  useEffect(() => {
    const loadDashboardSummary = async () => {
      if (!userId) return;
      
      try {
        setSummaryLoading(true);
        const token = localStorage.getItem('token');
        const response = await fetch('/api/dashboard', {
          headers: { 'Authorization': `Bearer ${token}` }
        });
        
        if (response.ok) {
          await response.json();
        }
      } catch (error) {
        console.error('Failed to load summary:', error);
      } finally {
        setSummaryLoading(false);
      }
    };

    loadDashboardSummary();
  }, [userId]);

  // Load more pages when user requests (using useApiData pagination)
  const loadMorePages = async () => {
    // This function can be implemented if needed for additional pagination
    // Currently, useApiData handles the main loading
  };

  return (
    <div className="space-y-6">
      {/* Summary Cards - Load instantly */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Relevant Bids</CardTitle>
            <TrendingUp className="h-4 w-4 text-success" />
          </CardHeader>
          <CardContent>
            {summaryLoading ? (
              <div className="h-6 bg-muted rounded animate-pulse"></div>
            ) : (
              <div className="text-2xl font-bold">{stats.relevantBids}</div>
            )}
            <p className="text-xs text-muted-foreground">Showing highest relevance bids first</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">New Today</CardTitle>
            <Calendar className="h-4 w-4 text-primary" />
          </CardHeader>
          <CardContent>
            {summaryLoading ? (
              <div className="h-6 bg-muted rounded animate-pulse"></div>
            ) : (
              <div className="text-2xl font-bold">{stats.newBidsToday}</div>
            )}
            <p className="text-xs text-muted-foreground">Published today</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Extended</CardTitle>
            <Clock className="h-4 w-4 text-warning" />
          </CardHeader>
          <CardContent>
            {summaryLoading ? (
              <div className="h-6 bg-muted rounded animate-pulse"></div>
            ) : (
              <div className="text-2xl font-bold">{stats.extendedBids}</div>
            )}
            <p className="text-xs text-muted-foreground">Deadline extended</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Closing Soon</CardTitle>
            <AlertTriangle className="h-4 w-4 text-destructive" />
          </CardHeader>
          <CardContent>
            {summaryLoading ? (
              <div className="h-6 bg-muted rounded animate-pulse"></div>
            ) : (
              <div className="text-2xl font-bold">{stats.closingSoon}</div>
            )}
            <p className="text-xs text-muted-foreground">Within 3 days</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">BOQ Bids</CardTitle>
            <AlertTriangle className="h-4 w-4 text-destructive" />
          </CardHeader>
          <CardContent>
            {summaryLoading ? (
              <div className="h-6 bg-muted rounded animate-pulse"></div>
            ) : (
              <div className="text-2xl font-bold">{stats.boqBids}</div>
            )}
            <p className="text-xs text-muted-foreground">High value, document-heavy bids</p>
          </CardContent>
        </Card>
      </div>

      {/* Relevant Bids Section - Priority Loading */}
      <Card>
        <CardHeader>
          <CardTitle>Top Relevant Bids</CardTitle>
          <p className="text-sm text-muted-foreground">
            Showing highest scoring bids first based on your keywords
          </p>
        </CardHeader>
        <CardContent>
          {apiLoading ? (
            <div className="space-y-4">
              {[...Array(3)].map((_, i) => (
                <div key={i} className="h-24 bg-muted rounded animate-pulse"></div>
              ))}
            </div>
          ) : (
            <div className="space-y-4">
              {relevantBids.map((bid, index) => (
                <div key={`${bid.bidNo}-${index}`} className="p-4 border rounded-lg hover:bg-accent transition-colors transition-theme">
                  <div className="flex justify-between items-start">
                    <div>
                      <h3 className="font-semibold text-lg text-foreground">{bid.bidNo}</h3>
                      <p className="text-sm text-muted-foreground mt-1">{bid.itemCategory}</p>
                      <div className="flex gap-2 mt-2">
                        <span className="px-2 py-1 bg-primary/10 text-primary text-xs rounded transition-theme">
                          Score: {bid.score}
                        </span>
                        <span className="px-2 py-1 bg-muted text-muted-foreground text-xs rounded">
                          Ends: {bid.endDate}
                        </span>
                      </div>
                      {getDaysLeftLabel(bid.endDate) ? (
                        <div className="mt-2">
                          <span
                            className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold shadow-sm ${
                              getDaysLeftLabel(bid.endDate) === 'Expired'
                                ? 'bg-destructive text-destructive-foreground'
                                : 'bg-orange-500 text-white'
                            }`}
                          >
                            {getDaysLeftLabel(bid.endDate)}
                          </span>
                        </div>
                      ) : null}
                    </div>
                    <Button variant="outline" size="sm">View Details</Button>
                  </div>
                </div>
              ))}
              
              {/* Pagination controls can be added here if needed */}
              
              {relevantBids.length === 0 && !apiLoading && (
                <div className="text-center py-8 text-muted-foreground">
                  No relevant bids found for your keywords
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};

export default OptimizedDashboard;
