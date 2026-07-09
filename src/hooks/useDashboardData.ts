import { useState, useEffect } from 'react';
import { AllBid, MasterBid } from '@/types/bid';

interface DashboardData {
  last7Days: any[];
  topCategories: any[];
  highPriorityBids: (AllBid | MasterBid)[];
}

interface UseDashboardDataProps {
  userId: number | null;
  initialBids: (AllBid | MasterBid)[];
}

export const useDashboardData = ({ userId, initialBids }: UseDashboardDataProps) => {
  const [data, setData] = useState<DashboardData>({
    last7Days: [],
    topCategories: [],
    highPriorityBids: initialBids,
  });
  const [loading, setLoading] = useState({
    last7Days: true,
    topCategories: true,
    highPriorityBids: true,
  });
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!userId) return;

    const fetchData = async () => {
      setLoading({
        last7Days: true,
        topCategories: true,
        highPriorityBids: true,
      });
      setError(null);

      try {
        // Fetch all data in parallel - try to get user ID from localStorage if not provided
        let actualUserId = userId;
        if (!actualUserId) {
          const user = localStorage.getItem('user') ? JSON.parse(localStorage.getItem('user')!) : null;
          actualUserId = user?.id || 1; // fallback to demo user ID 1
        }
        
        // Prepare authorization headers
        const token = localStorage.getItem('token');
        const headers: HeadersInit = {};
        if (token) {
          headers['Authorization'] = `Bearer ${token}`;
        }
        headers['Content-Type'] = 'application/json';
        
        const [last7DaysRes, topCategoriesRes, highPriorityRes] = await Promise.all([
          fetch(`/api/dashboard/${actualUserId}/last-7-days`, { headers }),
          fetch(`/api/dashboard/${actualUserId}/top-categories`, { headers }),
          fetch(`/api/dashboard/${actualUserId}/high-priority`, { headers })
        ]);

        // Check if all requests were successful
        if (!last7DaysRes.ok || !topCategoriesRes.ok || !highPriorityRes.ok) {
          console.error('API Response Error:', {
            last7DaysStatus: last7DaysRes.status,
            topCategoriesStatus: topCategoriesRes.status,
            highPriorityStatus: highPriorityRes.status
          });
          throw new Error('Failed to fetch dashboard data');
        }

        const [last7DaysData, topCategoriesData, highPriorityData] = await Promise.all([
          last7DaysRes.json(),
          topCategoriesRes.json(),
          highPriorityRes.json()
        ]);

        console.log('API Response Data:', { last7DaysData, topCategoriesData, highPriorityData });
        
        // Update state with fetched data
        setData(prev => ({
          ...prev,
          last7Days: last7DaysData.success && Array.isArray(last7DaysData.data) ? last7DaysData.data : [],
          topCategories: topCategoriesData.success && Array.isArray(topCategoriesData.data) ? topCategoriesData.data : [],
          // Use only the high-priority API data (no fallback)
          highPriorityBids: highPriorityData.success && Array.isArray(highPriorityData.data) 
            ? highPriorityData.data 
            : [], // Return empty array if API fails
        }));

      } catch (err) {
        console.error('Error fetching dashboard data:', err);
        setError(err instanceof Error ? err.message : 'Unknown error occurred');
        
        // Keep existing data on error (don't reset to initial bids)
        setData(prev => ({
          ...prev,
          // Keep existing highPriorityBids on error
        }));
      } finally {
        setLoading({
          last7Days: false,
          topCategories: false,
          highPriorityBids: false,
        });
      }
    };

    fetchData();
  }, [userId]);

  return { data, loading, error };
};