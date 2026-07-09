import { Star, AlertTriangle, Calendar, RefreshCw, TrendingUp, Target, Tag, Zap } from 'lucide-react';
import React, { useEffect, useMemo, useState } from 'react';
import { HighPriorityBids } from './HighPriorityBids';
import { useDashboardData } from '@/hooks/useDashboardData';
import type { BidStats, AllBid, MasterBid } from '@/types/bid';
import { PageTitle, SectionTitle, CardTitle, BodyText, MutedText } from '@/lib/typography';
import { getFullApiUrl } from '@/lib/api-config';

interface DashboardViewProps {
  stats: BidStats;
  recentBids: (AllBid | MasterBid)[];
  allBidsForInsights?: (AllBid | MasterBid)[];
  onBidClick?: (bidNo: string) => void;
  onNavigateToTab?: (
    tab:
      | 'all-bids'
      | 'relevant-bids'
      | 'new-bids'
      | 'extended-bids'
      | 'active-bids'
      | 'closing-soon'
      | 'master-data'
      | 'recommended'
      | 'new-today'
      | 'analytics'
      | 'my-bids'
      | 'extended'
      | 'search'
      | 'keywords'
      | 'settings'
      | 'scanning',
    options?: { boqActive?: boolean }
  ) => void;
  dashboardBoqActive?: boolean;
  [key: string]: unknown;
}

interface DashboardStatCardProps {
  title: string;
  value: string | number;
  icon: React.ReactNode;
  description?: string;
  trend?: {
    value: number;
    isPositive: boolean;
  };
  onClick?: () => void;
}

function DashboardStatCard({
  title,
  value,
  icon,
  description,
  trend,
  onClick
}: DashboardStatCardProps) {
  const Wrapper = onClick ? 'button' : 'div';

  return (
    <Wrapper
      onClick={onClick}
      className={`
        w-full rounded-xl border border-border bg-card p-4 text-left
        transition-all duration-200 hover:shadow-sm active:scale-[0.99]
        ${onClick ? 'cursor-pointer' : ''}
      `}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="text-3xl font-semibold leading-none text-foreground">
            {value}
          </div>
          <div className="mt-2 text-xs text-muted-foreground">
            {title}
          </div>
          {description && (
            <div className="mt-1 truncate text-xs text-muted-foreground/80">
              {description}
            </div>
          )}
        </div>

        <div className="flex shrink-0 items-center justify-center text-muted-foreground">
          {React.isValidElement(icon) &&
            React.cloneElement(icon as any, {
              className: 'h-4 w-4 text-muted-foreground'
            })}
        </div>
      </div>

      {trend && (
        <div
          className={`mt-3 text-xs ${
            trend.isPositive ? 'text-green-600' : 'text-red-600'
          }`}
        >
          {trend.isPositive ? '\u2191' : '\u2193'} {Math.abs(trend.value)}% vs last week
        </div>
      )}
    </Wrapper>
  );
}

// Helper function to convert date string to day name
const formatDateToDayName = (dateStr: string): string => {
  if (!dateStr || dateStr === 'N/A') return 'N/A';
  
  try {
    // Handle both YYYY-MM-DD and DD-MM-YYYY formats
    let date: Date;
    if (dateStr.includes('-')) {
      const parts = dateStr.split('-');
      if (parts.length === 3) {
        // Check if it's YYYY-MM-DD format (first part is 4 digits)
        if (parts[0].length === 4) {
          date = new Date(parseInt(parts[0]), parseInt(parts[1]) - 1, parseInt(parts[2]));
        } else {
          // Assume DD-MM-YYYY format
          date = new Date(parseInt(parts[2]), parseInt(parts[1]) - 1, parseInt(parts[0]));
        }
        return date.toLocaleDateString('en-US', { weekday: 'short' });
      }
    }
  } catch (e) {
    console.warn('Error parsing date:', dateStr, e);
  }
  
  return dateStr;
};

