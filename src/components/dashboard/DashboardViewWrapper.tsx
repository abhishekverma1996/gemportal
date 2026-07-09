/*
 * Dashboard View Wrapper
 * Provides default export for routing
 */

import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DashboardView } from './DashboardView';
import OptimizedDashboard from './OptimizedDashboard';
import { MasterDataTable } from './MasterDataTable';
import { BidsTable } from './BidsTable';
import { ScanPage } from './ScanPage';
import { AllBid, MasterBid, BidStats } from '@/types/bid';
import { useApiData } from '@/hooks/useApiData';

interface DashboardViewWrapperProps {
  activeTab?: 'dashboard' | 'scan' | 'scanning' | 'all-bids' | 'my-bids' | 'relevant-bids' | 'recommended' | 'new-bids' | 'new-today' | 'extended-bids' | 'extended' | 'closing-soon' | 'master-data' | 'analytics' | 'about' | 'search' | 'keywords' | 'settings';
  [key: string]: any;
}

// Create a wrapper component with default export
const DashboardViewWrapper = ({ activeTab = 'dashboard', ...props }: DashboardViewWrapperProps) => {
  const navigate = useNavigate();
  // Get user ID from authentication token stored in localStorage
  const token = localStorage.getItem('token');
  const userId = token && token !== 'demo_token' ? parseInt(token, 10) : 1;
  
  // Use the API data hook to fetch data
  const { allBids, relevantBids, masterData, stats, loading, error } = useApiData(userId);

  // State for status filters (similar to Index.tsx)
  const [allBidsStatusFilter, setAllBidsStatusFilter] = useState('');
  const [relevantBidsStatusFilter, setRelevantBidsStatusFilter] = useState('');
  const [newBidsStatusFilter, setNewBidsStatusFilter] = useState('');
  const [extendedBidsStatusFilter, setExtendedBidsStatusFilter] = useState('');
  const [closingSoonStatusFilter, setClosingSoonStatusFilter] = useState('');
  
  // State for BOQ Active filter on dashboard
  const [dashboardBoqActive, setDashboardBoqActive] = useState(true);

  // Render different content based on the active tab
  switch(activeTab) {
    case 'master-data':
    case 'analytics':
      return <MasterDataTable data={masterData} stats={stats} />;
    case 'all-bids':
      return <BidsTable 
        title="All Bids"
        subtitle="Complete list of all scraped bid opportunities"
        bids={allBids}
        stats={stats}
        tableType="all"
        statusFilter={allBidsStatusFilter}
        onStatusFilterChange={setAllBidsStatusFilter}
      />;
    case 'my-bids':
      // Don't render any specific content for 'my-bids', just show a message or default view
      return (
        <div className="p-8 text-center">
          <h2 className="text-2xl font-bold text-foreground mb-2">My Bids Menu</h2>
          <p className="text-muted-foreground">Select a submenu option to view specific bid data</p>
        </div>
      );
    case 'relevant-bids':
    case 'recommended':
      return <BidsTable 
        title="Relevant Bids"
        subtitle="High-score bids matching your keywords (Score ≥ 20)"
        bids={relevantBids}
        stats={stats}
        tableType="relevant"
        statusFilter={relevantBidsStatusFilter}
        onStatusFilterChange={setRelevantBidsStatusFilter}
      />;
    case 'new-bids':
    case 'new-today':
      // Filter master data for bids created today (any status)
      const newBidsTodayDate = new Date();
      const todayYMD = `${newBidsTodayDate.getFullYear()}-${String(newBidsTodayDate.getMonth() + 1).padStart(2, '0')}-${String(newBidsTodayDate.getDate()).padStart(2, '0')}`;

      const normalizeToYMD = (value: string): string | null => {
        const raw = String(value || '').trim();
        if (!raw || raw === 'N/A') return null;

        // YYYY-MM-DD or YYYY-MM-DD HH:MM:SS
        if (/^\d{4}-\d{2}-\d{2}/.test(raw)) {
          return raw.slice(0, 10);
        }

        // DD-MM-YYYY
        if (/^\d{2}-\d{2}-\d{4}/.test(raw)) {
          const [dd, mm, yyyy] = raw.split('-');
          return `${yyyy}-${mm}-${dd}`;
        }

        const parsed = new Date(raw);
        if (Number.isNaN(parsed.getTime())) return null;
        return `${parsed.getFullYear()}-${String(parsed.getMonth() + 1).padStart(2, '0')}-${String(parsed.getDate()).padStart(2, '0')}`;
      };
      
      const newBidsToday = masterData.filter((bid: any) => {
        const bidStatus = bid.bidStatus || 'Active';
        // Apply status filter if one is selected
        if (newBidsStatusFilter && bidStatus.toLowerCase() !== newBidsStatusFilter.toLowerCase()) {
          return false;
        }
        const createdDateRaw =
          bid.createdDate ||
          bid.created_date ||
          bid.created_at ||
          bid.createdAt ||
          '';
        const createdYMD = normalizeToYMD(createdDateRaw) || normalizeToYMD(bid.lastSeenDate || '');
        // Check if created date matches today's date (any status)
        return createdYMD === todayYMD;
      });
      
      return <BidsTable 
        title="New Bids Today"
        subtitle="New bids posted today"
        bids={newBidsToday}
        stats={stats}
        tableType="new-bids"
        statusFilter={newBidsStatusFilter}
        onStatusFilterChange={setNewBidsStatusFilter}
      />;
    case 'extended-bids':
    case 'extended':
      // Filter master data for extended bids
      const extendedBids = masterData.filter((bid: any) => {
        const bidStatus = bid.bidStatus || bid['Bid Status'] || 'Active';
        // Apply status filter if one is selected
        if (extendedBidsStatusFilter && bidStatus.toLowerCase() !== extendedBidsStatusFilter.toLowerCase()) {
          return false;
        }
        return bidStatus === 'Extended';
      });
      
      return <BidsTable 
        title="Extended Bids"
        subtitle="Bids with extended status, sorted by highest scores"
        bids={extendedBids}
        stats={stats}
        tableType="extended-bids"
        statusFilter={extendedBidsStatusFilter}
        onStatusFilterChange={setExtendedBidsStatusFilter}
      />;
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
      
      return <BidsTable 
        title="Closing Soon"
        subtitle="Bid opportunities closing within 3 days"
        bids={closingSoonBids}
        stats={stats}
        tableType="closing-soon"
        statusFilter={closingSoonStatusFilter}
        onStatusFilterChange={setClosingSoonStatusFilter}
      />;
    case 'search':
      // Search page will be handled by MainLayout
      return <div>Search functionality will be handled by main layout</div>;
    case 'keywords':
      // Keywords page will be handled by MainLayout
      return <div>Keywords functionality will be handled by main layout</div>;
    case 'settings':
      // Settings page will be handled by MainLayout
      return <div>Settings functionality will be handled by main layout</div>;
    case 'scanning':
      // Render scan page directly
      return <ScanPage onScanComplete={() => {}} />;
    case 'dashboard':
    default:
      // Filter bids for dashboard - highest scoring relevant bids
      let dashboardFilteredBids = relevantBids
        .filter(bid => {
          const bidStatus = (bid as any).bidStatus || '';
          return bidStatus.toLowerCase() !== 'expired';
        });
      
      // Apply BOQ Active filter
      if (dashboardBoqActive) {
        // Show only BOQ bids (bids where BOQ Detail Document has a URL)
        dashboardFilteredBids = dashboardFilteredBids.filter(bid => {
          const boqDetailDocument = (bid as any).boqDetailDocument || '';
          return boqDetailDocument && 
                 boqDetailDocument !== 'N/A' && 
                 boqDetailDocument.trim() !== '' && 
                 boqDetailDocument !== null && 
                 boqDetailDocument.toLowerCase() !== 'nan';
        });
      } else {
        // Show only non-BOQ bids
        dashboardFilteredBids = dashboardFilteredBids.filter(bid => {
          const boqDetailDocument = (bid as any).boqDetailDocument || '';
          const isNotBoq = !(boqDetailDocument && 
                           boqDetailDocument !== 'N/A' && 
                           boqDetailDocument.trim() !== '' && 
                           boqDetailDocument !== null && 
                           boqDetailDocument.toLowerCase() !== 'nan');
          return isNotBoq;
        });
      }
      
      // Sort by score and take top 10
      dashboardFilteredBids = dashboardFilteredBids
        .sort((a, b) => (b.score || 0) - (a.score || 0))
        .slice(0, 10);
      
      return (
        <DashboardView 
          stats={stats}
          recentBids={dashboardFilteredBids}
          allBidsForInsights={allBids}
          onBidClick={(bidNo) => {
            navigate(`/analytics?bid=${encodeURIComponent(bidNo)}`);
          }}
          onNavigateToTab={(tab) => {
            // Navigation will be handled by updating the activeTab prop
            // Since this is a wrapper component, we need to navigate to the appropriate route
            switch(tab) {
              case 'recommended':
                navigate('/recommended');
                break;
              case 'analytics':
                navigate('/analytics');
                break;
              case 'all-bids':
                navigate('/all-bids');
                break;
              case 'relevant-bids':
                navigate('/relevant-bids');
                break;
              case 'new-bids':
                navigate('/new-bids');
                break;
              case 'new-today':
                navigate('/new-today');
                break;
              case 'extended-bids':
                navigate('/extended');
                break;
              case 'extended':
                navigate('/extended');
                break;
              case 'closing-soon':
                navigate('/closing-soon');
                break;
              case 'master-data':
                navigate('/analytics');
                break;
              case 'search':
                navigate('/search');
                break;
              case 'keywords':
                navigate('/keywords');
                break;
              case 'settings':
                navigate('/settings');
                break;
              case 'scanning':
                navigate('/scanning');
                break;
              default:
                navigate('/dashboard');
            }
          }}
          dashboardBoqActive={dashboardBoqActive}
        />
      );
  }
};

export default DashboardViewWrapper;
