import React, { useState, useEffect } from 'react';
import { cn } from '@/lib/utils';
import { 
  Menu, 
  Search, 
  Bell, 
  User, 
  BarChart3, 
  FileSearch, 
  Tag, 
  Package,
  Building2,
  FileText,
  TrendingUp,
  CreditCard,
  LogOut,
  Star
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { useNavigate, useLocation } from 'react-router-dom';
import { SectionTitle } from '@/lib/typography';
import ThemeSelector from '@/components/ui/ThemeSelector';
import { getPageTitleWithFallback } from '@/lib/page-titles';
import { getFullApiUrl } from '@/lib/api-config';
import { 
  DropdownMenu, 
  DropdownMenuContent, 
  DropdownMenuItem, 
  DropdownMenuTrigger 
} from '@/components/ui/dropdown-menu';

interface SubNavItem {
  title: string;
  path: string;
}

interface NavItem {
  title: string;
  icon: React.ElementType;
  path: string;
  subNavItems?: SubNavItem[];
}

const navItems: NavItem[] = [
  { title: 'Dashboard', icon: BarChart3, path: '/dashboard' },
  { title: 'Scanning', icon: FileSearch, path: '/scanning' },
  { title: 'Keywords', icon: Tag, path: '/keywords' },
  { 
    title: 'My Bids', 
    icon: Package, 
    path: '/my-bids',
    subNavItems: [
      { title: 'All Bids', path: '/all-bids' },
      { title: 'Recommended', path: '/recommended' },
      { title: 'New Today', path: '/new-today' },
      { title: 'Extended', path: '/extended' },
      { title: 'Closing Soon', path: '/closing-soon' },
    ]
  },
  { title: 'Analytics', icon: TrendingUp, path: '/analytics' },
  { title: 'Favorites', icon: Star, path: '/favorites' },
  { title: 'Search', icon: FileText, path: '/search' },
  { title: 'Bid Status', icon: FileText, path: '/bid-status' },
  { title: 'Templates', icon: FileText, path: '/templates' },
  { title: 'Company Details', icon: FileText, path: '/company-details' },
  { title: 'Profile', icon: User, path: '/profile' },
];

interface AppLayoutProps {
  children: React.ReactNode;
  currentPage?: string;
}

const AppLayout: React.FC<AppLayoutProps> = ({ children, currentPage }) => {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [activeTab, setActiveTab] = useState('');
  const [expandedMenus, setExpandedMenus] = useState<Record<string, boolean>>({});
  const [unreadNotifications, setUnreadNotifications] = useState(0);
  const navigate = useNavigate();
  const location = useLocation();
  const showExpandedSidebar = sidebarOpen || mobileSidebarOpen;

  // Set active tab based on current route - runs on every location change
  useEffect(() => {
    const updateActiveTab = () => {
      const path = window.location.pathname.replace('/', '').toLowerCase() || 'dashboard';
      setActiveTab(path);
      
      // Expand matching submenu only once (initial discover), then respect user toggles.
      navItems.forEach(item => {
        if (item.subNavItems) {
          const isSubItemActive = item.subNavItems.some(sub => 
            path === sub.path.replace('/', '')
          );
          if (isSubItemActive) {
            setExpandedMenus(prev => {
              if (Object.prototype.hasOwnProperty.call(prev, item.path)) {
                return prev;
              }
              return {
                ...prev,
                [item.path]: true
              };
            });
          }
        }
      });
    };
    
    // Update on mount
    updateActiveTab();
    
    // Listen for popstate events (browser back/forward)
    const handlePopState = () => updateActiveTab();
    window.addEventListener('popstate', handlePopState);
    
    // Set up a MutationObserver to detect route changes
    const observer = new MutationObserver(() => {
      updateActiveTab();
    });
    
    observer.observe(document, {
      subtree: true,
      childList: true
    });
    
    // Cleanup
    return () => {
      window.removeEventListener('popstate', handlePopState);
      observer.disconnect();
    };
  }, []);

  useEffect(() => {
    let isMounted = true;

    const loadUnreadCount = async () => {
      try {
        const token = localStorage.getItem('token');
        if (!token) {
          if (isMounted) setUnreadNotifications(0);
          return;
        }
        const response = await fetch(getFullApiUrl('notifications?page=1&page_size=200'), {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok) return;
        const payload = await response.json();
        const rows = Array.isArray(payload?.data) ? payload.data : [];
        const unread = rows.filter((r: any) => !(r.is_read ?? r.read ?? false)).length;
        if (isMounted) setUnreadNotifications(unread);
      } catch {
        // no-op
      }
    };

    void loadUnreadCount();
    const timer = window.setInterval(() => {
      void loadUnreadCount();
    }, 30000);

    return () => {
      isMounted = false;
      window.clearInterval(timer);
    };
  }, [location.pathname]);

  const toggleSidebar = () => {
    setSidebarOpen(!sidebarOpen);
  };

  const navigateAndCloseMobile = (path: string) => {
    navigate(path);
    setMobileSidebarOpen(false);
  };

  return (
    <div className="relative flex h-screen overflow-hidden bg-background">
      {/* Sidebar */}
      <aside 
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-border bg-card shadow-lg transition-transform duration-300 ease-in-out md:static md:z-auto md:transition-all",
          mobileSidebarOpen ? "translate-x-0" : "-translate-x-full md:translate-x-0",
          sidebarOpen ? "md:w-60" : "md:w-16",
        )}
      >
        <div className="p-4 border-b border-border">
          <div className={cn("flex items-center", showExpandedSidebar ? "" : "justify-center")}>
            <div className="bg-primary text-primary-foreground p-2 rounded-lg">
              <Building2 className="h-6 w-6" />
            </div>
            {showExpandedSidebar && (
              <h1 className="ml-3 text-xl font-bold text-[var(--foreground)]">GeM Insights</h1>
            )}
          </div>
        </div>

        <nav className="flex-1 py-4">
          <ul className="space-y-1 px-2">
            {navItems.map((item) => {
              const IconComponent = item.icon;
              const isActive = activeTab === item.path.replace('/', '');
              const isSubItemActive = item.subNavItems?.some(sub => 
                activeTab === sub.path.replace('/', '')
              ) || false;
              
              return (
                <li key={item.path}>
                  {/* Main Nav Item */}
                  <div className="w-full">
                    <button
                      onClick={() => {
                        // My Bids parent should only expand/collapse submenu, never navigate.
                        if (item.path === '/my-bids' && item.subNavItems) {
                          setExpandedMenus(prev => ({
                            ...prev,
                            [item.path]: !prev[item.path]
                          }));
                          return;
                        }

                        // For other menu items with subnav, open first submenu item.
                        if (item.subNavItems && showExpandedSidebar) {
                          if (item.subNavItems.length > 0) navigateAndCloseMobile(item.subNavItems[0].path);
                          else navigateAndCloseMobile(item.path);
                        } else {
                          navigateAndCloseMobile(item.path);
                        }
                      }}
                      className={cn(
                        "w-full flex items-center rounded-xl px-3 py-2.5 text-sm transition-colors",
                        isActive || isSubItemActive
                          ? "bg-primary/10 text-primary font-medium border border-primary/20"
                          : "text-foreground hover:bg-accent"
                      )}
                    >
                      <IconComponent className="h-5 w-5 flex-shrink-0" />
                      {showExpandedSidebar && (
                        <span className="ml-3 truncate">{item.title}</span>
                      )}
                      {showExpandedSidebar && item.subNavItems && (
                        <span
                          onClick={(e) => {
                            e.stopPropagation();
                            setExpandedMenus(prev => ({
                              ...prev,
                              [item.path]: !prev[item.path]
                            }));
                          }}
                          className="ml-auto inline-flex cursor-pointer focus:outline-none"
                        >
                          <svg 
                            className={cn(
                              "h-4 w-4 transition-transform duration-200",
                              expandedMenus[item.path] ? "rotate-180" : ""
                            )} 
                            fill="none" 
                            viewBox="0 0 24 24" 
                            stroke="currentColor"
                          >
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                          </svg>
                        </span>
                      )}
                    </button>
                    
                    {/* Submenu Items - only shown when expanded and has subNavItems */}
                    {showExpandedSidebar && item.subNavItems && (
                      <ul className={cn(
                        "ml-8 mt-1 space-y-1 overflow-hidden transition-all duration-200",
                        expandedMenus[item.path] ? "max-h-96 opacity-100" : "max-h-0 opacity-0"
                      )}>
                        {item.subNavItems.map((subItem) => {
                          const isSubActive = activeTab === subItem.path.replace('/', '');
                          
                          return (
                            <li key={subItem.path}>
                              <button
                                onClick={() => {
                                  navigateAndCloseMobile(subItem.path);
                                }}
                                className={cn(
                                  "w-full flex items-center rounded-lg px-3 py-2 text-sm transition-colors",
                                  isSubActive
                                    ? "bg-[var(--primary)]/[0.15] text-[var(--primary)] font-medium border border-[var(--primary)]/[0.2]"
                                    : "text-[var(--foreground)] hover:bg-[var(--accent)]"
                                )}
                              >
                                <span className="truncate">{subItem.title}</span>
                              </button>
                            </li>
                          );
                        })}
                      </ul>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="hidden md:block p-4 border-t border-border bg-card">
          <button
            onClick={toggleSidebar}
            className="flex items-center justify-center w-full p-2 rounded-lg hover:bg-accent transition-colors"
          >
            <Menu className={cn("h-5 w-5 transform", !sidebarOpen && "rotate-180")} />
            {sidebarOpen && <span className="ml-3 text-sm">Collapse</span>}
          </button>
        </div>
      </aside>

      {mobileSidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/40 md:hidden"
          onClick={() => setMobileSidebarOpen(false)}
        />
      )}

      {/* Main Content */}
      <main className="flex-1 flex flex-col overflow-hidden">
        {/* Header */}
        <header className="h-16 bg-card border-b border-border px-3 sm:px-4 md:px-6 flex items-center justify-between sticky top-0 z-30 shadow-sm">
          <div className="flex items-center min-w-0 flex-1">
            {/* Mobile Sidebar Toggle */}
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setMobileSidebarOpen(true)}
              className="h-10 w-10 mr-2 flex-shrink-0 md:hidden"
            >
              <Menu className="h-5 w-5" />
            </Button>

            {/* Desktop Sidebar Toggle */}
            <Button 
              variant="ghost" 
              size="icon"
              onClick={toggleSidebar}
              className="hidden md:inline-flex h-10 w-10 mr-4 flex-shrink-0"
            >
              <Menu className="h-5 w-5" />
            </Button>
            
            {/* Page Title */}
            <div className="min-w-0 flex-1">
              <SectionTitle className="capitalize truncate">
                {currentPage || getPageTitleWithFallback(window.location.pathname)}
              </SectionTitle>
            </div>
          </div>

          {/* Search Bar - Hidden on mobile, shown on larger screens */}
          <div className="hidden lg:flex flex-1 max-w-md mx-8 px-4">
            <div className="relative w-full max-w-xs">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-[var(--muted)] h-4 w-4" />
              <Input
                type="text"
                placeholder="Search bids, keywords..."
                className="pl-10 pr-4 py-2 rounded-lg bg-[var(--accent)] border-[var(--border)] text-[var(--text)] placeholder:text-[var(--muted)] focus:ring-2 focus:ring-[var(--primary)] focus:border-transparent transition-all"
              />
            </div>
          </div>

          {/* Right Section */}
          <div className="flex items-center space-x-3 flex-shrink-0">
            <ThemeSelector />
            
            <Button
              variant="ghost"
              size="icon"
              className="relative h-9 w-9"
              onClick={() => navigate('/notifications')}
            >
              <Bell className="h-4 w-4" />
              {unreadNotifications > 0 ? (
                <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] rounded-full bg-destructive px-1 text-[10px] font-bold text-white flex items-center justify-center">
                  {unreadNotifications > 99 ? '99+' : unreadNotifications}
                </span>
              ) : (
                <span className="absolute top-0 right-0 h-2 w-2 rounded-full bg-muted-foreground/40"></span>
              )}
            </Button>
            
            <Button size="sm" className="hidden md:flex bg-gradient-to-r from-primary to-accent hover:from-primary/90 hover:to-accent/90 text-primary-foreground px-3 py-1.5 text-xs font-medium rounded-lg transition-theme">
              Upgrade
            </Button>
            
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" size="icon" className="relative h-9 w-9 rounded-full overflow-hidden">
                  <div className="w-full h-full bg-accent flex items-center justify-center">
                    <User className="h-4 w-4 text-muted-foreground" />
                  </div>
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <div className="p-3 border-b border-border">
                  <p className="text-sm font-medium text-foreground">
                    {(() => {
                      try {
                        const user = localStorage.getItem('user');
                        return user ? JSON.parse(user).username : 'Guest';
                      } catch {
                        return 'Guest';
                      }
                    })()}
                  </p>
                  <p className="text-xs text-[var(--muted)] mt-1">
                    {(() => {
                      try {
                        const user = localStorage.getItem('user');
                        return user ? JSON.parse(user).email : 'Not logged in';
                      } catch {
                        return 'Not logged in';
                      }
                    })()}
                  </p>
                </div>
                <div className="p-1">
                  <DropdownMenuItem onClick={() => navigate('/profile')}>
                    <User className="h-4 w-4 mr-2" />
                    Profile
                  </DropdownMenuItem>
                  <DropdownMenuItem className="text-destructive focus:text-destructive/80" onClick={() => {
                    localStorage.removeItem('token');
                    localStorage.removeItem('user');
                    navigate('/signin');
                  }}>
                    <LogOut className="h-4 w-4 mr-2" />
                    Sign out
                  </DropdownMenuItem>
                </div>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>

        {/* Page Content */}
        <div className="flex-1 overflow-y-auto bg-background p-3 sm:p-4 md:p-6 space-y-4 sm:space-y-6 md:space-y-8 min-h-[calc(100vh-64px)]">
          {children}
        </div>
      </main>
    </div>
  );
};

export default AppLayout;