// Mock data for the charts
const generateTrendData = (bids: any[]): { day: string; bids: number }[] => {
  const today = new Date();
  const trendData: { day: string; bids: number }[] = [];
  
  // Get last 7 days of data
  for (let i = 6; i >= 0; i--) {
    const date = new Date(today);
    date.setDate(date.getDate() - i);
    
    const dayName = date.toLocaleDateString('en-US', { weekday: 'short' });
    const dateString = `${date.getDate().toString().padStart(2, '0')}-${(date.getMonth() + 1).toString().padStart(2, '0')}-${date.getFullYear()}`;
    
    // Count bids for this date
    const bidCount = bids.filter(bid => {
      const lastSeen = bid.lastSeenDate || '';
      return lastSeen.toString().trim() === dateString;
    }).length;
    
    trendData.push({ day: dayName, bids: bidCount });
  }
  
  return trendData;
};

// Generate category data from actual bids
const generateCategoryData = (bids: any[]) => {
  const categoryCounts: Record<string, number> = {};
  
  bids.forEach(bid => {
    const category = bid.itemCategory || 'Uncategorized';
    if (category && category !== 'N/A') {
      categoryCounts[category] = (categoryCounts[category] || 0) + 1;
    }
  });
  
  // Sort by count and take top 5
  const sortedCategories = Object.entries(categoryCounts)
    .sort(([,a], [,b]) => b - a)
    .slice(0, 5);
  
  // Assign colors
  const colors = ['#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6'];
  
  return sortedCategories.map(([name, value], index) => ({
    name,
    value,
    color: colors[index % colors.length]
  }));
};

// Simple Line Chart Component
const SimpleLineChart = ({ data }: { data: { day: string; bids: number }[] }) => {
  const maxValue = Math.max(...data.map((point) => point.bids), 1);

  return (
    <div className="flex h-full items-end justify-between gap-2 border-t px-2 pt-3">
      {data.map((point, index) => {
        const percentage = (point.bids / maxValue) * 100;

        return (
          <div key={index} className="flex flex-col items-center justify-end h-full flex-1">
            <div
              className="w-10 bg-primary rounded-t-md transition-all duration-500 transition-theme"
              style={{
                height: `${percentage}%`,
                minHeight: point.bids > 0 ? '4px' : '0px'  
              }}
            />
            <span className="text-xs mt-1 font-medium text-muted-foreground">{point.day}</span>
            <span className="text-xs text-muted-foreground">{point.bids}</span>
          </div>
        );
      })}
    </div>
  );
};


