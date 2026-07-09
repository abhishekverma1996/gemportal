import React, { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';
import { Search, Calendar, MapPin, FileText, Clock, AlertCircle } from 'lucide-react';
import { getFullApiUrl } from '@/lib/api-config';

interface BidDetails {
  bid_no: string;
  keyword: string;
  score: number;
  why_relevant: string;
  end_date: string;
  document_link: string;
  bid_end_datetime: string;
  ministry_state_name: string;
  department_name: string;
  organisation_name: string;
  office_name: string;
  total_quantity: string;
  item_category: string;
  bid_status: string;
  extension_count: number;
  verification_status: string;
  last_seen_date: string;
  consignee_city: string;
  eligible_seller_types: string;
  seller_restriction_reason: string;
  seller_type_confidence: string;
  specification_document: string;
  boq_detail_document: string;
  buyer_added_bid_specific_atc: string;
  bid_opening_datetime: string;
}

export default function SingleBidSearch() {
  const [bidNumber, setBidNumber] = useState('');
  const [bidDetails, setBidDetails] = useState<BidDetails | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSearch = async () => {
    const trimmedBidNumber = bidNumber.trim();

    if (!trimmedBidNumber) {
      setError('Please enter a bid number');
      return;
    }

    setLoading(true);
    setError('');
    
    try {
      // Get authentication token
      const token = localStorage.getItem('token');
      
      // Show scanning message
      setError('');
      setLoading(true);
      
      // Call scan endpoint with the bid number as keyword
      const scanResponse = await fetch(getFullApiUrl('scan/start'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ 
          keywords: [trimmedBidNumber], // Send full bid number as keyword
          max_pages: 10,
          use_previous_keywords: false,
          token: token  // Include authentication token
        }),
      });

      if (!scanResponse.ok) {
        throw new Error('Scan request failed');
      }

      // Wait for scan to complete by polling status
      let scanStatus;
      do {
        // Update status message while scanning
        setError('Scanning GeM for bid details...');
        await new Promise(resolve => setTimeout(resolve, 2000)); // Wait 2 seconds
        const statusResponse = await fetch(getFullApiUrl('scan/status'), {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });
        if (!statusResponse.ok) {
          throw new Error(`Status check failed with status: ${statusResponse.status}`);
        }
        scanStatus = await statusResponse.json();
      } while (scanStatus.status === 'running');

      if (scanStatus.status === 'error') {
        throw new Error(scanStatus.message || 'Scan failed');
      }

      // Now fetch the updated bid details
      // First try to get from all bids - fetch all pages
      let allBidsFound = false;
      let allBidsPage = 1;
      
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      
      // Get total count from first page to know how many pages to fetch
      const firstAllBidsResponse = await fetch(getFullApiUrl('api/data/all-bids?page=1&limit=100'), {
        headers
      });
      if (firstAllBidsResponse.ok) {
        if (!firstAllBidsResponse.headers.get('content-type')?.includes('application/json')) {
          throw new Error('Invalid response format from all-bids endpoint');
        }
        const firstAllBidsData = await firstAllBidsResponse.json();
        const totalCount = firstAllBidsData.count || 0;
        
        // Check first page
        const firstAllBidsList = Array.isArray(firstAllBidsData) ? firstAllBidsData : firstAllBidsData.data || [];
        const foundBid = firstAllBidsList.find((bid: any) => bid['Bid No'] === trimmedBidNumber);
        if (foundBid) {
          setBidDetails(foundBid);
          return;
        }
        
        // Calculate total pages
        const totalPages = Math.ceil(totalCount / 100);
        
        // Continue to remaining pages if not found in first page
        for (allBidsPage = 2; allBidsPage <= totalPages; allBidsPage++) {
          const allBidsResponse = await fetch(getFullApiUrl(`api/data/all-bids?page=${allBidsPage}&limit=100`), {
            headers
          });
          if (allBidsResponse.ok) {
            if (!allBidsResponse.headers.get('content-type')?.includes('application/json')) {
              throw new Error('Invalid response format from all-bids endpoint');
            }
            const allBidsPageData = await allBidsResponse.json();
            const allBidsPageList = Array.isArray(allBidsPageData) ? allBidsPageData : allBidsPageData.data || [];
            const foundBid = allBidsPageList.find((bid: any) => bid['Bid No'] === trimmedBidNumber);
            if (foundBid) {
              setBidDetails(foundBid);
              allBidsFound = true;
              return;
            }
          }
        }
      }

      // If not found in all bids, try relevant bids - fetch all pages
      let relevantBidsPage = 1;
      
      // Get total count from first page to know how many pages to fetch
      const firstRelevantResponse = await fetch(getFullApiUrl('api/data/relevant-bids?page=1&limit=100'), {
        headers
      });
      if (firstRelevantResponse.ok) {
        if (!firstRelevantResponse.headers.get('content-type')?.includes('application/json')) {
          throw new Error('Invalid response format from relevant-bids endpoint');
        }
        const firstRelevantData = await firstRelevantResponse.json();
        const totalRelevantCount = firstRelevantData.count || 0;
        
        // Check first page
        const firstRelevantList = Array.isArray(firstRelevantData) ? firstRelevantData : firstRelevantData.data || [];
        const foundBid = firstRelevantList.find((bid: any) => bid['Bid No'] === trimmedBidNumber);
        if (foundBid) {
          setBidDetails(foundBid);
          return;
        }
        
        // Calculate total pages
        const totalRelevantPages = Math.ceil(totalRelevantCount / 100);
        
        // Continue to remaining pages if not found in first page
        for (relevantBidsPage = 2; relevantBidsPage <= totalRelevantPages; relevantBidsPage++) {
          const relevantResponse = await fetch(getFullApiUrl(`api/data/relevant-bids?page=${relevantBidsPage}&limit=100`), {
            headers
          });
          if (relevantResponse.ok) {
            if (!relevantResponse.headers.get('content-type')?.includes('application/json')) {
              throw new Error('Invalid response format from relevant-bids endpoint');
            }
            const relevantBidsPageData = await relevantResponse.json();
            const relevantBidsPageList = Array.isArray(relevantBidsPageData) ? relevantBidsPageData : relevantBidsPageData.data || [];
            const foundBid = relevantBidsPageList.find((bid: any) => bid['Bid No'] === trimmedBidNumber);
            if (foundBid) {
              setBidDetails(foundBid);
              return;
            }
          }
        }
      }

      setError('Bid not found after scan');
    } catch (err) {
      setError(err.message || 'Failed to scan bid');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status.toLowerCase()) {
      case 'new': return 'bg-success/10 text-success';
      case 'extended': return 'bg-primary/10 text-primary';
      case 'expired': return 'bg-destructive/10 text-destructive';
      default: return 'bg-muted text-muted-foreground';
    }
  };

  const getVerificationColor = (status: string) => {
    switch (status.toLowerCase()) {
      case 'verified': return 'bg-success/10 text-success';
      case 'pending verification': return 'bg-warning/10 text-warning';
      default: return 'bg-muted text-muted-foreground';
    }
  };

  return (
    <div className="p-3 sm:p-4 md:p-6">
      <div className="max-w-4xl mx-auto">
        <Card className="mb-6">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Search className="h-5 w-5" />
              Single Bid Search
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-col sm:flex-row gap-3 sm:gap-4">
              <Input
                placeholder="Enter Bid Number (e.g., GEM/2025/B/6984866)"
                value={bidNumber}
                onChange={(e) => setBidNumber(e.target.value)}
                onKeyPress={(e) => e.key === 'Enter' && handleSearch()}
                className="flex-1"
              />
              <Button 
                onClick={handleSearch} 
                disabled={loading}
                className="w-full sm:w-auto min-w-[120px]"
              >
                {loading ? 'Searching...' : 'Search'}
              </Button>
            </div>
            {error && (
              <div className="mt-4 p-3 bg-destructive/5 border border-destructive/20 rounded-md flex items-center gap-2 text-destructive">
                <AlertCircle className="h-4 w-4" />
                {error}
              </div>
            )}
          </CardContent>
        </Card>

        {bidDetails && (
          <Card>
            <CardHeader>
              <CardTitle className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <span>Bid Details: {bidDetails.bid_no || bidDetails['Bid No']}</span>
                <div className="flex flex-wrap gap-2">
                  <Badge className={getStatusColor(bidDetails.bid_status || bidDetails['Bid Status'] || 'New')}>
                    Status: {bidDetails.bid_status || bidDetails['Bid Status'] || 'New'}
                  </Badge>
                  <Badge className={getVerificationColor(bidDetails.verification_status || bidDetails['Verification Status'] || 'Verified')}>
                    {bidDetails.verification_status || bidDetails['Verification Status'] || 'Verified'}
                  </Badge>
                </div>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              {/* Basic Info */}
              <div>
                <h3 className="text-lg font-semibold mb-3 flex items-center gap-2 text-foreground">
                  <FileText className="h-5 w-5" />
                  Basic Information
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <p className="text-sm text-muted-foreground">Keyword</p>
                    <p className="font-medium">{bidDetails.keyword || bidDetails['Keyword'] || 'N/A'}</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Score</p>
                    <p className="font-medium">{bidDetails.score || bidDetails['Score'] || 0}</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Relevance</p>
                    <p className="font-medium">{bidDetails.why_relevant || bidDetails['Why Relevant'] || 'N/A'}</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Extension Count</p>
                    <p className="font-medium">{bidDetails.extension_count || bidDetails['Extension Count'] || 0}</p>
                  </div>
                </div>
              </div>

              <Separator />

              {/* Dates */}
              <div>
                <h3 className="text-lg font-semibold mb-3 flex items-center gap-2 text-foreground">
                  <Calendar className="h-5 w-5" />
                  Important Dates
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <p className="text-sm text-muted-foreground">End Date</p>
                    <p className="font-medium">{bidDetails.end_date || bidDetails['End Date'] || 'N/A'}</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Bid End DateTime</p>
                    <p className="font-medium">{bidDetails.bid_end_datetime || bidDetails['Bid End Date/Time'] || 'N/A'}</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Last Seen Date</p>
                    <p className="font-medium">{bidDetails.last_seen_date || bidDetails['Last Seen Date'] || 'N/A'}</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Bid Opening Date</p>
                    <p className="font-medium">{bidDetails.bid_opening_datetime || bidDetails['Bid Opening Date/Time'] || 'N/A'}</p>
                  </div>
                </div>
              </div>

              <Separator />

              {/* Location */}
              <div>
                <h3 className="text-lg font-semibold mb-3 flex items-center gap-2 text-foreground">
                  <MapPin className="h-5 w-5" />
                  Location Details
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <p className="text-sm text-muted-foreground">Consignee City</p>
                    <p className="font-medium">{bidDetails.consignee_city || 'N/A'}</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">State</p>
                    <p className="font-medium">{bidDetails.ministry_state_name || bidDetails['Ministry/State Name'] || 'N/A'}</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Department</p>
                    <p className="font-medium">{bidDetails.department_name || bidDetails['Department Name'] || 'N/A'}</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Office</p>
                    <p className="font-medium">{bidDetails.office_name || bidDetails['Office Name'] || 'N/A'}</p>
                  </div>
                </div>
              </div>

              <Separator />

              {/* Documents */}
              <div>
                <h3 className="text-lg font-semibold mb-3 text-foreground">Document Links</h3>
                <div className="space-y-2">
                  {bidDetails.document_link || bidDetails['Document Link'] ? (
                    <div>
                      <p className="text-sm text-muted-foreground">Main Document</p>
                      <a 
                        href={bidDetails.document_link || bidDetails['Document Link']} 
                        target="_blank" 
                        rel="noopener noreferrer"
                        className="text-primary hover:underline"
                      >
                        View Document
                      </a>
                    </div>
                  ) : null}
                  
                  {bidDetails.specification_document ? (
                    <div>
                      <p className="text-sm text-muted-foreground">Specification Document</p>
                      <a 
                        href={bidDetails.specification_document} 
                        target="_blank" 
                        rel="noopener noreferrer"
                        className="text-primary hover:underline"
                      >
                        View Specification
                      </a>
                    </div>
                  ) : null}
                  
                  {bidDetails.boq_detail_document ? (
                    <div>
                      <p className="text-sm text-muted-foreground">BOQ Document</p>
                      <a 
                        href={bidDetails.boq_detail_document} 
                        target="_blank" 
                        rel="noopener noreferrer"
                        className="text-primary hover:underline"
                      >
                        View BOQ
                      </a>
                    </div>
                  ) : null}
                </div>
              </div>

              <Separator />

              {/* Seller Info */}
              <div>
                <h3 className="text-lg font-semibold mb-3">Seller Information</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <p className="text-sm text-muted-foreground">Eligible Seller Types</p>
                    <p className="font-medium">{bidDetails.eligible_seller_types || 'N/A'}</p>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Seller Confidence</p>
                    <p className="font-medium">{bidDetails.seller_type_confidence || 'N/A'}</p>
                  </div>
                  <div className="md:col-span-2">
                    <p className="text-sm text-muted-foreground">Restriction Reason</p>
                    <p className="font-medium">{bidDetails.seller_restriction_reason || 'N/A'}</p>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
