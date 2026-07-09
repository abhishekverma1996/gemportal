// page-titles.ts - Utility for route-based page title synchronization

interface PageTitleConfig {
  path: string;
  title: string;
  icon?: string;
}

export const PAGE_TITLES: PageTitleConfig[] = [
  { path: '/', title: 'Home' },
  { path: '/dashboard', title: 'Dashboard' },
  { path: '/scanning', title: 'Bid Scanner' },
  { path: '/search', title: 'Search Bids' },
  { path: '/keywords', title: 'Keyword Finder' },
  { path: '/my-bids', title: 'All Bids' },
  { path: '/recommended', title: 'Recommended Bids' },
  { path: '/new-today', title: 'New Today' },
  { path: '/extended', title: 'Extended Bids' },
  { path: '/closing-soon', title: 'Closing Soon' },
  { path: '/analytics', title: 'Analytics' },
  { path: '/favorites', title: 'Favorite Bids' },
  { path: '/notifications', title: 'Notifications' },
  { path: '/bid-status', title: 'Bid Status' },
  { path: '/templates', title: 'Templates' },
  { path: '/company-details', title: 'Company Details' },
  { path: '/profile', title: 'Profile' },
  { path: '/signin', title: 'Sign In' },
  { path: '/signup', title: 'Sign Up' },
  { path: '/keyword-finder', title: 'Keyword Finder' }
];

export const getPageTitle = (pathname: string): string => {
  // Remove trailing slash and get clean path
  const cleanPath = pathname.replace(/\/$/, '') || '/';
  
  // Find exact match
  const exactMatch = PAGE_TITLES.find(config => config.path === cleanPath);
  if (exactMatch) {
    return exactMatch.title;
  }
  
  // Handle dynamic routes or partial matches
  const partialMatch = PAGE_TITLES.find(config => 
    cleanPath.startsWith(config.path) && config.path !== '/'
  );
  
  if (partialMatch) {
    return partialMatch.title;
  }
  
  // Default fallback
  return 'GeM Insights';
};

export const getPageTitleWithFallback = (pathname: string, fallback?: string): string => {
  const title = getPageTitle(pathname);
  return title !== 'GeM Insights' ? title : (fallback || 'Dashboard');
};

// Get title from current location
export const getCurrentPageTitle = (): string => {
  return getPageTitle(window.location.pathname);
};