// Category Progress Bars
const CategoryBars = ({ categories }: { categories: { name: string; value: number; color: string }[] }) => {
  const maxValue = Math.max(...categories.map(item => item.value), 1);
  
  return (
    <div className="space-y-3">
      {categories.map((item, index) => {
        const percentage = (item.value / maxValue) * 100;
        return (
          <div key={index} className="group">
            <div className="flex justify-between gap-3 text-sm mb-1.5">
              <span className="min-w-0 truncate overflow-hidden text-ellipsis whitespace-nowrap font-medium text-foreground group-hover:text-foreground transition-colors transition-theme">
                {item.name}
              </span>
              <span className="shrink-0 text-muted-foreground font-semibold">{item.value} bids</span>
            </div>
            <div className="w-full bg-muted rounded-full h-2.5 transition-theme">
              <div 
                className="h-2.5 rounded-full transition-all duration-700 ease-out"
                style={{ 
                  width: `${percentage}%`,
                  backgroundColor: item.color
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
};

export function DashboardView({
  stats,
  recentBids,
  allBidsForInsights = [],
  onBidClick,
  onNavigateToTab,
  dashboardBoqActive = true
}: DashboardViewProps) {
  // Extract user ID from localStorage
  const user = localStorage.getItem('user') ? JSON.parse(localStorage.getItem('user')!) : null;
  const userId = user?.id || null;
  const [userKeywords, setUserKeywords] = useState<string[]>([]);
  
  // Fetch dashboard-specific data using the new hook
  const { data: dashboardData, loading, error } = useDashboardData({
    userId,
    initialBids: recentBids
  });
  
  // Show error if there's an error loading dashboard data
  if (error) {
    console.error('Dashboard data error:', error);
  }
  
  // Use only high priority bids from API (no fallback)
  const highPriorityBids = dashboardData.highPriorityBids;
  
  // Calculate average match score from high priority bids
  const avgMatchScore = highPriorityBids.length > 0 
    ? Math.round(highPriorityBids.reduce((sum, bid) => sum + bid.score, 0) / highPriorityBids.length)
    : 0;

  // Get top department (most frequent)
  const departmentCounts = highPriorityBids.reduce((acc, bid) => {
    const dept = 'departmentName' in bid ? bid.departmentName : 'N/A';
    if (dept && dept !== 'N/A') {
      acc[dept] = (acc[dept] || 0) + 1;
    }
    return acc;
  }, {} as Record<string, number>);
  
  const topDepartment = Object.entries(departmentCounts)
    .sort(([,a], [,b]) => (b as number) - (a as number))[0]?.[0] || 'N/A';

  // Use real data from API instead of generating mock data
//   const trendData = dashboardData.last7Days.length > 0 
//     ? dashboardData.last7Days.map((item: any) => ({
//         day: formatDateToDayName(item.bid_date || item.date || item.day || item.Date || item.Day || 'N/A'),
//         bids: item.total_bids || item.count || item.bid_count || item.Count || item.BidCount || item.bids || 0
//       }))
//     : [
//         { day: 'Mon', bids: 0 },
//         { day: 'Tue', bids: 0 },
//         { day: 'Wed', bids: 0 },
//         { day: 'Thu', bids: 0 },
//         { day: 'Fri', bids: 0 },
//         { day: 'Sat', bids: 0 },
//         { day: 'Sun', bids: 0 }
//       ];

const generateFull7Days = (): { day: string; bids: number }[] => {
  const today = new Date();

  const apiMap = new Map(
    dashboardData.last7Days.map((item: any) => [
      item.bid_date,
      Number(item.total_bids)
    ])
  );

  const result: { day: string; bids: number }[] = [];

  for (let i = 6; i >= 0; i--) {
    const date = new Date(today);
    date.setDate(today.getDate() - i);

    const yyyy = date.getFullYear();
    const mm = String(date.getMonth() + 1).padStart(2, '0');
    const dd = String(date.getDate()).padStart(2, '0');
    const formatted = `${yyyy}-${mm}-${dd}`;

    result.push({
      day: date.toLocaleDateString('en-US', { weekday: 'short' }),
      bids: apiMap.get(formatted) || 0
    });
  }

  return result;
};

  const trendData = generateFull7Days();
  const highPriorityInsightsBids = highPriorityBids.length > 0 ? highPriorityBids : (allBidsForInsights.length > 0 ? allBidsForInsights : recentBids);

  useEffect(() => {
    const loadKeywords = async () => {
      try {
        const token = localStorage.getItem('token');
        if (!token) return;

        const response = await fetch(getFullApiUrl('keywords/list'), {
          headers: {
            Authorization: `Bearer ${token}`,
            'Content-Type': 'application/json',
          },
        });
        if (!response.ok) return;

        const data = await response.json();
        if (Array.isArray(data.keywords)) {
          setUserKeywords(
            data.keywords
              .map((k: unknown) => String(k).trim())
              .filter(Boolean)
          );
        }
      } catch (err) {
        console.error('Failed to load user keywords:', err);
      }
    };

    loadKeywords();
  }, []);

  const normalizeKeyword = (value: string) => value.trim().toLowerCase();

  const extractBidTokens = (bid: AllBid | MasterBid): string[] => {
    const rawParts: string[] = [];
    const matched = (bid as any).matchedKeywords ?? (bid as any).matched_keywords;

    if (Array.isArray(matched)) rawParts.push(...matched.map((v) => String(v)));
    if (typeof matched === 'string') rawParts.push(matched);
    if ((bid as any).keyword) rawParts.push(String((bid as any).keyword));
    if ((bid as any).whyRelevant) rawParts.push(String((bid as any).whyRelevant));
    if ((bid as any).why_relevant) rawParts.push(String((bid as any).why_relevant));

    return rawParts
      .join(',')
      .split(/[|,;/]+/)
      .map((v) => normalizeKeyword(v))
      .filter(Boolean);
  };

  const todayBestComboRows = useMemo<string[]>(() => {
    const userKeywordSet = new Set(userKeywords.map((kw) => normalizeKeyword(kw)));

    const ranked = [...highPriorityInsightsBids].sort((a, b) => {
      const bScore = Number((b as any).score ?? (b as any).matched_keyword_count ?? 0);
      const aScore = Number((a as any).score ?? (a as any).matched_keyword_count ?? 0);
      return bScore - aScore;
    });

    const rows: string[] = [];
    for (const bid of ranked) {
      const rawTokens = extractBidTokens(bid);
      const uniqueTokens = Array.from(new Set(rawTokens));
      const keywordTokens = uniqueTokens.filter((token) => userKeywordSet.has(token));
      const chosen = (keywordTokens.length > 0 ? keywordTokens : uniqueTokens).slice(0, 5);
      if (chosen.length === 0) continue;

      const rowText = chosen.join(', ');
      if (!rows.includes(rowText)) {
        rows.push(rowText);
      }
      if (rows.length === 5) break;
    }

    return rows;
  }, [highPriorityInsightsBids, userKeywords]);

  
  const categoryData = dashboardData.topCategories.length > 0
    ? dashboardData.topCategories.map((item: any, index: number) => ({
        name: item.item_category || item.category || item.name || item.Category || item.Name || 'N/A',
        value: item.total_bids || item.count || item.bid_count || item.Count || item.BidCount || item.bidCount || 0,
        color: ['#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6'][index % 5]
      }))
    : [
        { name: 'N/A', value: 0, color: '#3B82F6' },
        { name: 'N/A', value: 0, color: '#10B981' },
        { name: 'N/A', value: 0, color: '#F59E0B' },
        { name: 'N/A', value: 0, color: '#EF4444' },
        { name: 'N/A', value: 0, color: '#8B5CF6' }
      ];

  // Handle stats card clicks with proper navigation
  const handleStatsCardClick = (tab: string) => {
    // Map stats card clicks to proper page routes
    let mappedTab: string;
    switch (tab) {
      case 'recommended':
        // Navigate to recommended page for Relevant Bids
        onNavigateToTab?.('recommended');
        return;
      case 'master-data':
        // Navigate to analytics page for BOQ Bids
        onNavigateToTab?.('analytics');
        return;
      case 'my-bids':
        mappedTab = 'all-bids';
        break;
      case 'new-today':
        mappedTab = 'new-today';
        break;
      case 'closing-soon':
        mappedTab = 'closing-soon';
        break;
      case 'extended':
        mappedTab = 'extended-bids';
        break;
      case 'analytics':
        mappedTab = 'master-data';
        // Pass BOQ Active state when navigating to master-data
        onNavigateToTab?.(mappedTab, { boqActive: dashboardBoqActive });
        return;
      case 'search':
        // Navigate through parent component
        onNavigateToTab?.(tab);
        return;
      case 'keywords':
        // Navigate through parent component
        onNavigateToTab?.(tab);
        return;
      case 'settings':
        // Navigate through parent component
        onNavigateToTab?.(tab);
        return;
      case 'scanning':
        // Navigate through parent component
        onNavigateToTab?.(tab);
        return;
      default:
        mappedTab = tab;
    }
    
    onNavigateToTab?.(mappedTab);
  };

  return (
    <div className="p-3 sm:p-4 md:p-6 space-y-5 sm:space-y-6 md:space-y-8">
      <div className="max-w-7xl mx-auto space-y-5 sm:space-y-6 md:space-y-8">
        
        {/* Stats Cards Row */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 sm:gap-5 md:gap-6">
          <DashboardStatCard
            title="Relevant Bids"
            value={stats.relevantBids}
            icon={<Star />}
            description="High match score bids"
            trend={{ value: 12, isPositive: true }}
            onClick={() => handleStatsCardClick('recommended')}
          />
          
          <DashboardStatCard
            title="New Today"
            value={stats.newBidsToday}
            icon={<Calendar />}
            description="Posted today"
            trend={{ value: 5, isPositive: true }}
            onClick={() => handleStatsCardClick('new-today')}
          />
          
          <DashboardStatCard
            title="Closing Soon"
            value={stats.closingSoon}
            icon={<AlertTriangle />}
            description="Within 3 days"
            trend={{ value: 3, isPositive: false }}
            onClick={() => handleStatsCardClick('closing-soon')}
          />
          
          <DashboardStatCard
            title="Extended Bids"
            value={stats.extendedBids}
            icon={<RefreshCw />}
            description="Status: Extended"
            trend={{ value: 8, isPositive: true }}
            onClick={() => handleStatsCardClick('extended')}
          />
          
          <DashboardStatCard
            title="BOQ Bids"
            value={stats.boqBids || 0}
            icon={<TrendingUp />}
            description="Bids with BOQ documents"
            trend={{ value: 5, isPositive: true }}
            onClick={() => handleStatsCardClick('master-data')}
          />
        </div>

        {/* Intelligence Section */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 sm:gap-5 md:gap-6">
          {/* Left: Line Chart */}
          <div className="lg:col-span-2 flex h-[280px] max-h-[280px] flex-col bg-[var(--card)] rounded-2xl border border-[var(--border)] shadow-sm p-4">
            <div className="mb-3 flex items-center gap-2">
              <div className="rounded-lg bg-primary/10 p-2 transition-theme">
                <TrendingUp className="h-4 w-4 text-primary" />
              </div>
              <div>
                <div className="text-sm font-medium text-foreground">Bids in Last 7 Days</div>
                <div className="text-sm font-medium text-muted-foreground">Your bid activity trend</div>
              </div>
            </div>
            {loading.last7Days ? (
              <div className="flex min-h-0 flex-1 items-center justify-center">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
              </div>
            ) : (
              <div className="min-h-0 flex-1">
                <SimpleLineChart data={trendData} />
              </div>
            )}
          </div>

          {/* Right: Top Categories */}
          <div className="flex h-[280px] max-h-[280px] flex-col bg-[var(--card)] rounded-2xl border border-[var(--border)] shadow-sm p-4">
            <div className="mb-3 flex items-center gap-2">
              <div className="rounded-lg bg-success/10 p-2 transition-theme">
                <Target className="h-4 w-4 text-success" />
              </div>
              <div>
                <div className="text-sm font-medium text-foreground">Top Categories</div>
                <div className="text-sm font-medium text-muted-foreground">By bid count</div>
              </div>
            </div>
            {loading.topCategories ? (
              <div className="flex min-h-0 flex-1 items-center justify-center">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-success"></div>
              </div>
            ) : (
              <div className="min-h-0 flex-1 overflow-hidden">
                <CategoryBars categories={categoryData} />
              </div>
            )}
            
            <div className="mt-3 border-t border-border pt-3 transition-theme">
              <div className="flex items-center justify-between text-xs">
                <span className="text-muted-foreground">Total Categories</span>
                <span className="font-semibold text-foreground">{categoryData.length}</span>
              </div>
              <div className="flex items-center justify-between text-xs mt-1.5">
                <span className="text-muted-foreground">Total Bids</span>
                <span className="font-semibold text-foreground">{categoryData.reduce((sum, item) => sum + item.value, 0)}</span>
              </div>
            </div>
          </div>
        </div>

        {/* High Priority Bids */}
        {loading.highPriorityBids ? (
          <div className="bg-card rounded-2xl border border-border shadow-sm p-5 transition-theme">
            <div className="flex items-center justify-between pb-4">
              <SectionTitle>High Priority Bids</SectionTitle>
              <BodyText>Based on your keywords and match scores</BodyText>
            </div>
            <div className="flex justify-center items-center h-48">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
            </div>
          </div>
        ) : highPriorityBids.length > 0 ? (
          <HighPriorityBids 
            bids={highPriorityBids.map((bid: any) => ({
              ...bid,
              bidNo: bid.bid_no || bid.bidNo || 'N/A',
              endDate: bid.end_date || bid.endDate || 'N/A',
              ministryStateName: bid.ministry_state_name || bid.ministryStateName || 'N/A',
              departmentName: bid.department_name || bid.departmentName || 'N/A',
              itemCategory: bid.item_category || bid.itemCategory || 'N/A',
              score: bid.score ?? bid.matched_keyword_count ?? 0,
              matchedKeywords: bid.matched_keywords || '',
              consigneeCity: bid.consignee_city || bid.consigneeCity || 'N/A',
            }))}
            onBidClick={onBidClick}
          />
        ) : (
          <div className="bg-[var(--card)] rounded-2xl border border-[var(--border)] shadow-sm p-5">
            <div className="p-6 sm:p-8 md:p-12 text-center">
              <div className="bg-muted rounded-full w-16 h-16 flex items-center justify-center mx-auto mb-4 transition-theme">
                <Target className="h-8 w-8 text-muted-foreground" />
              </div>
              <CardTitle className="mb-2">No high priority bids found</CardTitle>
              <BodyText>Check back later for new recommendations</BodyText>
            </div>
          </div>
        )}

        {/* Bottom Section - Keywords and Best Combo */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 sm:gap-5 md:gap-6 items-start">
          {/* My Keywords */}
          <div className="bg-card rounded-2xl border border-border shadow-sm p-4 sm:p-5 h-fit">
            <div className="mb-6 flex items-center gap-2">
              <Tag className="h-4 w-4 text-muted-foreground" />
              <CardTitle>My Keywords ({userKeywords.length})</CardTitle>
            </div>
            <div className="rounded-xl bg-muted/70 p-3 sm:p-4">
              {userKeywords.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {userKeywords.map((keyword) => (
                    <span
                      key={keyword}
                      className="inline-flex items-center rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700"
                    >
                      {keyword}
                    </span>
                  ))}
                </div>
              ) : (
                <MutedText>No keywords found for this user.</MutedText>
              )}
            </div>
          </div>

          {/* Best Keyword Combos */}
          <div className="bg-card rounded-2xl border border-border shadow-sm p-4 sm:p-5 h-fit">
            <div className="mb-4">
              <div className="flex items-center gap-2">
                <Zap className="h-4 w-4 text-muted-foreground" />
                <CardTitle>Today Best Keyword Combo</CardTitle>
              </div>
              <p className="mt-1 text-sm text-muted-foreground">Click any combo to start a scan</p>
            </div>
            <div className="rounded-xl bg-muted/70 p-3 sm:p-4">
              {todayBestComboRows.length > 0 ? (
                <div className="space-y-2.5">
                  {todayBestComboRows.map((combo, index) => (
                    <button
                      key={`${combo}-${index}`}
                      type="button"
                      onClick={() => onNavigateToTab?.('scanning')}
                      className="w-full rounded-lg border border-border bg-background/90 px-2 py-2 text-left transition-colors hover:bg-blue-50 cursor-pointer"
                    >
                      <span className="flex items-start gap-2">
                        <span className="inline-flex h-5 min-w-5 shrink-0 items-center justify-center rounded-full bg-blue-600 px-1.5 text-xs font-semibold text-white">
                          {index + 1}
                        </span>
                        <span className="text-sm leading-relaxed text-gray-700 break-words">
                          {combo}
                        </span>
                      </span>
                    </button>
                  ))}
                </div>
              ) : (
                <MutedText>High priority bids se combo generate nahi ho paya.</MutedText>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

