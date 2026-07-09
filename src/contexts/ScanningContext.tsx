import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { getFullApiUrl } from '@/lib/api-config';

interface ScanStatus {
  status: 'idle' | 'running' | 'completed' | 'error';
  message?: string;
  progress?: string;
  keywords?: string[];
  started_at?: string;
  completed_at?: string;
}

interface ScanningContextType {
  scanStatus: ScanStatus;
  isScanning: boolean;
  startScan: (keywords: string[], maxPages?: number, usePrevious?: boolean) => Promise<void>;
  stopScan: () => Promise<void>;
  refreshStatus: () => Promise<void>;
}

const ScanningContext = createContext<ScanningContextType | undefined>(undefined);

export function ScanningProvider({ children }: { children: ReactNode }) {
  const [scanStatus, setScanStatus] = useState<ScanStatus>({
    status: 'idle',
    message: '',
    progress: '',
    keywords: [],
    started_at: null,
    completed_at: null,
  });
  
  const [pollInterval, setPollInterval] = useState<NodeJS.Timeout | null>(null);

  // Poll for scan status when scanning is running
  useEffect(() => {
    if (scanStatus.status === 'running') {
      if (pollInterval) clearInterval(pollInterval);
      
      const interval = setInterval(async () => {
        await refreshStatus();
      }, 2000);
      
      setPollInterval(interval);
    } else {
      if (pollInterval) {
        clearInterval(pollInterval);
        setPollInterval(null);
      }
    }

    return () => {
      if (pollInterval) {
        clearInterval(pollInterval);
      }
    };
  }, [scanStatus.status]);

  const refreshStatus = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await fetch(getFullApiUrl('scan/status'), {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      const data = await response.json();
      setScanStatus(data);
    } catch (error) {
      console.error('Failed to refresh scan status:', error);
    }
  };

  const startScan = async (keywords: string[], maxPages: number = 10, usePrevious: boolean = false) => {
    try {
      const token = localStorage.getItem('token');
      
      const response = await fetch(getFullApiUrl('scan/start'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          keywords,
          max_pages: maxPages,
          use_previous_keywords: usePrevious,
          token
        }),
      });

      if (!response.ok) {
        throw new Error('Scan request failed');
      }

      const data = await response.json();
      if (data.needs_scan !== false) {
        setScanStatus({
          status: 'running',
          message: 'Scan started...',
          keywords: data.keywords || keywords,
          started_at: new Date().toISOString(),
        });
      } else {
        setScanStatus({
          status: 'completed',
          message: data.message || 'Already have updated data for these keywords',
          keywords: data.keywords || keywords,
        });
      }
    } catch (error) {
      console.error('Failed to start scan:', error);
      setScanStatus({
        status: 'error',
        message: error.message || 'Failed to start scan',
      });
    }
  };

  const stopScan = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await fetch(getFullApiUrl('scan/stop'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
      });

      if (!response.ok) {
        throw new Error('Stop scan request failed');
      }

      setScanStatus({
        status: 'idle',
        message: 'Scan stopped',
      });
    } catch (error) {
      console.error('Failed to stop scan:', error);
    }
  };

  const isScanning = scanStatus.status === 'running';

  return (
    <ScanningContext.Provider
      value={{
        scanStatus,
        isScanning,
        startScan,
        stopScan,
        refreshStatus,
      }}
    >
      {children}
    </ScanningContext.Provider>
  );
}

export function useScanning() {
  const context = useContext(ScanningContext);
  if (context === undefined) {
    throw new Error('useScanning must be used within a ScanningProvider');
  }
  return context;
}
