import { useState, useEffect } from 'react';
import { Search, Loader2, CheckCircle, XCircle, Play, RefreshCw, Clock, Tag } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { useToast } from '@/hooks/use-toast';
import { getFullApiUrl } from '@/lib/api-config';

interface ScanStatus {
  status: 'idle' | 'running' | 'completed' | 'error';
  message?: string;
  progress?: string;
  keywords?: string[];
  started_at?: string;
  completed_at?: string;
}



export function ScanPage({ onScanComplete }: { onScanComplete?: () => void }) {
  const [keywords, setKeywords] = useState('');
  const [maxPages, setMaxPages] = useState(10);
  const [scanStatus, setScanStatus] = useState<ScanStatus>({ status: 'idle' });
  const [isPolling, setIsPolling] = useState(false);
  const [recentKeywords, setRecentKeywords] = useState<string[]>([]);
  const [includePreviousKeywords, setIncludePreviousKeywords] = useState(false);
  const { toast } = useToast();
  const quickSuggestions = [
    '📷 camera, cctv, surveillance',
    '💻 laptop, desktop, printer',
    '🌐 networking, switch, router'
  ];
  const keywordCount = keywords.split(',').map(k => k.trim()).filter(k => k.length > 0).length;

  // Load keywords from the backend API
  useEffect(() => {
    const fetchKeywordsFromAPI = async () => {
      try {
        // Get authentication token
        const token = localStorage.getItem('token');
        
        if (!token) {
          // Try to load from localStorage as fallback
          loadKeywordsFromLocalStorage();
          return;
        }
        // Call the keywords list API endpoint
        const apiUrl = getFullApiUrl('keywords/list');
        
        const fetchOptions = {
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
          }
        };
        
        const response = await fetch(apiUrl, fetchOptions);
        
        if (!response.ok) {
          // Try localStorage fallback
          loadKeywordsFromLocalStorage();
          return;
        }
        
        const data = await response.json();
        
        if (data.keywords && Array.isArray(data.keywords)) {
          setRecentKeywords(data.keywords);
          
        } else {
          // API returned success but no keywords data - try localStorage
          loadKeywordsFromLocalStorage();
        }
      } catch (error: any) {
        // Try localStorage fallback on any error
        loadKeywordsFromLocalStorage();
      }
    };
    
    const loadKeywordsFromLocalStorage = () => {
      try {
        const token = localStorage.getItem('token');
        const user = localStorage.getItem('user');
        let userId = null;
        
        if (token && token !== 'demo_token' && user) {
          try {
            userId = JSON.parse(user).id;
          } catch (e) {
            // Silent fail - use fallback
          }
        } else if (token === 'demo_token') {
          userId = 1;
        }
        
        const stored = userId ? localStorage.getItem(`gemRecentKeywords_${userId}`) : localStorage.getItem('gemRecentKeywords');
        if (stored) {
          try {
            const parsed = JSON.parse(stored);
            if (Array.isArray(parsed)) {
              setRecentKeywords(parsed);
            }
          } catch (e) {
            // Silent fail - use empty array
          }
        }
      } catch (error) {
        // Silent fail - use empty array
      }
    };
    
    fetchKeywordsFromAPI();
  }, []);

  // Save keywords to localStorage when scan starts
  const saveKeywordsToStorage = (newKeywords: string[]) => {
    try {
      const token = localStorage.getItem('token');
      const user = localStorage.getItem('user');
      let userId = null;
      
      if (token && token !== 'demo_token' && user) {
        try {
          userId = JSON.parse(user).id;
        } catch (e) {
          // Silent fail - use fallback
        }
      } else if (token === 'demo_token') {
        userId = 1;
      }
      
      // Get existing user-specific keywords from localStorage
      let existingUserKeywords = [];
      if (userId) {
        const existingStr = localStorage.getItem(`gemRecentKeywords_${userId}`);
        if (existingStr) {
          try {
            existingUserKeywords = JSON.parse(existingStr);
          } catch (e) {
            // Silent fail - use empty array
          }
        }
      }
      
      const updatedKeywords = [
        ...new Set([...newKeywords, ...existingUserKeywords]) // Use Set to avoid duplicates
      ];

      setRecentKeywords(updatedKeywords);
      
      if (userId) {
        // Save to user-specific localStorage
        localStorage.setItem(`gemRecentKeywords_${userId}`, JSON.stringify(updatedKeywords));
      } else {
        // Fallback to global localStorage if no user ID
        localStorage.setItem('gemRecentKeywords', JSON.stringify(updatedKeywords));
      }
      

    } catch (error) {
      // Silent fail - localStorage error
    }
  };

  // Poll for scan status when running
  useEffect(() => {
    let interval: NodeJS.Timeout;
    
    if (isPolling) {
      interval = setInterval(async () => {
        try {
          const token = localStorage.getItem('token');
          const response = await fetch(getFullApiUrl('scan/status'), {
            headers: token ? { Authorization: `Bearer ${token}` } : {},
          });
          const data = await response.json();
          setScanStatus(data);
          
          // Provide feedback based on status changes
          if (data.status === 'completed') {
            setIsPolling(false);
            
            // Show more specific completion message based on results
            const completionMessage = data.message || "Bid data has been updated successfully.";
            
            toast({
              title: "Scan Completed",
              description: completionMessage,
            });
            onScanComplete?.();
          } else if (data.status === 'error') {
            setIsPolling(false);
            toast({
              title: "Scan Failed",
              description: data.message || "An error occurred during scanning.",
              variant: "destructive",
            });
          } else if (data.status === 'running' && data.progress) {
            // Show progress updates to user
          }
        } catch (error: any) {
          // Silent fail - connection error handled below
          // Stop polling if there's a connection error
          if (error.message && (error.message.includes('fetch') || error.message.includes('Failed to fetch'))) {
            setIsPolling(false);
            setScanStatus({ status: 'error', message: 'Connection lost to the scanning service.' });
            toast({
              title: "Connection Error",
              description: "Lost connection to the scanning service.",
              variant: "destructive",
            });
          }
        }
      }, 2000);
    }
    
    return () => clearInterval(interval);
  }, [isPolling, toast, onScanComplete]);

  const startScan = async () => {
    const keywordList = keywords.split(',').map(k => k.trim()).filter(k => k.length > 0);
    
    if (keywordList.length === 0 && !includePreviousKeywords) {
      toast({
        title: "Keywords Required",
        description: "Please enter at least one keyword to scan or check 'Include previously scanned keywords'.",
        variant: "destructive",
      });
      return;
    }

    // Provide immediate feedback to user
    const scanningKeywords = includePreviousKeywords ? 
      [...keywordList, 'previously scanned keywords'] : 
      keywordList;
    
    setScanStatus({ 
      status: 'running', 
      message: `Starting scan for: ${scanningKeywords.join(', ')}`, 
      keywords: scanningKeywords,
      progress: 'Initializing scan...'
    });
    
    toast({
      title: "Scan Initializing",
      description: `Starting scan for: ${scanningKeywords.join(', ')} (${maxPages} pages each)`
    });
    
    // Get authentication token
    const token = localStorage.getItem('token');
    
    try {
      const response = await fetch(getFullApiUrl('scan/start'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ 
          keywords: keywordList, 
          max_pages: maxPages, 
          use_previous_keywords: includePreviousKeywords,
          token: token  // Include authentication token
        }),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || errorData.message || `HTTP error! status: ${response.status}`;
        throw new Error(errorMessage);
      }

      const data = await response.json();
      
      // Check if scan is needed or if data is already up-to-date
      if (data.needs_scan === false) {
        toast({
          title: "Up-to-date",
          description: "Already have updated data for these keywords",
          variant: "default",
        });
        setScanStatus({ status: 'completed', message: 'Already have updated data for these keywords' });
        return;
      }
      
      setScanStatus({ 
        status: 'running', 
        message: 'Scan in progress...', 
        keywords: data.keywords || keywordList, 
        progress: 'Browser initialized, starting keyword scan'
      });
      setIsPolling(true);
      
      // Save keywords to localStorage
      saveKeywordsToStorage(data.keywords || keywordList);
      
      toast({
        title: "Scan Started",
        description: `Scanning ${data.keywords?.length || keywordList.length} keywords: ${(data.keywords || keywordList).join(', ')}`,
      });
    } catch (error: any) {
      let errorMessage = "Could not connect to Python API. Make sure it's running on localhost:8000";
      
      if (error.message && error.message.includes('pibluc')) {
        errorMessage = "Python backend error: Missing required module. Please check the backend setup.";
      } else if (error.message) {
        errorMessage = error.message;
      }
      
      toast({
        title: "Scan Error",
        description: errorMessage,
        variant: "destructive",
      });
      
      // Reset scan status on error
      setScanStatus({ status: 'idle', message: '', keywords: [] });
      setIsPolling(false);
    }
  };

  // Function to handle clicking a recent keyword
  const handleRecentKeywordClick = (keyword: string) => {
    if (keywords.includes(keyword)) {
      // If keyword is already in the input, don't add it again
      return;
    }
    
    // Add to existing keywords
    const newKeywords = keywords ? `${keywords}, ${keyword}` : keyword;
    setKeywords(newKeywords);
  };

  const getStatusBadge = () => {
    switch (scanStatus.status) {
      case 'running':
        return <Badge className="bg-warning text-warning-foreground"><Loader2 className="h-3 w-3 mr-1 animate-spin" /> Running</Badge>;
      case 'completed':
        return <Badge className="bg-success text-success-foreground"><CheckCircle className="h-3 w-3 mr-1" /> Completed</Badge>;
      case 'error':
        return <Badge variant="destructive"><XCircle className="h-3 w-3 mr-1" /> Error</Badge>;
      default:
        return <Badge className="bg-muted text-muted-foreground text-xs rounded-full px-2 py-0.5 hover:bg-muted">Idle</Badge>;
    }
  };

  return (
    <div className="max-w-6xl mx-auto p-3 sm:p-4 md:p-6 space-y-4 sm:space-y-5 md:space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-foreground">Keyword Scan</h1>
        <p className="mt-1 text-sm text-muted-foreground">Trigger GeM bid scanning with custom keywords</p>
      </div>

      {/* Scan Configuration */}
      <Card className="rounded-xl border border-border bg-card p-6">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Search className="h-5 w-5" />
            Scan Configuration
          </CardTitle>
          <CardDescription>
            Enter keywords to search for bids on the GeM portal
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <label className="text-sm font-medium mb-2 block">Keywords (comma separated)</label>
            <div className="mb-3 space-y-2">
              <p className="text-xs text-muted-foreground">Quick suggestions:</p>
              <div className="flex flex-wrap gap-2">
                {quickSuggestions.map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    onClick={() => setKeywords(suggestion.replace(/^[^\s]+\s*/, ''))}
                    disabled={scanStatus.status === 'running'}
                    className="rounded-full bg-muted px-3 py-1 text-xs transition-colors hover:bg-primary/10 cursor-pointer disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
            <textarea
              placeholder="camera, cctv, surveillance, hardware..."
              value={keywords}
              onChange={(e) => setKeywords(e.target.value)}
              disabled={scanStatus.status === 'running'}
              className="min-h-[80px] w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
            />
            <p className="mt-2 text-xs text-muted-foreground">{keywordCount} keywords entered</p>
          </div>
          
          {/* Guidance text for sellers */}
          <div className="border-l-4 border-blue-400 bg-blue-50 p-3 text-xs text-muted-foreground">
            <div>
              <p className="font-medium mb-1 text-foreground">Tip:</p>
              <p>Use keywords related to the category of products or services you sell on GeM. For example, if you sell CCTV or networking hardware, use keywords like 'camera', 'cctv', 'network switch', or 'surveillance'.</p>
              <p className="mt-1">Scanning unrelated keywords may return irrelevant bids.</p>
            </div>
          </div>
          
          <div>
            <label className="text-sm font-medium mb-2 block">Max Pages per Keyword</label>
            <input
              type="number"
              min={1}
              max={100}
              value={maxPages}
              onChange={(e) => setMaxPages(Number(e.target.value))}
              disabled={scanStatus.status === 'running'}
              className="w-32 rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
            />
            <p className="mt-2 text-xs text-muted-foreground">Higher pages = more bids found, but slower scan</p>
          </div>
          
          <div className="flex items-start sm:items-center gap-2">
            <input
              type="checkbox"
              id="include-previous-keywords"
              checked={includePreviousKeywords}
              onChange={(e) => setIncludePreviousKeywords(e.target.checked)}
              disabled={scanStatus.status === 'running'}
              className="h-4 w-4 text-primary focus:ring-primary border-input rounded"
            />
            <label htmlFor="include-previous-keywords" className="text-sm font-medium leading-snug peer-disabled:cursor-not-allowed peer-disabled:opacity-70">
              Include previously scanned keywords
            </label>
          </div>

          <div className="flex flex-col sm:flex-row gap-3">
            <Button 
              onClick={startScan} 
              disabled={scanStatus.status === 'running'}
              className="w-full shadow-sm sm:w-auto sm:min-w-[140px]"
            >
              {scanStatus.status === 'running' ? (
                <>
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                  Scanning...
                </>
              ) : (
                <>
                  <Play className="h-4 w-4 mr-2" />
                  Start Scan
                </>
              )}
            </Button>
            
            <Button 
              onClick={() => {
                setIncludePreviousKeywords(true);
                setKeywords('');
                startScan();
              }}
              disabled={scanStatus.status === 'running'}
              variant="ghost"
              className="w-full border border-border sm:w-auto"
            >
              <RefreshCw className="h-4 w-4 mr-2" />
              Scan using previous keywords
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Scan Status */}
      <Card className="rounded-xl border border-border bg-card">
        <CardHeader>
          <CardTitle className="flex items-center justify-between">
            <span>Scan Status</span>
            {getStatusBadge()}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {scanStatus.status === 'idle' && (
            <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-muted/30 px-4 py-8 text-center">
              <Clock className="h-8 w-8 text-muted-foreground" />
              <p className="mt-3 text-sm font-medium text-foreground">No scan running</p>
              <p className="mt-1 text-xs text-muted-foreground">Configure keywords above and click Start Scan</p>
            </div>
          )}
          
          {scanStatus.status === 'running' && (
            <div className="space-y-3">
              <div className="flex items-center gap-2">
                <Loader2 className="h-5 w-5 animate-spin text-primary" />
                <span>{scanStatus.progress || 'Scanning GeM portal...'}</span>
              </div>
              {scanStatus.keywords && (
                <div className="flex flex-wrap gap-2">
                  {scanStatus.keywords.map(kw => (
                    <Badge key={kw} variant="outline">{kw}</Badge>
                  ))}
                </div>
              )}
            </div>
          )}
          
          {scanStatus.status === 'completed' && (
            <div className="space-y-2">
              <p className="text-success flex items-center gap-2">
                <CheckCircle className="h-5 w-5" />
                Scan completed successfully!
              </p>
              {scanStatus.message && <p className="text-sm text-muted-foreground">{scanStatus.message}</p>}
            </div>
          )}
          
          {scanStatus.status === 'error' && (
            <div className="space-y-2">
              <p className="text-destructive flex items-center gap-2">
                <XCircle className="h-5 w-5" />
                Scan failed
              </p>
              {scanStatus.message && <p className="text-sm text-muted-foreground">{scanStatus.message}</p>}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Previously Used Keywords */}
      {recentKeywords.length > 0 && (
        <Card className="rounded-xl border border-border bg-card p-4">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Tag className="h-4 w-4 text-muted-foreground" />
              Previously Used Keywords
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2">
              {recentKeywords.map((keyword, index) => (
                <button
                  key={index}
                  type="button"
                  className="rounded-full bg-muted px-3 py-1 text-xs transition-colors hover:bg-primary/10 cursor-pointer"
                  onClick={() => handleRecentKeywordClick(keyword)}
                >
                  {keyword}
                </button>
              ))}
            </div>
            <p className="mt-2 text-xs text-muted-foreground">Click any keyword to add it to your scan</p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
