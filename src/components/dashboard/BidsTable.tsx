import React, { useState, useMemo, useEffect } from 'react';
import { Search, ChevronLeft, ChevronRight, Star } from 'lucide-react';
import type { AllBid, MasterBid, BidStats } from '@/types/bid';
import { MutedText } from '@/lib/typography';
import { getFullApiUrl } from '@/lib/api-config';

interface BidsTableProps {
  title: string;
  subtitle: string;
  bids: (AllBid | MasterBid)[];
  stats?: BidStats;
  tableType: 'all' | 'relevant' | 'active' | 'closing-soon' | 'new-bids' | 'extended-bids';
  keywordFilter?: string;
  searchQuery?: string;
  statusFilter?: string;
  onStatusFilterChange?: (status: string) => void;
}

const ITEMS_PER_PAGE = 15;

export function BidsTable({ title, subtitle, bids, stats, tableType, keywordFilter: propKeywordFilter = '', searchQuery: propSearchQuery = '', statusFilter = '', onStatusFilterChange }: BidsTableProps) {
  const [localSearchQuery, setSearchQuery] = useState('');
  const [localKeywordFilter, setKeywordFilter] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [favoriteBidNos, setFavoriteBidNos] = useState<Set<string>>(new Set());
  
  // Use prop values if provided, otherwise use local state
  const effectiveSearchQuery = propSearchQuery !== undefined ? propSearchQuery : localSearchQuery;
  const effectiveKeywordFilter = propKeywordFilter !== undefined ? propKeywordFilter : localKeywordFilter;
  
  // Get unique keywords for the filter dropdown
  const uniqueKeywords = useMemo(() => {
    const keywords = new Set(bids.map(bid => bid.keyword));
    return Array.from(keywords).filter(kw => kw && kw.trim() !== '');
  }, [bids]);

  const filteredBids = useMemo(() => {
    let filtered = bids;
    
    // Apply table type filter first
    if (tableType === 'active') {
      filtered = filtered.filter(bid => {
        // Check bid status if available
        if ((bid as any).bidStatus) {
          // 'Active' status doesn't exist, only New, Extended, Expired are valid
          // Only exclude expired if status filter is not 'Expired'
          if (statusFilter !== 'Expired') {
            return (bid as any).bidStatus !== 'Expired';
          }
          // If status filter is 'Expired', include expired bids
          return true;
        }
        // If no bid status, check if it's not expired based on end date
        try {
          if ('bidEndDateTime' in bid && bid.bidEndDateTime && bid.bidEndDateTime !== 'N/A') {
            const endDateStr = bid.bidEndDateTime.split(' ')[0]; // Get just the date part
            if (endDateStr && endDateStr !== 'N/A') {
              const endDate = new Date(endDateStr.split('-').reverse().join('-')); // Convert DD-MM-YYYY to YYYY-MM-DD
              const today = new Date();
              return endDate >= today; // Active if end date is today or in future
            }
          }
        } catch (e) {
          // If date parsing fails, include the bid
          return true;
        }
        return true; // Default to include if no date info
      });
    } else if (tableType === 'closing-soon') {
      const now = new Date();
      const threeDaysLater = new Date();
      threeDaysLater.setDate(now.getDate() + 3);
          
      filtered = filtered.filter(bid => {
        const bidStatus = (bid as any).bidStatus || 'Active';
        // Only exclude expired if status filter is not 'Expired'
        if (bidStatus === 'Expired' && statusFilter !== 'Expired') return false;
            
        // Helper function to parse GeM datetime values correctly
        const parseGemDateTime = (value: string): Date | null => {
          if (!value || value === 'N/A') return null;
    
          // Expected: DD-MM-YYYY HH:MM:SS
          const [datePart, timePart] = value.split(' ');
          if (!datePart) return null;
    
          const [day, month, year] = datePart.split('-').map(Number);
          if (!day || !month || !year) return null;
    
          let hours = 23, minutes = 59, seconds = 59;
    
          if (timePart) {
            const t = timePart.split(':').map(Number);
            hours = t[0] ?? 23;
            minutes = t[1] ?? 59;
            seconds = t[2] ?? 59;
          }
    
          return new Date(year, month - 1, day, hours, minutes, seconds);
        };
            
        const endDate = parseGemDateTime((bid as any).bidEndDateTime || '');
        if (!endDate) return false;
    
        return endDate >= now && endDate <= threeDaysLater;
      });
    } else if (tableType === 'new-bids') {
      // Filter for new bids today - only show bids created today
      const today = new Date();
      today.setHours(0, 0, 0, 0);
      // Format today's date as YYYY-MM-DD to match created_date format
      const todayYYYYMMDD = `${today.getFullYear()}-${(today.getMonth() + 1).toString().padStart(2, '0')}-${today.getDate().toString().padStart(2, '0')}`;
      
      filtered = filtered.filter(bid => {
        const createdDateRaw = (bid as any).createdDate || (bid as any).created_date || '';

        // Extract date part from created_date (YYYY-MM-DD or YYYY-MM-DDTHH:mm:ss)
        const createdDate = createdDateRaw
          .toString()
          .trim()
          .split('T')[0]
          .split(' ')[0];
        const isNewBid = createdDate === todayYYYYMMDD;
        
        // Also exclude expired bids (though 'New' bids shouldn't be expired)
        if ((bid as any).bidStatus) {
          return isNewBid && (bid as any).bidStatus !== 'Expired';
        }
        // If no bid status, check if it's not expired based on end date
        try {
          if ('bidEndDateTime' in bid && bid.bidEndDateTime && bid.bidEndDateTime !== 'N/A') {
            const endDateStr = bid.bidEndDateTime.split(' ')[0]; // Get just the date part
            if (endDateStr && endDateStr !== 'N/A') {
              const endDate = new Date(endDateStr.split('-').reverse().join('-')); // Convert DD-MM-YYYY to YYYY-MM-DD
              const today = new Date();
              return isNewBid && endDate >= today; // Active if end date is today or in future
            }
          }
        } catch (e) {
          // If date parsing fails, include the bid if it's new
          return isNewBid;
        }
        return isNewBid; // Default to include if it's new and no date info
      });
    } else if (tableType === 'relevant') {
      // Filter for relevant bids (score >= 20) AND exclude expired bids unless status filter is 'Expired'
      filtered = filtered.filter(bid => {
        // First check if bid score is >= 20
        if (bid.score < 20) return false;
        
        // Then check bid status if available
        if ((bid as any).bidStatus) {
          // Only exclude expired if status filter is not 'Expired'
          if (statusFilter !== 'Expired') {
            return (bid as any).bidStatus !== 'Expired';
          }
          // If status filter is 'Expired', include expired bids
          return true;
        }
        // If no bid status, check if it's not expired based on end date
        try {
          if ('bidEndDateTime' in bid && bid.bidEndDateTime && bid.bidEndDateTime !== 'N/A') {
            const endDateStr = bid.bidEndDateTime.split(' ')[0]; // Get just the date part
            if (endDateStr && endDateStr !== 'N/A') {
              const endDate = new Date(endDateStr.split('-').reverse().join('-')); // Convert DD-MM-YYYY to YYYY-MM-DD
              const today = new Date();
              return endDate >= today; // Active if end date is today or in future
            }
          }
        } catch (e) {
          // If date parsing fails, include the bid
          return true;
        }
        return true; // Default to include if no date info
      });
    } else if (tableType === 'extended-bids') {
      // Filter for extended bids and exclude expired bids unless status filter is 'Expired'
      filtered = filtered.filter(bid => {
        const bidStatus = (bid as any).bidStatus || (bid as any)['Bid Status'] || 'Active';
        const isExtended = bidStatus === 'Extended';
        
        // Also exclude expired bids unless status filter is 'Expired'
        if ((bid as any).bidStatus) {
          if (statusFilter !== 'Expired') {
            return isExtended && (bid as any).bidStatus !== 'Expired';
          }
          // If status filter is 'Expired', include expired bids
          return (bid as any).bidStatus === 'Expired';
        }
        // If no bid status, check if it's not expired based on end date
        try {
          if ('bidEndDateTime' in bid && bid.bidEndDateTime && bid.bidEndDateTime !== 'N/A') {
            const endDateStr = bid.bidEndDateTime.split(' ')[0]; // Get just the date part
            if (endDateStr && endDateStr !== 'N/A') {
              const endDate = new Date(endDateStr.split('-').reverse().join('-')); // Convert DD-MM-YYYY to YYYY-MM-DD
              const today = new Date();
              return isExtended && endDate >= today; // Active if end date is today or in future
            }
          }
        } catch (e) {
          // If date parsing fails, include the bid if it's extended
          return isExtended;
        }
        return isExtended; // Default to include if it's extended and no date info
      });
    } else {
      // For all other table types, exclude expired bids by default unless status filter is 'Expired'
      filtered = filtered.filter(bid => {
        // Check bid status if available
        if ((bid as any).bidStatus) {
          // Only exclude expired if status filter is not 'Expired'
          if (statusFilter !== 'Expired') {
            return (bid as any).bidStatus !== 'Expired';
          }
          // If status filter is 'Expired', include expired bids
          return true;
        }
        // If no bid status, check if it's not expired based on end date
        try {
          if ('bidEndDateTime' in bid && bid.bidEndDateTime && bid.bidEndDateTime !== 'N/A') {
            const endDateStr = bid.bidEndDateTime.split(' ')[0]; // Get just the date part
            if (endDateStr && endDateStr !== 'N/A') {
              const endDate = new Date(endDateStr.split('-').reverse().join('-')); // Convert DD-MM-YYYY to YYYY-MM-DD
              const today = new Date();
              return endDate >= today; // Active if end date is today or in future
            }
          }
        } catch (e) {
          // If date parsing fails, include the bid
          return true;
        }
        return true; // Default to include if no date info
      });
    }
    
    // Apply status filter if provided
    if (statusFilter.trim()) {
      filtered = filtered.filter(bid => {
        const bidStatus = (bid as any).bidStatus || (bid as any)['Bid Status'] || 'Active';
        return bidStatus.toLowerCase() === statusFilter.toLowerCase();
      });
    }
    
    // Apply keyword filter
    if (effectiveKeywordFilter.trim()) {
      filtered = filtered.filter(bid => 
        bid.keyword.toLowerCase().includes(effectiveKeywordFilter.toLowerCase())
      );
    }
    
    // Apply search filter
    if (effectiveSearchQuery.trim()) {
      const query = effectiveSearchQuery.toLowerCase();
      filtered = filtered.filter(
        (bid) => {
          // Check if it's an AllBid (has whyRelevant) or MasterBid
          const whyRelevant = 'whyRelevant' in bid ? bid.whyRelevant : '';
          return (
            bid.bidNo.toLowerCase().includes(query) ||
            bid.keyword.toLowerCase().includes(query) ||
            whyRelevant.toLowerCase().includes(query) ||
            ('ministryStateName' in bid && bid.ministryStateName.toLowerCase().includes(query)) ||
            ('departmentName' in bid && bid.departmentName.toLowerCase().includes(query)) ||
            ('itemCategory' in bid && bid.itemCategory.toLowerCase().includes(query)) ||
            ('organisationName' in bid && bid.organisationName.toLowerCase().includes(query)) ||
            ('officeName' in bid && bid.officeName.toLowerCase().includes(query)) ||
            ('endDate' in bid && bid.endDate.toLowerCase().includes(query))
          );
        }
      );
    }
    
    return filtered;
  }, [bids, effectiveSearchQuery, effectiveKeywordFilter, statusFilter, tableType]);

  // Sort bids based on table type
  const sortedFilteredBids = useMemo(() => {
    if (tableType === 'extended-bids') {
      // Sort extended bids by highest score first
      return [...filteredBids].sort((a, b) => (b.score || 0) - (a.score || 0));
    }
    return filteredBids;
  }, [filteredBids, tableType]);
  
  const totalPages = Math.ceil(sortedFilteredBids.length / ITEMS_PER_PAGE);
  const paginatedBids = sortedFilteredBids.slice(
    (currentPage - 1) * ITEMS_PER_PAGE,
    currentPage * ITEMS_PER_PAGE
  );

  const handlePageChange = (page: number) => {
    setCurrentPage(Math.max(1, Math.min(page, totalPages)));
  };

  useEffect(() => {
    const loadFavoriteIds = async () => {
      try {
        const token = localStorage.getItem('token');
        const response = await fetch(getFullApiUrl('favorites/ids'), {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok) return;
        const payload = await response.json();
        const rows = Array.isArray(payload?.data) ? payload.data : [];
        const bidNos = new Set<string>(rows.map((r: any) => String(r.bid_no || '')).filter(Boolean));
        setFavoriteBidNos(bidNos);
      } catch (_e) {
        // no-op to avoid breaking table rendering
      }
    };

    loadFavoriteIds();
  }, []);

  const toggleFavorite = async (bidNo: string) => {
    const normalizedBidNo = String(bidNo || '').trim();
    if (!normalizedBidNo) return;

    const isFavorite = favoriteBidNos.has(normalizedBidNo);
    const method = isFavorite ? 'DELETE' : 'POST';
    const token = localStorage.getItem('token');

    try {
      const response = await fetch(
        getFullApiUrl(`favorites/by-bid-no/${encodeURIComponent(normalizedBidNo)}`),
        {
          method,
          headers: { Authorization: `Bearer ${token}` },
        }
      );

      if (!response.ok) return;

      setFavoriteBidNos((prev) => {
        const next = new Set(prev);
        if (isFavorite) {
          next.delete(normalizedBidNo);
        } else {
          next.add(normalizedBidNo);
        }
        return next;
      });
    } catch (_e) {
      // no-op
    }
  };

  const totalRecords =
    tableType === 'relevant' ? (stats?.relevantBids ?? sortedFilteredBids.length) :
    tableType === 'all' ? sortedFilteredBids.length :
    tableType === 'closing-soon' ? (stats?.closingSoon ?? sortedFilteredBids.length) :
    tableType === 'extended-bids' ? (stats?.extendedBids ?? sortedFilteredBids.length) :
    tableType === 'new-bids' ? (stats?.newBidsToday ?? sortedFilteredBids.length) :
    sortedFilteredBids.length;

  return (
    <div className="animate-fade-in space-y-5">
      {/* Premium Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-border transition-theme">
        <div className="space-y-1">
          <h1 className="text-2xl font-bold text-foreground tracking-tight">{title}</h1>
          <p className="text-sm text-muted-foreground">{subtitle}</p>
        </div>
        <div className="flex flex-col items-start sm:items-end">
          <div className="text-2xl font-bold text-primary">
            {totalRecords.toLocaleString()}
          </div>
          <div className="text-xs text-muted-foreground mt-0.5">Total Records</div>
        </div>
      </div>

      {/* Premium Filter Bar */}
      <div className="bg-card rounded-lg border border-border p-4 shadow-sm transition-theme">
        <div className="flex flex-col lg:flex-row gap-3">
          <div className="relative flex-1 min-w-0">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <input
              type="text"
              placeholder="Search by Bid No, Keyword, Ministry, Department, Item..."
              value={effectiveSearchQuery}
              onChange={(e) => {
                if (!propSearchQuery) {
                  setSearchQuery(e.target.value);
                }
                setCurrentPage(1);
              }}
              className="w-full pl-10 pr-4 py-2.5 text-sm border border-input bg-card text-foreground placeholder-muted-foreground rounded-lg focus:outline-none focus:ring-2 focus:ring-ring focus:border-ring transition-all duration-200 ease-out transition-theme"
            />
          </div>

          <div className="min-w-0">
            <select
              value={effectiveKeywordFilter}
              onChange={(e) => {
                if (!propKeywordFilter) {
                  setKeywordFilter(e.target.value);
                }
                setCurrentPage(1);
              }}
              className="w-full lg:w-40 text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
            >
              <option value="">All Keywords</option>
              {uniqueKeywords.map((keyword, index) => (
                <option key={index} value={keyword}>{keyword}</option>
              ))}
            </select>
          </div>

          <div className="min-w-0">
            <select
              value={statusFilter}
              onChange={(e) => {
                onStatusFilterChange?.(e.target.value);
                setCurrentPage(1);
              }}
              className="w-full lg:w-40 text-sm border border-input rounded-md px-3 py-2 bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent transition-all duration-200 ease-out transition-theme"
            >
              <option value="">All Bid Status</option>
              <option value="New">New</option>
              <option value="Extended">Extended</option>
              <option value="Expired">Expired</option>
            </select>
          </div>
        </div>
      </div>

      {/* Table - Responsive */}
      <div className="bg-card rounded-lg border border-border shadow-sm transition-theme overflow-hidden">
        <div className="overflow-x-auto md:overflow-y-auto md:max-h-[calc(100vh-220px)]">
          <table className="w-full min-w-full">
            <thead className="hidden md:table-header-group bg-muted sticky top-0 z-10 transition-theme">
              <tr>
                <th className="w-40 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">Bid No</th>
                {tableType === 'relevant' && <th className="w-20 px-3 py-3 text-center text-xs font-medium text-muted-foreground uppercase tracking-wider">Score</th>}
                <th className="w-32 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">Start Date/Time</th>
                <th className="w-32 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">End Date/Time</th>
                <th className="w-20 px-3 py-3 text-center text-xs font-medium text-muted-foreground uppercase tracking-wider">Quantity</th>
                <th className="min-w-48 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">Item Category</th>
                <th className="min-w-48 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">Ministry</th>
                <th className="min-w-48 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">Department</th>
                <th className="w-24 px-3 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">Document</th>
                <th className="w-20 px-3 py-3 text-center text-xs font-medium text-muted-foreground uppercase tracking-wider">Favorite</th>
              </tr>
            </thead>
            <tbody>
              {paginatedBids.map((bid, index) => (
                <React.Fragment key={`${bid.bidNo}-${index}`}>
                  {/* Desktop row */}
                  <tr className={`hidden md:table-row border-b border-border hover:bg-accent/50 transition-colors transition-theme ${((bid as any).bidStatus === 'Expired' || !bid.bidStatus) ? 'opacity-50 pointer-events-none' : 'cursor-pointer'}`}>
                    <td className="px-3 py-4 font-mono text-xs whitespace-normal break-words align-top">
                      {bid.bidNo}
                      <div className="mt-1 flex flex-wrap gap-1">
                        <span className="inline-flex items-center px-2 py-1 text-xs rounded-full bg-primary/10 text-primary font-medium">
                          {bid.keyword}
                        </span>
                        {(bid as any).bidStatus && (
                          <span className={`inline-flex items-center px-2 py-1 text-xs rounded-full font-medium ${
                            (bid as any).bidStatus === 'Expired' ? 'bg-destructive text-destructive-foreground' :
                            (bid as any).bidStatus === 'Extended' ? 'bg-warning text-warning-foreground' :
                            (bid as any).bidStatus === 'New' ? 'bg-primary/10 text-primary' :
                            'bg-muted text-muted-foreground'
                          }`}>
                            {(bid as any).bidStatus}
                          </span>
                        )}
                        {/* Urgency badge for closing soon */}
                        {tableType === 'closing-soon' && (
                          <span className="inline-flex items-center px-2 py-1 text-xs rounded-full font-medium bg-destructive text-destructive-foreground">
                            🔥 Closing Soon
                          </span>
                        )}
                        {/* Eligibility badge */}
                        {'eligibleSellerTypes' in bid && (
                          <span className={`inline-flex items-center px-2 py-1 text-xs rounded-full font-medium ${
                            (bid as any).eligibleSellerTypes?.toLowerCase().includes('you') || 
                            (bid as any).eligibleSellerTypes?.toLowerCase().includes('trader') || 
                            (bid as any).eligibleSellerTypes?.toLowerCase().includes('manufacturer') || 
                            (bid as any).eligibleSellerTypes?.toLowerCase().includes('service provider')
                              ? 'bg-success text-success-foreground' : 'bg-destructive text-destructive-foreground'
                          }`}>
                            {(bid as any).eligibleSellerTypes?.toLowerCase().includes('you') || 
                             (bid as any).eligibleSellerTypes?.toLowerCase().includes('trader') || 
                             (bid as any).eligibleSellerTypes?.toLowerCase().includes('manufacturer') || 
                             (bid as any).eligibleSellerTypes?.toLowerCase().includes('service provider')
                              ? 'Eligible' : 'Not Eligible'}
                          </span>
                        )}
                      </div>
                    </td>
                    {tableType === 'relevant' && (
                      <td className="px-3 py-4 text-center align-top">
                        <span className={`inline-flex items-center justify-center w-8 h-8 rounded-full text-xs font-bold ${
                          bid.score >= 20 ? 'bg-success/10 text-success' : 'bg-muted text-muted-foreground'
                        }`}>
                          {bid.score}
                        </span>
                      </td>
                    )}
                    <td className="px-3 py-4 text-sm align-top">
                      {'bidStartDate' in bid ? bid.bidStartDate : 'N/A'}
                    </td>
                    <td className="px-3 py-4 text-sm align-top">
                      {bid.endDate}
                    </td>
                    <td className="px-3 py-4 text-sm text-center align-top">
                      {'totalQuantity' in bid ? bid.totalQuantity : 'N/A'}
                    </td>
                    <td className="px-3 py-4 text-sm whitespace-normal break-words align-top">
                      {'itemCategory' in bid ? bid.itemCategory : 'N/A'}
                    </td>
                    <td className="px-3 py-4 text-sm whitespace-normal break-words align-top">
                      {'ministryStateName' in bid ? bid.ministryStateName : 'N/A'}
                    </td>
                    <td className="px-3 py-4 text-sm whitespace-normal break-words align-top">
                      {'departmentName' in bid ? bid.departmentName : 'N/A'}
                    </td>
                    <td className="px-3 py-4 align-top">
                      {bid.documentLink && (
                        <a
                          href={bid.documentLink}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-primary hover:underline text-sm font-medium"
                        >
                          View →
                        </a>
                      )}
                    </td>
                    <td className="px-3 py-4 text-center align-top">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          toggleFavorite(bid.bidNo);
                        }}
                        className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-border hover:bg-accent"
                        aria-label={favoriteBidNos.has(bid.bidNo) ? 'Remove from favorites' : 'Add to favorites'}
                      >
                        <Star
                          className={`h-4 w-4 ${favoriteBidNos.has(bid.bidNo) ? 'fill-yellow-400 text-yellow-500' : 'text-muted-foreground'}`}
                        />
                      </button>
                    </td>
                  </tr>
                  
                  
                  {/* Mobile card view */}
                  <tr className={`md:hidden border-b border-border ${((bid as any).bidStatus === 'Expired' || !bid.bidStatus) ? 'opacity-50 pointer-events-none' : ''}`}>
                    <td colSpan={10} className="p-3">
                      <div className="border rounded-lg p-3 sm:p-4 mb-2 sm:mb-3">
                        <div className="flex justify-between items-start mb-2">
                          <div>
                            <div className="font-bold text-base">{bid.bidNo}</div>
                            <div className="text-xs text-muted-foreground">{bid.keyword}</div>
                          </div>
                          <button
                            type="button"
                            onClick={() => toggleFavorite(bid.bidNo)}
                            className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-border hover:bg-accent"
                            aria-label={favoriteBidNos.has(bid.bidNo) ? 'Remove from favorites' : 'Add to favorites'}
                          >
                            <Star
                              className={`h-4 w-4 ${favoriteBidNos.has(bid.bidNo) ? 'fill-yellow-400 text-yellow-500' : 'text-muted-foreground'}`}
                            />
                          </button>
                        </div>
                        
                        <div className="text-sm mb-2">
                          <div className="font-medium truncate">{('itemCategory' in bid ? bid.itemCategory : 'N/A')}</div>
                          <div className="text-muted-foreground text-xs">{('ministryStateName' in bid ? bid.ministryStateName : 'N/A')}</div>
                        </div>
                        
                        <div className="flex flex-wrap gap-2 mb-3">
                          {(bid as any).bidStatus && (
                            <span className={`inline-flex items-center px-2 py-1 text-xs rounded-full font-medium ${
                              (bid as any).bidStatus === 'Expired' ? 'bg-destructive text-destructive-foreground' :
                              (bid as any).bidStatus === 'Extended' ? 'bg-warning text-warning-foreground' :
                              (bid as any).bidStatus === 'New' ? 'bg-primary/10 text-primary' :
                              'bg-muted text-muted-foreground'
                            }`}>
                              {(bid as any).bidStatus}
                            </span>
                          )}
                          {tableType === 'relevant' && (
                            <span className={`inline-flex items-center justify-center w-8 h-8 rounded-full text-xs font-bold ${
                              bid.score >= 20 ? 'bg-success/10 text-success' : 'bg-muted text-muted-foreground'
                            }`}>
                              {bid.score}
                            </span>
                          )}
                        </div>
                        
                        <div className="flex flex-wrap gap-2">
                          {'departmentName' in bid && (
                            <span className="text-xs bg-secondary text-secondary-foreground px-2 py-1 rounded">
                              {bid.departmentName}
                            </span>
                          )}
                          {bid.documentLink && (
                            <a
                              href={bid.documentLink}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-primary hover:underline text-xs font-medium"
                            >
                              View Doc
                            </a>
                          )}
                        </div>
                      </div>
                    </td>
                  </tr>
                </React.Fragment>
              ))}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex flex-col md:flex-row items-center justify-between px-3 sm:px-4 md:px-6 py-4 border-t border-border gap-4">
            <MutedText className="text-center md:text-left">
              Showing {(currentPage - 1) * ITEMS_PER_PAGE + 1} to{' '}
              {Math.min(currentPage * ITEMS_PER_PAGE, filteredBids.length)} of{' '}
              {totalRecords.toLocaleString()} results
            </MutedText>
            <div className="flex items-center gap-2 w-full md:w-auto justify-center md:justify-end">
              <button
                onClick={() => handlePageChange(currentPage - 1)}
                disabled={currentPage === 1}
                className="p-2 rounded-lg border hover:bg-accent disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <div className="flex items-center gap-1 overflow-x-auto max-w-full pb-1">
                {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
                  let pageNum: number;
                  if (totalPages <= 5) {
                    pageNum = i + 1;
                  } else if (currentPage <= 3) {
                    pageNum = i + 1;
                  } else if (currentPage >= totalPages - 2) {
                    pageNum = totalPages - 4 + i;
                  } else {
                    pageNum = currentPage - 2 + i;
                  }
                  return (
                    <button
                      key={pageNum}
                      onClick={() => handlePageChange(pageNum)}
                      className={`w-8 h-8 rounded-lg text-sm font-medium transition-colors ${
                        currentPage === pageNum
                          ? 'bg-primary text-primary-foreground'
                          : 'hover:bg-accent'
                      }`}
                    >
                      {pageNum}
                    </button>
                  );
                })}
              </div>
              <button
                onClick={() => handlePageChange(currentPage + 1)}
                disabled={currentPage === totalPages}
                className="p-2 rounded-lg border hover:bg-accent disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
