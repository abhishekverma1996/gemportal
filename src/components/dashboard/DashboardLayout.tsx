import React, { useState } from 'react';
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
  Search as SearchIcon,
  Bell,
  User as UserIcon
} from 'lucide-react';
import TopHeader from './TopHeader';

interface DashboardLayoutProps {
  children: React.ReactNode;
  activeTab: string;
  onTabChange: (tab: string) => void;
}

// New simplified sidebar structure
const navItems = [
  { id: 'dashboard', label: 'Dashboard', icon: <Home size={18} /> },
  { 
    id: 'my-bids', 
    label: 'My Bids', 
    icon: <FileText size={18} />,
    children: [
      { id: 'recommended', label: 'Recommended', icon: <Star size={14} /> },
      { id: 'new-today', label: 'New Today', icon: <Calendar size={14} /> },
      { id: 'closing-soon', label: 'Closing Soon', icon: <AlertTriangle size={14} /> },
      { id: 'extended', label: 'Extended', icon: <Clock size={14} /> }
    ]
  },
  { id: 'search', label: 'Search', icon: <Search size={18} /> },
  { id: 'scanning', label: 'Bid Scanner', icon: <File size={18} /> },
  { id: 'keywords', label: 'Keywords', icon: <File size={18} /> },
  { id: 'analytics', label: 'Analytics', icon: <TrendingUp size={18} /> },
  { id: 'profile', label: 'Profile', icon: <User size={18} /> }
];

