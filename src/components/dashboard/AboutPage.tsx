import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

export function AboutPage() {
  return (
    <div className="animate-fade-in max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">About GeM Bid Pricing Assistant</h1>
          <p className="page-subtitle">Understanding how this tool works</p>
        </div>
      </div>

      {/* What this tool does */}
      <Card>
        <CardHeader>
          <CardTitle>What This Tool Does</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="space-y-2 text-muted-foreground">
            <li className="flex items-start">
              <span className="mr-2 text-primary">•</span>
              Shows historical contract price references based on past publicly available GeM contract data
            </li>
            <li className="flex items-start">
              <span className="mr-2 text-primary">•</span>
              Helps sellers understand market price ranges for similar products
            </li>
            <li className="flex items-start">
              <span className="mr-2 text-primary">•</span>
              Provides reference data to inform pricing decisions
            </li>
          </ul>
        </CardContent>
      </Card>

      {/* What this tool does NOT do */}
      <Card>
        <CardHeader>
          <CardTitle>What This Tool Does NOT Do</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="space-y-2 text-muted-foreground">
            <li className="flex items-start">
              <span className="mr-2 text-destructive">•</span>
              Does NOT submit bids on your behalf
            </li>
            <li className="flex items-start">
              <span className="mr-2 text-destructive">•</span>
              Does NOT connect to GeM accounts or access private data
            </li>
            <li className="flex items-start">
              <span className="mr-2 text-destructive">•</span>
              Does NOT recommend specific prices to use
            </li>
            <li className="flex items-start">
              <span className="mr-2 text-destructive">•</span>
              Does NOT guarantee winning orders or outcomes
            </li>
          </ul>
        </CardContent>
      </Card>

      {/* How prices are shown */}
      <Card>
        <CardHeader>
          <CardTitle>How Prices Are Shown</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="space-y-2 text-muted-foreground">
            <li className="flex items-start">
              <span className="mr-2 text-primary">•</span>
              Based on recent similar contracts from publicly available GeM data
            </li>
            <li className="flex items-start">
              <span className="mr-2 text-primary">•</span>
              Limited sample for speed and relevance
            </li>
            <li className="flex items-start">
              <span className="mr-2 text-primary">•</span>
              Prices shown are reference only and not recommendations
            </li>
          </ul>
        </CardContent>
      </Card>

      {/* Data source transparency */}
      <Card>
        <CardHeader>
          <CardTitle>Data Source Transparency</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="space-y-2 text-muted-foreground">
            <li className="flex items-start">
              <span className="mr-2 text-primary">•</span>
              Publicly available contract information from GeM
            </li>
            <li className="flex items-start">
              <span className="mr-2 text-primary">•</span>
              No private or seller-specific data is used
            </li>
            <li className="flex items-start">
              <span className="mr-2 text-primary">•</span>
              No official GeM API or database integration
            </li>
          </ul>
        </CardContent>
      </Card>

      {/* Disclaimer */}
      <Card className="border-destructive/50 bg-destructive/5">
        <CardHeader>
          <CardTitle className="text-destructive">Disclaimer</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-destructive font-medium">
            Prices shown are for reference only based on past publicly available contracts.
            Final bid pricing and bidding decisions are entirely the seller's responsibility.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}