import React from 'react';
import { useScanning } from '@/contexts/ScanningContext';
import { Badge } from '@/components/ui/badge';
import { Loader2, CheckCircle, AlertCircle, Activity } from 'lucide-react';

export function ScanningIndicator() {
  const { scanStatus, isScanning } = useScanning();

  if (scanStatus.status === 'idle') {
    return null;
  }

  return (
    <div className="fixed bottom-4 right-4 z-50">
      <div className="bg-primary text-primary-foreground px-4 py-3 rounded-lg shadow-lg flex items-center gap-2 max-w-sm">
        {scanStatus.status === 'running' ? (
          <Activity className="h-4 w-4 animate-pulse" />
        ) : scanStatus.status === 'completed' ? (
          <CheckCircle className="h-4 w-4" />
        ) : (
          <AlertCircle className="h-4 w-4" />
        )}
        <div className="flex-1 min-w-0">
          <div className="font-medium truncate">
            {scanStatus.status === 'running' ? 'Scanning in progress' : 
             scanStatus.status === 'completed' ? 'Scan completed' : 
             'Scan error'}
          </div>
          <div className="text-xs opacity-90 truncate">
            {scanStatus.progress ? scanStatus.progress : 
              (scanStatus.keywords && scanStatus.keywords.length > 0
                ? `Keywords: ${scanStatus.keywords.slice(0, 2).join(', ')}${scanStatus.keywords.length > 2 ? '...' : ''}`
                : 'Processing bids...')}
          </div>
        </div>
        {scanStatus.status === 'running' && <Loader2 className="h-4 w-4 animate-spin ml-2" />}
      </div>
    </div>
  );
}

export function ScanningStatusBadge() {
  const { scanStatus, isScanning } = useScanning();

  if (scanStatus.status !== 'running') {
    return null;
  }

  return (
    <Badge variant="default" className="bg-primary hover:bg-primary/90">
      <Activity className="h-3 w-3 mr-1 animate-pulse" />
      Scanning...
    </Badge>
  );
}