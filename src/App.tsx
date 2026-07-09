import { Toaster } from '@/components/ui/toaster';
import { Toaster as Sonner } from '@/components/ui/sonner';
import { TooltipProvider } from '@/components/ui/tooltip';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Index from './pages/Index';
import LandingPage from './pages/LandingPage';
import NotFound from './pages/NotFound';
import KeywordFinder from './pages/KeywordFinder';
import SignUpPage from './components/dashboard/SignUpPage';
import SignInPage from './components/dashboard/SignInPage';
import DashboardViewWrapper from './components/dashboard/DashboardViewWrapper';

import ProtectedRoute from './components/dashboard/ProtectedRoute';
import { ScanPage } from './components/dashboard/ScanPage';
import SingleBidSearch from './components/dashboard/SingleBidSearch';
import ProfilePage from './pages/ProfilePage';
import FavoritesPage from './pages/FavoritesPage';
import NotificationsPage from './pages/NotificationsPage';
import BidStatusPage from './pages/BidStatusPage';
import TemplatesPage from './pages/TemplatesPage';
import CompanyDetailsPage from './pages/CompanyDetailsPage';
import { ScanningProvider } from './contexts/ScanningContext';


import { ThemeProvider } from './contexts/ThemeContext';
import AppLayout from './components/layout/AppLayout';

const queryClient = new QueryClient();

const App = () => (
  <ThemeProvider>
    <QueryClientProvider client={queryClient}>
      <ScanningProvider>
        <TooltipProvider>
          <Toaster />
          <Sonner />
          <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/keyword-finder" element={<KeywordFinder />} />
              <Route path="/signup" element={<SignUpPage />} />
              <Route path="/signin" element={<SignInPage />} />
              <Route path="/dashboard" element={<ProtectedRoute><AppLayout><DashboardViewWrapper /></AppLayout></ProtectedRoute>} />
              <Route path="/scanning" element={<ProtectedRoute><AppLayout><ScanPage /></AppLayout></ProtectedRoute>} />
              <Route path="/my-bids" element={<ProtectedRoute><AppLayout><Index /></AppLayout></ProtectedRoute>} />
              <Route path="/all-bids" element={<ProtectedRoute><AppLayout><Index initialTab="all-bids" /></AppLayout></ProtectedRoute>} />
              <Route path="/recommended" element={<ProtectedRoute><AppLayout><Index initialTab="relevant-bids" /></AppLayout></ProtectedRoute>} />
              <Route path="/new-today" element={<ProtectedRoute><AppLayout><Index initialTab="new-bids" /></AppLayout></ProtectedRoute>} />
              <Route path="/extended" element={<ProtectedRoute><AppLayout><Index initialTab="extended-bids" /></AppLayout></ProtectedRoute>} />
              <Route path="/closing-soon" element={<ProtectedRoute><AppLayout><Index initialTab="closing-soon" /></AppLayout></ProtectedRoute>} />
              <Route path="/analytics" element={<ProtectedRoute><AppLayout><Index initialTab="master-data" /></AppLayout></ProtectedRoute>} />
              <Route path="/favorites" element={<ProtectedRoute><AppLayout><FavoritesPage /></AppLayout></ProtectedRoute>} />
              <Route path="/notifications" element={<ProtectedRoute><AppLayout><NotificationsPage /></AppLayout></ProtectedRoute>} />
              <Route path="/bid-status" element={<ProtectedRoute><AppLayout><BidStatusPage /></AppLayout></ProtectedRoute>} />
              <Route path="/templates" element={<ProtectedRoute><AppLayout><TemplatesPage /></AppLayout></ProtectedRoute>} />
              <Route path="/company-details" element={<ProtectedRoute><AppLayout><CompanyDetailsPage /></AppLayout></ProtectedRoute>} />
              <Route path="/search" element={<ProtectedRoute><AppLayout><SingleBidSearch /></AppLayout></ProtectedRoute>} />
              <Route path="/keywords" element={<ProtectedRoute><AppLayout><KeywordFinder /></AppLayout></ProtectedRoute>} />
              <Route path="/dashboard/about" element={<ProtectedRoute><AppLayout><DashboardViewWrapper activeTab="about" /></AppLayout></ProtectedRoute>} />
              <Route path="/profile" element={<ProtectedRoute><AppLayout><ProfilePage /></AppLayout></ProtectedRoute>} />
              {/* ADD ALL CUSTOM ROUTES ABOVE THE CATCH-ALL "*" ROUTE */}
              <Route path="*" element={<NotFound />} />
            </Routes>
          </BrowserRouter>
        </TooltipProvider>
      </ScanningProvider>
    </QueryClientProvider>
  </ThemeProvider>
);

export default App;
