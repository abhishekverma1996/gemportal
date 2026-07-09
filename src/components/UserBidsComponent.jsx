import React, { useState, useEffect } from 'react';

const UserBidsComponent = ({ userId }) => {
  const [bids, setBids] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchRelevantBids = async () => {
      try {
        setLoading(true);
        
        // If userId prop is provided, use it; otherwise get from localStorage
        const effectiveUserId = userId || (() => {
          const token = localStorage.getItem('token');
          return token && token !== 'demo_token' ? parseInt(token, 10) : 1;
        })();
        
        const token = localStorage.getItem('token');
        const headers = {
          'Authorization': `Bearer ${token}`
        };
        const response = await fetch(`/api/data/relevant-bids?page=1&limit=100`, {
          headers
        });
        const data = await response.json();
        
        if (data.success) {
          setBids(data.data);
          setError(null);
        } else {
          setError(data.error || 'Failed to fetch bids');
        }
      } catch (err) {
        setError('Network error occurred');
        console.error('Error fetching bids:', err);
      } finally {
        setLoading(false);
      }
    };

    fetchRelevantBids();
  }, [userId]);

  if (loading) {
    return <div className="loading">Loading relevant bids...</div>;
  }

  if (error) {
    return <div className="error">Error: {error}</div>;
  }

  return (
    <div className="user-bids-container">
      <h2>Your Relevant Bids</h2>
      <p>Total bids found: {bids.length}</p>
      
      <div className="bids-grid">
        {bids.map((bid) => (
          <div key={bid.id} className="bid-card">
            <div className="bid-header">
              <h3>{bid.bid_no}</h3>
              <span className={`score-badge ${bid.relevance_score > 80 ? 'high' : bid.relevance_score > 50 ? 'medium' : 'low'}`}>
                {bid.relevance_score}%
              </span>
            </div>
            
            <div className="bid-details">
              <p><strong>Category:</strong> {bid.item_category}</p>
              <p><strong>End Date:</strong> {bid.end_date}</p>
              <p><strong>Organization:</strong> {bid.organisation_name}</p>
              <p><strong>Department:</strong> {bid.department_name}</p>
              <p><strong>Keywords Matched:</strong> {bid.matched_keyword_count}/{bid.total_user_keywords}</p>
              
              {bid.keyword && (
                <p><strong>Search Keywords:</strong> {bid.keyword}</p>
              )}
              
              {bid.relevant_categories_selected_for_notification && (
                <p><strong>Relevant Categories:</strong> {bid.relevant_categories_selected_for_notification}</p>
              )}
            </div>
            
            <div className="bid-footer">
              <span className="status">{bid.bid_status}</span>
              {bid.extension_count > 0 && (
                <span className="extension">Extended ({bid.extension_count})</span>
              )}
            </div>
          </div>
        ))}
      </div>
      
      {bids.length === 0 && (
        <div className="no-bids">
          <p>No relevant bids found for your keywords.</p>
          <p>Try adding more keywords or adjusting your search criteria.</p>
        </div>
      )}
    </div>
  );
};

export default UserBidsComponent;