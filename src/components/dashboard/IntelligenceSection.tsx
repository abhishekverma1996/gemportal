import React from 'react';
import { 
  LineChart, 
  Line, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  ResponsiveContainer,
  BarChart,
  Bar
} from 'recharts';
import { TrendingUp, BarChart3 } from 'lucide-react';

// Generate trend data from actual bids
const generateTrendData = (bids: any[]) => {
  const today = new Date();
  const trendData = [];
  
  // Get last 7 days of data
  for (let i = 6; i >= 0; i--) {
    const date = new Date(today);
    date.setDate(date.getDate() - i);
    
    const dayName = date.toLocaleDateString('en-US', { weekday: 'short' });
    const dateString = `${date.getDate().toString().padStart(2, '0')}-${(date.getMonth() + 1).toString().padStart(2, '0')}-${date.getFullYear()}`;
    
    // Count bids for this date
    const bidCount = bids.filter(bid => {
      const lastSeen = bid.lastSeenDate || '';
      return lastSeen.toString().trim() === dateString;
    }).length;
    
    trendData.push({ day: dayName, bids: bidCount });
  }
  
  return trendData;
};

// Generate category data from actual bids
const generateCategoryData = (bids: any[]) => {
  const categoryCounts: Record<string, number> = {};
  
  bids.forEach(bid => {
    const category = bid.itemCategory || 'Uncategorized';
    if (category && category !== 'N/A') {
      categoryCounts[category] = (categoryCounts[category] || 0) + 1;
    }
  });
  
  // Sort by count and take top 5
  const sortedCategories = Object.entries(categoryCounts)
    .sort(([,a], [,b]) => b - a)
    .slice(0, 5);
  
  // Assign colors
  const colors = ['#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6'];
  
  return sortedCategories.map(([name, value], index) => ({
    name,
    value,
    color: colors[index % colors.length]
  }));
};

const CustomTooltip = ({ active, payload, label }: any) => {
  if (active && payload && payload.length) {
    return (
      <div className="bg-card p-3 border border-border rounded-lg shadow-lg transition-theme">
        <p className="font-medium text-foreground">{label}</p>
        <p className="text-primary">Bids: {payload[0].value}</p>
      </div>
    );
  }
  return null;
};

const CategoryBar = ({ name, value, maxValue, color }: { 
  name: string; 
  value: number; 
  maxValue: number;
  color: string;
}) => {
  const percentage = (value / maxValue) * 100;
  
  return (
    <div className="mb-3">
      <div className="flex justify-between text-sm mb-1">
        <span className="font-medium text-foreground">{name}</span>
        <span className="text-muted-foreground">{value} bids</span>
      </div>
      <div className="w-full bg-muted rounded-full h-2 transition-theme">
        <div 
          className="h-2 rounded-full transition-all duration-500"
          style={{ 
            width: `${percentage}%`,
            backgroundColor: color
          }}
        />
      </div>
    </div>
  );
};

interface IntelligenceSectionProps {
  bids: any[];
}

export function IntelligenceSection({ bids }: IntelligenceSectionProps) {
  const bidTrendData = generateTrendData(bids);
  const categoryData = generateCategoryData(bids);
  const maxCategoryValue = categoryData.length > 0 ? Math.max(...categoryData.map(item => item.value)) : 1;
  
  return (
    <div className="bg-card rounded-xl shadow-sm border border-border transition-theme">
      <div className="p-6 border-b border-border transition-theme">
        <h2 className="text-lg font-semibold text-foreground">Bid Intelligence</h2>
        <p className="text-muted-foreground text-sm mt-1">Market insights and trends</p>
      </div>
      
      <div className="p-6">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          {/* Left Side - Line Chart */}
          <div>
            <div className="flex items-center gap-2 mb-4">
              <div className="p-2 bg-primary/10 rounded-lg transition-theme">
                <TrendingUp className="h-5 w-5 text-primary" />
              </div>
              <h3 className="font-semibold text-foreground">Bids in Last 7 Days</h3>
            </div>
            
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={bidTrendData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis 
                    dataKey="day" 
                    stroke="hsl(var(--muted-foreground))"
                    fontSize={12}
                  />
                  <YAxis 
                    stroke="hsl(var(--muted-foreground))"
                    fontSize={12}
                  />
                  <Tooltip content={<CustomTooltip />} />
                  <Line 
                    type="monotone" 
                    dataKey="bids" 
                    stroke="hsl(var(--primary))"
                    strokeWidth={3}
                    dot={{ fill: 'hsl(var(--primary))', strokeWidth: 2, r: 4 }}
                    activeDot={{ r: 6, fill: 'hsl(var(--primary))' }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
          
          {/* Right Side - Category Progress Bars */}
          <div>
            <div className="flex items-center gap-2 mb-4">
              <div className="p-2 bg-success/10 rounded-lg transition-theme">
                <BarChart3 className="h-5 w-5 text-success" />
              </div>
              <h3 className="font-semibold text-foreground">Top Categories</h3>
            </div>
            
            <div className="space-y-4">
              {categoryData.map((item, index) => (
                <CategoryBar
                  key={index}
                  name={item.name}
                  value={item.value}
                  maxValue={maxCategoryValue}
                  color={item.color}
                />
              ))}
            </div>
            
            <div className="mt-6 p-4 bg-muted rounded-lg transition-theme">
              <div className="flex items-center justify-between text-sm">
                <span className="text-muted-foreground">Total Categories</span>
                <span className="font-semibold text-foreground">{categoryData.length}</span>
              </div>
              <div className="flex items-center justify-between text-sm mt-2">
                <span className="text-muted-foreground">Total Bids</span>
                <span className="font-semibold text-foreground">
                  {categoryData.reduce((sum, item) => sum + item.value, 0)}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}