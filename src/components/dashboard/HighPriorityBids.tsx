import React from 'react';
import { Calendar, MapPin, Building2, Target, ExternalLink, Download } from 'lucide-react';
import type { AllBid, MasterBid } from '@/types/bid';

interface HighPriorityBidsProps {
  bids: (AllBid | MasterBid)[];
  onBidClick?: (bidNo: string) => void;
}

// Match Score Badge Component
const MatchScoreBadge = ({ score }: { score: number }) => {
  let bgColor = 'bg-muted text-muted-foreground';
  
  if (score >= 80) {
    bgColor = 'bg-success/10 text-success';
  } else if (score >= 50) {
    bgColor = 'bg-warning/10 text-warning';
  } else if (score >= 20) {
    bgColor = 'bg-destructive/10 text-destructive';
  }

  return (
    <span className={`inline-flex items-center px-3 py-1 rounded-full text-sm font-semibold ${bgColor} transition-theme`}>
      {score}%
    </span>
  );
};

// Countdown Timer Component
const CountdownTimer = ({ endDate }: { endDate: string }) => {
  const parseGemDeadline = (dateString: string): Date | null => {
    if (!dateString || dateString === 'N/A') return null;
    try {
      const [datePart, timePartRaw, meridiemRaw] = dateString.trim().split(/\s+/);
      const dateBits = datePart?.split('-');
      if (!dateBits || dateBits.length !== 3) return null;

      const day = Number(dateBits[0]);
      const month = Number(dateBits[1]);
      const year = Number(dateBits[2]);
      if (!day || !month || !year) return null;

      let hours = 23;
      let minutes = 59;
      let seconds = 59;

      if (timePartRaw) {
        const timeBits = timePartRaw.split(':').map(Number);
        hours = Number.isFinite(timeBits[0]) ? timeBits[0] : 23;
        minutes = Number.isFinite(timeBits[1]) ? timeBits[1] : 59;
        seconds = Number.isFinite(timeBits[2]) ? timeBits[2] : 0;

        const meridiem = (meridiemRaw || '').toUpperCase();
        if (meridiem === 'PM' && hours < 12) hours += 12;
        if (meridiem === 'AM' && hours === 12) hours = 0;
      }

      return new Date(year, month - 1, day, hours, minutes, seconds);
    } catch {
      return null;
    }
  };

  const calculateDaysLeft = (dateString: string) => {
    const endDateObj = parseGemDeadline(dateString);
    if (!endDateObj) return null;
    const today = new Date();
    const diffTime = endDateObj.getTime() - today.getTime();
    return Math.ceil(diffTime / (1000 * 60 * 60 * 24));
  };

  const daysLeft = calculateDaysLeft(endDate);
  
  if (daysLeft === null) return <span className="text-muted-foreground text-sm">N/A</span>;

  const isExpired = daysLeft <= 0;
  const toneClass = isExpired
    ? 'bg-destructive text-destructive-foreground'
    : daysLeft <= 7
      ? 'bg-orange-500 text-white'
      : 'bg-orange-500 text-white';

  return (
    <div className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold shadow-md ${toneClass}`}>
      <Calendar className="h-4 w-4" />
      {isExpired ? 'Expired' : `${daysLeft} Days Left`}
    </div>
  );
};

export function HighPriorityBids({ bids, onBidClick }: HighPriorityBidsProps) {
  // Filter out expired bids and take top 6
  const filteredBids = bids
    .filter(bid => (bid as any).bidStatus?.toLowerCase() !== 'expired')
    .slice(0, 6);

  if (filteredBids.length === 0) {
    return (
      <div className="bg-card rounded-2xl border border-border transition-theme">
        <div className="p-4 sm:p-5 md:p-6 border-b border-border transition-theme">
          <h2 className="text-xl font-bold text-foreground">High Priority Bids</h2>
          <p className="text-muted-foreground mt-1">Based on your keywords and match scores</p>
        </div>
        <div className="p-6 sm:p-8 md:p-12 text-center">
          <div className="bg-muted rounded-full w-16 h-16 flex items-center justify-center mx-auto mb-4 transition-theme">
            <Target className="h-8 w-8 text-muted-foreground" />
          </div>
          <h3 className="text-lg font-semibold text-foreground mb-2">No high priority bids found</h3>
          <p className="text-muted-foreground">Start by setting up your keywords to find relevant bids</p>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-card rounded-2xl border border-border transition-theme">
      <div className="p-4 sm:p-5 md:p-6 border-b border-border transition-theme">
        <h2 className="text-xl font-bold text-foreground">High Priority Bids</h2>
        <p className="text-muted-foreground mt-1">Based on your keywords and match scores</p>
      </div>
      
      <div className="p-4 sm:p-5 md:p-6 space-y-4">
        {filteredBids.map((bid, index) => (
          <div 
            key={`${bid.bidNo}-${index}`}
            className="border border-border rounded-xl p-3 hover:border-primary hover:shadow-md transition-all duration-200 cursor-pointer group transition-theme"
            onClick={() => onBidClick?.(bid.bidNo)}
          >
            <div className="flex flex-col gap-3">
              <div className="flex-1">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2 sm:gap-3">
                  <div className="flex flex-wrap items-center gap-2 sm:gap-3">
                    <h3 className="text-base sm:text-lg font-bold text-foreground group-hover:text-primary transition-colors transition-theme break-all">
                      {bid.bidNo}
                    </h3>
                    <MatchScoreBadge score={bid.score} />
                  </div>
                </div>
                
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  <div className="flex min-w-0 items-start gap-2 md:col-span-2">
                    <Building2 className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
                    <div className="min-w-0 flex-1">
                      <p className="text-xs text-muted-foreground uppercase tracking-wide">Ministry / City</p>
                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-medium text-foreground">
                        <span className="min-w-0 truncate">
                          {'ministryStateName' in bid ? bid.ministryStateName : 'N/A'}
                        </span>
                        <span className="inline-flex min-w-0 items-center gap-1 text-muted-foreground">
                          <MapPin className="h-3.5 w-3.5 shrink-0" />
                          <span className="truncate">
                            {'consigneeCity' in bid ? bid.consigneeCity : 'N/A'}
                          </span>
                        </span>
                      </div>
                    </div>
                  </div>
                  
                  <div className="flex items-center gap-2">
                    <Target className="h-4 w-4 text-muted-foreground" />
                    <div className="min-w-0">
                      <p className="text-xs text-muted-foreground uppercase tracking-wide">Category</p>
                      <p
                        className="truncate font-medium text-primary"
                        title={'itemCategory' in bid ? bid.itemCategory : 'N/A'}
                      >
                        {'itemCategory' in bid ? bid.itemCategory : 'N/A'}
                      </p>
                    </div>
                  </div>
                  
                  <div className="flex items-center gap-2">
                    <Calendar className="h-4 w-4 text-muted-foreground" />
                    <div>
                      <p className="text-xs text-muted-foreground uppercase tracking-wide">Deadline</p>
                      <p className="font-medium text-foreground">
                        {bid.endDate}
                      </p>
                      <div className="mt-2">
                        <CountdownTimer endDate={bid.endDate} />
                      </div>
                    </div>
                  </div>
                </div>
              </div>
              
              <div className="flex w-full flex-col gap-2 border-t border-border pt-3 sm:flex-row sm:items-center sm:justify-end">
                <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onBidClick?.(bid.bidNo);
                    }}
                    className="flex w-full items-center justify-center gap-2 px-4 py-2 bg-primary text-primary-foreground rounded-lg hover:bg-primary/90 transition-colors font-medium text-sm transition-theme sm:w-auto"
                  >
                    View Details
                    <ExternalLink className="h-4 w-4" />
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      if (!bid.documentLink) return;
                      const link = document.createElement('a');
                      link.href = bid.documentLink;
                      link.download = `Bid_${bid.bidNo}.pdf`;
                      link.target = '_blank';
                      document.body.appendChild(link);
                      link.click();
                      document.body.removeChild(link);
                    }}
                    className="flex w-full items-center justify-center gap-2 px-4 py-2 border border-secondary/60 bg-secondary text-secondary-foreground rounded-lg hover:bg-secondary/85 transition-colors font-semibold text-sm sm:w-auto"
                  >
                    Download Bid
                    <Download className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
