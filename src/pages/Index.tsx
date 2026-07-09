import React, { useState, useCallback, useMemo } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { DashboardView } from '@/components/dashboard/DashboardView';
import { BidsTable } from '@/components/dashboard/BidsTable';
import { MasterDataTable } from '@/components/dashboard/MasterDataTable';
import { ScanPage } from '@/components/dashboard/ScanPage';
import SingleBidSearch from '@/components/dashboard/SingleBidSearch';
import ProfilePage from './ProfilePage';
import { LoadingState, ErrorState } from '@/components/dashboard/LoadingState';
import { AboutPage } from '@/components/dashboard/AboutPage';
import { useApiData } from '@/hooks/useApiData';
import type { TabType, AllBid, MasterBid } from '@/types/bid';

const Index = ({ initialTab }: { initialTab?: TabType | 'about' | 'active-bids' | 'keyword-finder' | 'single-bid-search' | 'profile' } = {}) => {
  const navigate = useNavigate();
  const location = useLocation();
  const [refreshKey, setRefreshKey] = useState(0);
  // Get user ID from authentication token stored in localStorage
  const token = localStorage.getItem('token');
  const userId = token && token !== 'demo_token' ? parseInt(token, 10) : 1;
  
  // Determine active tab from URL
  const getActiveTabFromUrl = (): TabType | 'about' | 'active-bids' | 'keyword-finder' | 'single-bid-search' | 'profile' | 'scanning' | 'keywords' => {
    const path = location.pathname;
    if (path.includes('/my-bids') && !path.includes('/all-bids')) return 'dashboard'; // Show default view for /my-bids
    if (path.includes('/my-bids') && path.includes('/all-bids')) return 'all-bids'; // Special case if /my-bids/all-bids
    if (path.includes('/recommended')) return 'relevant-bids';
    if (path.includes('/new-today')) return 'new-bids';
    if (path.includes('/extended')) return 'extended-bids';
    if (path.includes('/analytics')) return 'master-data';
    if (path.includes('/scanning')) return 'scanning';
    if (path.includes('/dashboard/all-bids')) return 'all-bids';
    if (path.includes('/all-bids')) return 'all-bids';
    if (path.includes('/relevant-bids')) return 'relevant-bids';
    if (path.includes('/extended-bids')) return 'extended-bids';
    if (path.includes('/closing-soon')) return 'closing-soon';
    if (path.includes('/master-data')) return 'master-data';
    if (path.includes('/about')) return 'about';
    if (path.includes('/profile')) return 'profile';
    if (path.includes('/keywords')) return 'keywords';
    return 'dashboard';
  };
  
  const [activeTab, setActiveTab] = useState<TabType | 'about' | 'active-bids' | 'keyword-finder' | 'single-bid-search' | 'profile' | 'scanning' | 'keywords'>(initialTab || getActiveTabFromUrl());
  
  // Update active tab when URL changes
  React.useEffect(() => {
    const newTab = getActiveTabFromUrl();
    if (newTab !== activeTab) {
      setActiveTab(newTab);
    }
  }, [location.pathname]);
  
  const { allBids, relevantBids, masterData, masterDataCount, stats, loading, error } = useApiData(userId, refreshKey);

  const [dashboardBoqActive, setDashboardBoqActive] = useState(true); // Default to true for dashboard BOQ Active filter

  const [expandedBidFromDashboard, setExpandedBidFromDashboard] = useState<string | undefined>(undefined);
  const [allBidsStatusFilter, setAllBidsStatusFilter] = useState('');
  const [relevantBidsStatusFilter, setRelevantBidsStatusFilter] = useState('');
  const [newBidsStatusFilter, setNewBidsStatusFilter] = useState('');
  const [extendedBidsStatusFilter, setExtendedBidsStatusFilter] = useState('');
  const [closingSoonStatusFilter, setClosingSoonStatusFilter] = useState('');
  const [masterDataStatusFilter, setMasterDataStatusFilter] = useState('');

  React.useEffect(() => {
    const queryBid = new URLSearchParams(location.search).get('bid');
    const stateBid = (location.state as { bidNo?: string } | null)?.bidNo;
    const targetBid = queryBid || stateBid;
    if (targetBid) {
      setExpandedBidFromDashboard(targetBid);
      if (location.pathname.includes('/analytics')) {
        setActiveTab('master-data');
      }
    }
  }, [location.pathname, location.search, location.state]);

  // Filter and sort bids based on BOQ Active setting for dashboard
  const dashboardFilteredBids = useMemo(() => {
    let bidsToUse;
    
    if (dashboardBoqActive) {
      // When BOQ Active is checked, use masterData to get bids with BOQ Title filled
      // This matches the logic in MasterDataTable
      bidsToUse = masterData.filter(bid => {
        // Filter for bids where BOQ Detail Document has a URL (indicating it's a BOQ bid)
        const boqDetailDocument = bid.boqDetailDocument || '';
        // Also ensure the bid is not expired
        const bidStatus = (bid as any).bidStatus || '';
        return boqDetailDocument && boqDetailDocument !== 'N/A' && boqDetailDocument.trim() !== '' && boqDetailDocument !== null && boqDetailDocument.toLowerCase() !== 'nan' && bidStatus.toLowerCase() !== 'expired';
      });
    } else {
      // When BOQ Active is unchecked, use masterData but filter for non-BOQ bids and non-expired
      bidsToUse = masterData.filter(bid => {
        // Filter for bids where BOQ Detail Document does not have a URL
        const boqDetailDocument = bid.boqDetailDocument || '';
        // Check if the bid is NOT a BOQ bid (opposite of the BOQ Active condition)
        const isNotBoq = !(boqDetailDocument && boqDetailDocument !== 'N/A' && boqDetailDocument.trim() !== '' && boqDetailDocument !== null && boqDetailDocument.toLowerCase() !== 'nan');
        // Also ensure the bid is not expired
        const bidStatus = (bid as any).bidStatus || '';
        return isNotBoq && bidStatus.toLowerCase() !== 'expired';
      });
    }
    
    // Sort by score in descending order (highest score first)
    return [...bidsToUse].sort((a, b) => (b.score || 0) - (a.score || 0));
  }, [relevantBids, masterData, dashboardBoqActive]);

  const handleBidClick = (bidNo: string) => {
    // Set the bid to expand and switch to master-data tab
    setExpandedBidFromDashboard(bidNo);
    setActiveTab('master-data');
  };

  const handleScanComplete = useCallback(() => {
    // Trigger data refresh after scan completes
    setRefreshKey(prev => prev + 1);
  }, []);

  const handleNavigateToTab = useCallback((tab: 'all-bids' | 'relevant-bids' | 'new-bids' | 'extended-bids' | 'active-bids' | 'closing-soon' | 'master-data' | 'recommended' | 'new-today' | 'analytics' | 'my-bids' | 'extended' | 'search' | 'keywords' | 'settings' | 'scanning', options?: { boqActive?: boolean }) => {
    // Map the tab types to the actual tab values
    let urlPath: string;
    
    switch (tab) {
      case 'all-bids':
        urlPath = '/all-bids';
        break;
      case 'my-bids':
        urlPath = '/my-bids';
        break;
      case 'relevant-bids':
      case 'recommended':
        urlPath = '/recommended';
        break;
      case 'new-bids':
      case 'new-today':
        urlPath = '/new-today';
        break;
      case 'extended-bids':
      case 'extended':
        urlPath = '/extended';
        break;
      case 'active-bids':
      case 'master-data':
      case 'analytics':
        urlPath = '/analytics';
        // Set BOQ Active state based on the source of navigation
        if (options?.boqActive !== undefined) {
          setDashboardBoqActive(options.boqActive);
        }
        break;
      case 'closing-soon':
        urlPath = '/closing-soon';
        break;
      case 'search':
        // For search, navigate to the search route
        navigate('/search');
        return;
      case 'keywords':
        // For keywords, navigate to the keywords route
        navigate('/keywords');
        return;
      case 'settings':
        // For settings, navigate to the settings route
        navigate('/settings');
        return;
      case 'scanning':
        // For scanning, navigate to the scanning route
        navigate('/scanning');
        return;
      default:
        urlPath = '/dashboard';
    }
    
    // Navigate to the URL
    navigate(urlPath);
  }, [navigate]);

  const renderContent = () => {
    if (activeTab === 'scan' || activeTab === 'scanning') {
      return <ScanPage onScanComplete={handleScanComplete} />;
    }
    
    if (activeTab === 'keyword-finder' || activeTab === 'keywords') {
      // Import dynamically to avoid circular dependencies
      const KeywordFinder = React.lazy(() => import('./KeywordFinder'));
      return (
        <React.Suspense fallback={<LoadingState />}> 
          <KeywordFinder />
        </React.Suspense>
      );
    }
    
    if (activeTab === 'single-bid-search') {
      return <SingleBidSearch />;
    }
    
    if (activeTab === 'profile') {
      return <ProfilePage />;
    }

    if (loading) return <LoadingState />;
    if (error) return <ErrorState message={error} />;

    // Handle activeTab as a union that includes 'active-bids' for navigation purposes
    switch (activeTab) {
      case 'my-bids':
        // Show default view for my-bids - just show a message
        return (
          <div className="p-8 text-center">
            <h2 className="text-2xl font-bold text-foreground mb-2">My Bids Menu</h2>
            <p className="text-muted-foreground">Select a submenu option to view specific bid data</p>
          </div>
        );
      case 'dashboard':
        return (
          <DashboardView 
            stats={stats}
            recentBids={dashboardFilteredBids}
            onBidClick={handleBidClick}
            onNavigateToTab={handleNavigateToTab}
            dashboardBoqActive={dashboardBoqActive}
          />
        );
      case 'all-bids':
        return (
          <BidsTable
            title="All Bids"
            subtitle="Complete list of all scraped bid opportunities"
            bids={allBids}
            tableType="all"
            statusFilter={allBidsStatusFilter}
            onStatusFilterChange={setAllBidsStatusFilter}
          />
        );
      case 'relevant-bids':
        return (
          <BidsTable
            title="Relevant Bids"
            subtitle="High-score bids matching your keywords (Score ≥ 20)"
            bids={relevantBids}
            tableType="relevant"
            statusFilter={relevantBidsStatusFilter}
            onStatusFilterChange={setRelevantBidsStatusFilter}
          />
        );
      case 'new-bids':
        // Filter master data for new bids today - only show bids with 'New' status
        const today = new Date();
        today.setHours(0, 0, 0, 0);
        const todayDDMMYYYY = `${today.getDate().toString().padStart(2, '0')}-${(today.getMonth() + 1).toString().padStart(2, '0')}-${today.getFullYear()}`;
        
        const newBidsToday = masterData.filter((bid: any) => {
          const lastSeenDate = bid.lastSeenDate || '';
          const bidStatus = bid.bidStatus || 'Active';
          // Check if the last seen date matches today's date AND bid status is 'New'
          return lastSeenDate.toString().trim() === todayDDMMYYYY && bidStatus === 'New';
        });
        return (
          <BidsTable
            title="New Bids Today"
            subtitle="New bids posted today"
            bids={newBidsToday}
            tableType="new-bids"
            statusFilter={newBidsStatusFilter}
            onStatusFilterChange={setNewBidsStatusFilter}
          />
        );
      case 'extended-bids':
        // Filter master data for extended bids
        const extendedBids = masterData.filter((bid: any) => {
          const bidStatus = bid.bidStatus || bid['Bid Status'] || 'Active';
          return bidStatus === 'Extended';
        });
        return (
          <BidsTable
            title="Extended Bids"
            subtitle="Bids with extended status, sorted by highest scores"
            bids={extendedBids}
            tableType="extended-bids"
            statusFilter={extendedBidsStatusFilter}
            onStatusFilterChange={setExtendedBidsStatusFilter}
          />
        );
      case 'active-bids':
        // This case should not be reached as 'active-bids' is mapped to 'master-data' in handleNavigateToTab
        // Fall through to master-data
      case 'master-data':
        return <MasterDataTable data={masterData} liveTotalCount={masterDataCount} expandedBidNo={expandedBidFromDashboard} initialBoqActive={dashboardBoqActive} statusFilter={masterDataStatusFilter} onStatusFilterChange={setMasterDataStatusFilter} />;
      case 'closing-soon':
        // Filter master data for bids closing soon (within 3 days)
        const closingSoonDate = new Date();
        const closingSoonThreeDaysFromNow = new Date(closingSoonDate);
        closingSoonThreeDaysFromNow.setDate(closingSoonDate.getDate() + 3);
        
        const closingSoonBids = masterData.filter((bid: any) => {
          const bidStatus = bid.bidStatus || 'Active';
          if (bidStatus === 'Expired') return false;
          
          // Apply status filter if one is selected
          if (closingSoonStatusFilter && bidStatus.toLowerCase() !== closingSoonStatusFilter.toLowerCase()) {
            return false;
          }
          
          const endDateTimeStr = bid.bidEndDateTime || '';
          if (!endDateTimeStr || endDateTimeStr === 'N/A') return false;
          
          try {
            // Parse the end date - could be in DD-MM-YYYY or DD-MM-YYYY HH:MM:SS format
            let endDateObj;
            if (endDateTimeStr.includes(' ')) {
              // If it has time, parse as datetime
              const [datePart, timePart] = endDateTimeStr.split(' ');
              const [day, month, year] = datePart.split('-').map(Number);
              if (timePart) {
                const [hours, minutes, seconds] = timePart.split(':').map(Number);
                endDateObj = new Date(year, month - 1, day, hours, minutes, seconds);
              } else {
                endDateObj = new Date(year, month - 1, day);
              }
            } else {
              // If it's just a date
              const [day, month, year] = endDateTimeStr.split('-').map(Number);
              endDateObj = new Date(year, month - 1, day, 23, 59, 59); // End of the day
            }
            
            return endDateObj >= closingSoonDate && endDateObj <= closingSoonThreeDaysFromNow;
          } catch {
            return false;
          }
        });
        
        return (
          <BidsTable
            title="Closing Soon"
            subtitle="Bid opportunities closing within 3 days"
            bids={closingSoonBids}
            tableType="closing-soon"
            statusFilter={closingSoonStatusFilter}
            onStatusFilterChange={setClosingSoonStatusFilter}
          />
        );
      case 'about':
        return <AboutPage />;
      default:
        return <DashboardView 
          stats={stats} 
          recentBids={dashboardFilteredBids.slice(0, 10)} 
          onBidClick={handleBidClick}
          onNavigateToTab={handleNavigateToTab}
          dashboardBoqActive={dashboardBoqActive}
        />;
    }
  };

  return renderContent();
};

export default Index;
