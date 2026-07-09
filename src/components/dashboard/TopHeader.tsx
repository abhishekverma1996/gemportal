/*
 * Top Navigation Header Component
 * Contains sidebar toggle and user profile dropdown
 */

import React, { useState, useRef, useEffect } from 'react';
import { Menu, User, LogOut, Settings, User as UserProfile, Search, Bell, Crown } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

interface TopHeaderProps {
  onSidebarToggle: () => void;
  onMenuToggle?: () => void;
  sidebarCollapsed?: boolean;
}

const TopHeader: React.FC<TopHeaderProps> = ({ onSidebarToggle, onMenuToggle, sidebarCollapsed }) => {
  const [isUserMenuOpen, setIsUserMenuOpen] = useState(false);
  const userMenuRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();

  // Get user from localStorage
  const user = localStorage.getItem('user') ? JSON.parse(localStorage.getItem('user')!) : null;

  // Close user menu when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (userMenuRef.current && !userMenuRef.current.contains(event.target as Node)) {
        setIsUserMenuOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, []);

  const handleLogout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    setIsUserMenuOpen(false);
    navigate('/signin');
  };

  const handleProfile = () => {
    setIsUserMenuOpen(false);
    navigate('/profile');
  };

  return (
    <header className="bg-background border-b border-border px-5 py-3.5 sticky top-0 z-50 transition-theme">
      <div className="flex items-center justify-between max-w-7xl mx-auto">
        {/* Left Section - Logo */}
        <div className="flex items-center gap-4">
          {/* Mobile Menu Toggle */}
          <button
            onClick={onMenuToggle}
            className="md:hidden p-2 rounded-lg hover:bg-accent transition-colors ease-out transition-theme"
            aria-label="Toggle menu"
          >
            <Menu className="h-5 w-5 text-muted-foreground" />
          </button>
          
          {/* Desktop Sidebar Toggle */}
          <button
            onClick={onSidebarToggle}
            className="hidden md:block p-2 rounded-lg hover:bg-accent transition-colors ease-out transition-theme"
            aria-label="Toggle sidebar"
          >
            <Menu className="h-5 w-5 text-muted-foreground" />
          </button>
          
          {/* Logo */}
          <div className="flex items-center gap-2.5">
            <div className="bg-gradient-to-br from-primary to-accent text-primary-foreground p-1.5 rounded-lg shadow-xs transition-theme">
              <svg className="h-5 w-5" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M3 4a1 1 0 011-1h12a1 1 0 011 1v2a1 1 0 01-1 1H4a1 1 0 01-1-1V4zm0 4a1 1 0 011-1h12a1 1 0 011 1v8a1 1 0 01-1 1H4a1 1 0 01-1-1V8z" clipRule="evenodd" />
              </svg>
            </div>
            <h1 className="text-lg font-semibold text-foreground">GeM Insights</h1>
          </div>
        </div>

        {/* Center Section - Search Bar */}
        <div className="hidden lg:flex flex-1 max-w-2xl mx-6">
          <div className="relative w-full">
            <Search className="absolute left-3.5 top-1/2 transform -translate-y-1/2 h-4.5 w-4.5 text-muted-foreground" />
            <input
              type="text"
              placeholder="Search bids, keywords, departments..."
              className="w-full pl-10 pr-4 py-2.5 rounded-lg border border-input focus:outline-none focus:ring-2 focus:ring-ring focus:border-ring bg-card text-foreground placeholder-muted-foreground transition-all duration-200 ease-out transition-theme"
            />
          </div>
        </div>

        {/* Right Section - Controls */}
        <div className="flex items-center gap-3" ref={userMenuRef}>
          {/* Notification Bell */}
          <button className="p-2 rounded-lg hover:bg-accent transition-colors ease-out relative transition-theme">
            <Bell className="h-5 w-5 text-muted-foreground" />
            <span className="absolute top-1 right-1 h-2 w-2 bg-destructive rounded-full"></span>
          </button>
          
          {user ? (
            <>
              {/* Plan Badge */}
              <div className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 bg-gradient-to-r from-primary to-accent rounded-md transition-theme">
                <Crown className="h-3.5 w-3.5 text-primary-foreground" />
                <span className="text-xs font-semibold text-primary-foreground">PRO</span>
              </div>
              
              {/* User Avatar */}
              <div className="relative">
                <button
                  onClick={() => setIsUserMenuOpen(!isUserMenuOpen)}
                  className="flex items-center gap-2 p-1 rounded-lg hover:bg-accent transition-colors ease-out transition-theme"
                  aria-label="User menu"
                >
                  <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-primary to-accent flex items-center justify-center shadow-sm border border-border transition-theme">
                    <span className="text-primary-foreground font-semibold text-sm">
                      {user?.firstName?.charAt(0) || user?.username?.charAt(0) || 'U'}
                    </span>
                  </div>
                </button>

                {/* User Dropdown Menu */}
                {isUserMenuOpen && (
                  <div className="absolute right-0 mt-2 w-56 bg-card rounded-lg shadow-lg border border-border py-1.5 z-50 animate-in fade-in-90 slide-in-from-top-2 duration-200 transition-theme">
                    <div className="px-4 py-3 border-b border-border transition-theme">
                      <p className="text-sm font-semibold text-foreground">{user?.firstName || user?.username || 'User'}</p>
                      <p className="text-sm font-semibold text-foreground">{user?.email || 'user@example.com'}</p>
                      <div className="flex items-center mt-2">
                        <div className="h-2 w-2 bg-success rounded-full mr-2"></div>
                        <span className="text-sm font-semibold text-foreground">Plan: Professional</span>
                      </div>
                    </div>
                    
                    <button
                      onClick={handleProfile}
                      className="w-full text-left px-4 py-2.5 text-sm text-foreground hover:bg-accent flex items-center gap-3 transition-colors ease-out transition-theme"
                    >
                      <User className="h-4 w-4 text-muted-foreground" />
                      <span>Profile Settings</span>
                    </button>
                    
                    <button
                      onClick={handleLogout}
                      className="w-full text-left px-4 py-2.5 text-sm text-destructive hover:bg-destructive/10 flex items-center gap-3 transition-colors ease-out transition-theme"
                    >
                      <LogOut className="h-4 w-4" />
                      <span>Sign Out</span>
                    </button>
                  </div>
                )}
              </div>
            </>
          ) : (
            <button
              onClick={() => navigate('/signin')}
              className="px-3.5 py-2 bg-gradient-to-r from-primary to-accent text-primary-foreground rounded-md hover:from-primary/90 hover:to-accent/90 transition-all duration-200 ease-out shadow-xs hover:shadow-sm font-medium text-sm transition-theme"
            >
              Sign In
            </button>
          )}
        </div>
      </div>
      
      {/* Mobile Search Bar */}
      <div className="lg:hidden mt-3 px-2">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4.5 w-4.5 text-muted-foreground" />
          <input
            type="text"
            placeholder="Search bids, keywords, departments..."
            className="w-full pl-10 pr-4 py-2.5 rounded-lg border border-input focus:outline-none focus:ring-2 focus:ring-ring focus:border-ring bg-card text-foreground placeholder-muted-foreground transition-all duration-200 ease-out transition-theme"
          />
        </div>
      </div>
    </header>
  );
};

export default TopHeader;
