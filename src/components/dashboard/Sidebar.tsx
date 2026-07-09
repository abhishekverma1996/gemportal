import React from 'react';
import { 
  LayoutDashboard, 
  FileText, 
  Search, 
  File, 
  TrendingUp, 
  User,
  Home,
  Star,
  Clock,
  AlertTriangle,
  Calendar,
  ChevronDown,
  Settings,
  BarChart3,
  Target,
  ChevronRight,
  ChevronLeft
} from 'lucide-react';

interface SidebarProps {
  activeTab: string;
  onTabChange: (tab: string) => void;
  isCollapsed?: boolean;
  onCollapseToggle?: () => void;
}

// Sidebar navigation structure
const sidebarItems = [
  { 
    id: 'dashboard', 
    label: 'Dashboard', 
    icon: <Home className="h-5 w-5" />,
    color: 'text-primary'
  },
  { 
    id: 'all-bids', 
    label: 'All Bids', 
    icon: <FileText className="h-5 w-5" />,
    color: 'text-primary'
  },
  { 
    id: 'my-bids', 
    label: 'My Bids', 
    icon: <FileText className="h-5 w-5" />,
    color: 'text-primary',
    children: [
      { id: 'all-bids', label: 'All Bids', icon: <FileText className="h-4 w-4" /> },
      { id: 'recommended', label: 'Recommended', icon: <Star className="h-4 w-4" /> },
      { id: 'new-today', label: 'New Today', icon: <Calendar className="h-4 w-4" /> },
      { id: 'extended', label: 'Extended', icon: <Clock className="h-4 w-4" /> },
      { id: 'closing-soon', label: 'Closing Soon', icon: <AlertTriangle className="h-4 w-4" /> }
    ]
  },
  { 
    id: 'scanning', 
    label: 'Bid Scanner', 
    icon: <Target className="h-5 w-5" />,
    color: 'text-primary'
  },
  { 
    id: 'search', 
    label: 'Search', 
    icon: <Search className="h-5 w-5" />,
    color: 'text-success'
  },
  { 
    id: 'keywords', 
    label: 'Keywords', 
    icon: <File className="h-5 w-5" />,
    color: 'text-accent-foreground'
  },
  { 
    id: 'analytics', 
    label: 'Analytics', 
    icon: <BarChart3 className="h-5 w-5" />,
    color: 'text-warning'
  },
  { 
    id: 'settings', 
    label: 'Settings', 
    icon: <Settings className="h-5 w-5" />,
    color: 'text-muted-foreground'
  }
];

export function Sidebar({ 
  activeTab, 
  onTabChange, 
  isCollapsed = false,
  onCollapseToggle 
}: SidebarProps) {
  const [expandedMenu, setExpandedMenu] = React.useState<string | null>(null);

  const handleMenuItemClick = (id: string, hasChildren: boolean) => {
    if (hasChildren) {
      setExpandedMenu(expandedMenu === id ? null : id);
      // Don't navigate when clicking on 'my-bids' - only expand/collapse submenu
      if (id !== 'my-bids') {
        onTabChange(id);
      }
    } else {
      onTabChange(id);
    }
  };

  if (isCollapsed) {
    return (
      <aside className="hidden md:flex flex-col w-16 bg-card border-r border-border transition-theme">
        <div className="p-3">
          <div className="bg-gradient-to-br from-primary to-accent text-primary-foreground w-8 h-8 rounded-lg flex items-center justify-center font-bold text-sm shadow-sm">
            G
          </div>
        </div>
        
        <nav className="flex-1 px-2 py-4">
          {sidebarItems.map((item) => (
            <button
              key={item.id}
              onClick={() => handleMenuItemClick(item.id, item.children !== undefined)}
              className={`w-10 h-10 rounded-lg flex items-center justify-center mb-2 transition-all duration-200 ease-out ${
                activeTab === item.id 
                  ? 'bg-primary text-primary-foreground shadow-sm' 
                  : 'text-muted-foreground hover:bg-accent hover:text-foreground'
              } transition-theme`}
              aria-label={item.label}
            >
              {item.icon}
            </button>
          ))}
        </nav>
        
        <div className="p-3 border-t border-border">
          <button
            onClick={() => onCollapseToggle?.()}
            className="w-10 h-10 rounded-lg flex items-center justify-center text-muted-foreground hover:bg-accent hover:text-foreground transition-all duration-200 ease-out transition-theme"
            aria-label="Expand sidebar"
          >
            <ChevronRight className="h-5 w-5" />
          </button>
        </div>
      </aside>
    );
  }

  return (
    <aside className="hidden md:flex md:w-64 flex-col bg-card border-r border-border transition-theme">
      <div className="p-4 border-b border-border">
        <div className="flex items-center gap-3">
          <div className="bg-gradient-to-br from-blue-600 to-indigo-600 text-white p-2 rounded-lg shadow-sm">
            <svg className="h-6 w-6" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M3 4a1 1 0 011-1h12a1 1 0 011 1v2a1 1 0 01-1 1H4a1 1 0 01-1-1V4zm0 4a1 1 0 011-1h12a1 1 0 011 1v8a1 1 0 01-1 1H4a1 1 0 01-1-1V8z" clipRule="evenodd" />
            </svg>
          </div>
          <div>
            <h2 className="text-lg font-semibold text-foreground">GeM Insights</h2>
            <p className="text-sm text-muted-foreground">Dashboard</p>
          </div>
        </div>
      </div>
      
      <nav className="flex-1 p-4">
        {sidebarItems.map((item) => (
          <div key={item.id}>
            <button
              onClick={() => handleMenuItemClick(item.id, item.children !== undefined)}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-200 ease-out ${
                activeTab === item.id 
                  ? 'bg-primary text-primary-foreground shadow-sm' 
                  : 'text-muted-foreground hover:bg-accent hover:text-foreground'
              } transition-theme`}
            >
              {item.icon}
              <span>{item.label}</span>
              {item.children && (
                <ChevronDown className={`ml-auto h-4 w-4 transition-transform duration-200 ${
                  expandedMenu === item.id ? 'rotate-180' : ''
                }`} />
              )}
            </button>
            
            {item.children && expandedMenu === item.id && (
              <div className="ml-8 mt-1 space-y-1">
                {item.children.map((child) => (
                  <button
                    key={child.id}
                    onClick={() => onTabChange(child.id)}
                    className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-all duration-200 ease-out ${
                      activeTab === child.id 
                        ? 'bg-primary/10 text-primary font-medium' 
                        : 'text-muted-foreground hover:bg-accent hover:text-foreground'
                    } transition-theme`}
                  >
                    {child.label}
                  </button>
                ))}
              </div>
            )}
          </div>
        ))}
      </nav>
      
      <div className="p-4 border-t border-border">
        <button
          onClick={() => onCollapseToggle?.()}
          className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium text-muted-foreground hover:bg-accent hover:text-foreground transition-all duration-200 ease-out transition-theme"
        >
          <ChevronLeft className="h-5 w-5" />
          <span>Collapse</span>
        </button>
      </div>
    </aside>
  );
}