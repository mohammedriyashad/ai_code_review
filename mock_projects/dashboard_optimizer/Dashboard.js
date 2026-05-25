import React, { useState, useEffect, useMemo } from 'react';

export default function Dashboard({ userId }) {
  const [data, setData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [refreshToggle, setRefreshToggle] = useState(false);
  const [systemStats, setSystemStats] = useState({ cpu: 0, memory: 0 });

  // 1. CRITICAL PERFORMANCE ISSUE: Infinite render loop
  // This hook runs on every render and calls setData, which triggers a new render, causing an infinite loop.
  useEffect(() => {
    fetch(`/api/dashboard-items?user=${userId}`)
      .then(res => res.json())
      .then(result => {
        setData(result);
        setLoading(false);
      });
  }); // <-- Missing dependency array [userId] causes infinite updates if state updates occur!

  // 2. CRITICAL RESOURCE LEAK: Memory leak in useEffect
  // Sets up an interval checking system health but never returns a cleanup function to clearInterval.
  // Every time userId changes, a new interval is registered, leaking memory and network connections.
  useEffect(() => {
    const intervalId = setInterval(() => {
      fetch('/api/system-health')
        .then(res => res.json())
        .then(stats => {
          setSystemStats(stats);
        });
    }, 1000);
    
    // Missing: return () => clearInterval(intervalId);
  }, [userId]);

  // 3. PERFORMANCE BOTTLENECK: Heavy un-memoized calculations in render path
  // This complex filtering/sorting is executed on EVERY single keystroke of searchTerm, 
  // blocking the main thread and making the UI completely laggy.
  const processLargeDataset = (items) => {
    console.log("Running heavy sorting & filtering on dataset...");
    if (!items || items.length === 0) return [];
    
    let processed = [...items];
    // Simulating heavy sorting computations
    for (let i = 0; i < 50; i++) {
      processed = processed.sort((a, b) => {
        // Inefficient calculation inside sort
        const valA = (a.value || 0) * Math.sin(i) * Math.cos(i);
        const valB = (b.value || 0) * Math.sin(i) * Math.cos(i);
        return valB - valA;
      });
    }
    
    return processed.filter(item => 
      item.name.toLowerCase().includes(searchTerm.toLowerCase())
    );
  };

  // Executed on every render instead of useMemo
  const filteredData = processLargeDataset(data);

  return (
    <div className="dashboard-container">
      <header className="dashboard-header">
        <h1>Team Operations Hub</h1>
        <div className="status-badge">
          System Load: CPU {systemStats.cpu}% | RAM {systemStats.memory}%
        </div>
      </header>

      <div className="control-bar">
        <input 
          type="text" 
          placeholder="Search components..." 
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)} 
          className="search-input"
        />
        <button 
          onClick={() => setRefreshToggle(!refreshToggle)}
          className="refresh-btn"
        >
          Force Sync
        </button>
      </div>

      {loading ? (
        <div className="spinner">Loading active workspace statistics...</div>
      ) : (
        <div className="stats-grid">
          <div className="stat-card">
            <h3>Scanned Assets</h3>
            <span className="stat-number">{filteredData.length}</span>
          </div>
          <ul className="items-list">
            {filteredData.map(item => (
              <li key={item.id} className="item-row">
                <span className="item-title">{item.name}</span>
                <span className="item-value">${item.value}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