export default function DashboardLayout({ children, activeTab, onTabChange }: DashboardLayoutProps) {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [expandedMenu, setExpandedMenu] = useState<string | null>(null);

  const handleMenuItemClick = (id: string, hasChildren: boolean) => {
    if (hasChildren) {
      setExpandedMenu(expandedMenu === id ? null : id);
    } else {
      onTabChange(id);
      setMobileMenuOpen(false);
    }
  };

  return (
    <div className="flex h-screen bg-background transition-theme">
      {/* Sidebar */}
      <aside className={`
        hidden md:flex flex-col
        ${sidebarCollapsed ? 'w-16' : 'w-64'}
        bg-card border-r border-border transition-theme
        transition-all duration-300
        shadow-sm
      `}>
        {/* Logo */}
        <div className="p-4 border-b border-border transition-theme">
          <div className={`flex items-center ${sidebarCollapsed ? 'justify-center' : 'justify-start'}`}>
            <div className="bg-primary text-primary-foreground w-8 h-8 rounded-lg flex items-center justify-center font-bold text-sm transition-theme">
              G
            </div>
            {!sidebarCollapsed && (
              <span className="ml-3 font-semibold text-foreground">GeM Insights</span>
            )}
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 p-4 space-y-1">
          {navItems.map((item) => {
            const hasChildren = item.children && item.children.length > 0;
            const isExpanded = expandedMenu === item.id;
            const isActive = activeTab === item.id || (hasChildren && item.children.some(child => activeTab === child.id));
            
            return (
              <div key={item.id}>
                <button
                  onClick={() => handleMenuItemClick(item.id, hasChildren)}
                  className={`
                    w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm
                    transition-colors duration-150
                    ${sidebarCollapsed ? 'justify-center' : 'justify-between'}
                    ${isActive 
                      ? 'border-l-2 border-primary bg-primary/10 text-primary font-medium'
                      : 'text-foreground hover:bg-muted hover:text-foreground'
                    }
                  `}
                >
                  <div className="flex items-center gap-3">
                    <div className={`${isActive ? 'text-primary' : 'text-muted-foreground'}`}>
                      {item.icon}
                    </div>
                    {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
                  </div>
                  {hasChildren && !sidebarCollapsed && (
                    <ChevronDown 
                      size={16} 
                      className={`transition-transform flex-shrink-0 ${isExpanded ? 'rotate-180' : ''}`} 
                    />
                  )}
                </button>

                {/* Submenu */}
                {hasChildren && isExpanded && !sidebarCollapsed && (
                  <div className="ml-8 mt-1 space-y-1">
                    {item.children?.map((child) => (
                      <button
                        key={child.id}
                        onClick={() => {
                          onTabChange(child.id);
                          setMobileMenuOpen(false);
                        }}
                        className={`
                          w-full flex items-center gap-2 px-3 py-2 rounded-md text-xs
                          transition-colors duration-150
                          ${activeTab === child.id
                            ? 'border-l-2 border-primary bg-primary/10 text-primary font-medium'
                            : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                          }
                        `}
                      >
                        <div className={activeTab === child.id ? 'text-primary' : 'text-muted-foreground'}>{child.icon}</div>
                        <span>{child.label}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </nav>
      </aside>

      {/* Mobile Sidebar */}
      <div className={`
        fixed inset-y-0 left-0 z-50 w-64 bg-card border-r border-border transition-theme
        transform transition-transform duration-300 ease-in-out
        md:hidden ${mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'}
      `}>
        <div className="p-4 border-b border-border transition-theme">
          <div className="flex items-center">
            <div className="bg-primary text-primary-foreground w-8 h-8 rounded-lg flex items-center justify-center font-bold text-sm transition-theme">
              G
            </div>
            <span className="ml-3 font-semibold text-foreground">GeM Insights</span>
          </div>
        </div>
        <nav className="flex-1 p-4 space-y-1">
          {navItems.map((item) => {
            const hasChildren = item.children && item.children.length > 0;
            const isExpanded = expandedMenu === item.id;
            const isActive = activeTab === item.id || (hasChildren && item.children.some(child => activeTab === child.id));
            
            return (
              <div key={item.id}>
                <button
                  onClick={() => handleMenuItemClick(item.id, hasChildren)}
                  className={`
                    w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-sm
                    transition-colors duration-150
                    ${isActive
                      ? 'border-l-2 border-primary bg-primary/10 text-primary font-medium'
                      : 'text-foreground hover:bg-muted hover:text-foreground'
                    }
                  `}
                >
                  <div className="flex items-center gap-3">
                    <div className={isActive ? 'text-primary' : 'text-muted-foreground'}>
                      {item.icon}
                    </div>
                    <span>{item.label}</span>
                  </div>
                  {hasChildren && (
                    <ChevronDown 
                      size={16} 
                      className={`transition-transform ${isExpanded ? 'rotate-180' : ''}`} 
                    />
                  )}
                </button>

                {hasChildren && isExpanded && (
                  <div className="ml-8 mt-1 space-y-1">
                    {item.children?.map((child) => (
                      <button
                        key={child.id}
                        onClick={() => {
                          onTabChange(child.id);
                          setMobileMenuOpen(false);
                          setExpandedMenu(null);
                        }}
                        className={`
                          w-full flex items-center gap-2 px-3 py-2 rounded-md text-xs
                          transition-colors duration-150
                          ${activeTab === child.id
                            ? 'border-l-2 border-primary bg-primary/10 text-primary font-medium'
                            : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                          }
                        `}
                      >
                        <div className={activeTab === child.id ? 'text-primary' : 'text-muted-foreground'}>{child.icon}</div>
                        <span>{child.label}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </nav>
      </div>

      {/* Mobile Overlay */}
      {mobileMenuOpen && (
        <div 
          className="fixed inset-0 bg-black bg-opacity-50 z-40 md:hidden"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Top Header */}
        <TopHeader 
          onMenuToggle={() => setMobileMenuOpen(true)}
          sidebarCollapsed={sidebarCollapsed}
          onSidebarToggle={() => setSidebarCollapsed(!sidebarCollapsed)}
        />

        {/* Content Area */}
        <main className="flex-1 overflow-auto p-6">
          <div className="max-w-7xl mx-auto">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
