import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  TrendingUp, TrendingDown, Clock, Activity, AlertCircle, 
  CheckCircle2, AlertTriangle, Cpu, BarChart3, ArrowRight,
  Zap, Shield, Target, RefreshCw
} from 'lucide-react';
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';

const API_URL = "http://localhost:8000/api/state";

function App() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Short-term scalping state
  const [shortTermBalance, setShortTermBalance] = useState(100);
  const [shortTermPeakBalance, setShortTermPeakBalance] = useState(100);
  const [shortTermTotalTrades, setShortTermTotalTrades] = useState(0);
  const [shortTermOpenTrade, setShortTermOpenTrade] = useState(null);

  const fetchData = async () => {
    try {
      const response = await axios.get(API_URL.replace('state', 'state')); // Just use standard state
      setData(response.data);
      // Sync short-term state
      if (response.data.short_term) {
        setShortTermBalance(response.data.short_term.balance);
        setShortTermPeakBalance(response.data.short_term.peak_balance);
        setShortTermTotalTrades(response.data.short_term.total_trades);
        setShortTermOpenTrade(response.data.short_term.active_trade || null);
      }
      setLoading(false);
      setError(null);
    } catch (err) {
      setError("Waiting for bot data...");
      setLoading(false);
    }
  };

  const tradeAction = async (action) => {
    try {
      await axios.post(`http://localhost:8000/api/trade/${action}`);
      fetchData(); // Refresh immediately
    } catch (err) {
      console.error("Trade action failed:", err);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 10000); // Polling every 10s
    return () => clearInterval(interval);
  }, []);

  if (loading) return (
    <div className="flex h-screen items-center justify-center bg-dark">
      <motion.div 
        animate={{ rotate: 360 }}
        transition={{ repeat: Infinity, duration: 2, ease: "linear" }}
      >
        <RefreshCw className="text-primary" size={60} />
      </motion.div>
    </div>
  );

  if (error || !data) return (
    <div className="flex h-screen flex-col items-center justify-center bg-dark text-center px-4">
      <motion.div initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ type: 'spring' }}>
        <Zap className="text-bearish mb-6" size={80} />
      </motion.div>
      <h2 className="text-3xl font-bold mb-4">Signal Gateway Offline</h2>
      <p className="text-muted max-w-md">
        {error || "The system is initializing. Please ensure 'api.py' and 'main.py' are running in your terminal."}
      </p>
      <button onClick={fetchData} className="card mt-8 flex items-center gap-2 hover:border-focus">
        <RefreshCw size={18} /> Reconnect System
      </button>
    </div>
  );

  const getBadgeClass = (status) => {
    const s = status?.toUpperCase() || "";
    if (s.includes("ENFORCED")) return "badge-enforced";
    if (s.includes("PENDING")) return "badge-pending";
    if (s.includes("INVALIDATED")) return "badge-invalidated";
    return "badge-neutral";
  };

  const isLong = data.decision?.toUpperCase().includes("LONG");
  const isShort = data.decision?.toUpperCase().includes("SHORT");

  const formatAnalysisText = (text) => {
    if (!text) return null;
    
    // Define headers to highlight with their colors
    const highlights = {
      "SIGNAL STATUS": "var(--primary)",
      "DECISION": "var(--secondary)",
      "CONFIDENCE": "var(--accent)",
      "REASONING": "var(--text-main)",
      "4H": "var(--primary)",
      "1H": "var(--secondary)",
      "15M": "var(--accent)",
      "ENTRY CONDITION": "var(--bullish)",
      "INVALIDATION": "var(--bearish)",
      "EXHAUSTIVE": "var(--bearish)",
      "IMMINENT": "var(--primary)",
      "KEY CONFLICT": "var(--accent)",
      "ENTRY CONDITIONS MET?": "var(--bullish)",
      "INVALIDATION POINTS": "var(--bearish)",
      "WHY WAIT?": "var(--primary)",
      "SUMMARY FOR NEXT CYCLE": "var(--primary)",
      "ENTRY CONDITION FOR NEXT CYCLE": "var(--bullish)",
      "INVALIDATION FOR NEXT CYCLE": "var(--bearish)",
      "CURRENT MOMENTUM ASSESSMENT": "var(--secondary)",
      "STEP-BY-STEP ANALYSIS": "var(--primary)",
      "LOW CONFIDENCE": "var(--accent)",
      "WAIT": "var(--secondary)",
      "NOTE": "var(--primary)"
    };

    const lines = text.split('\n');
    return lines.map((line, i) => {
      // 1. Universal Markdown Stripping: Remove all *, _, and # everywhere in the line
      const cleanLineFull = line.replace(/[\*\#\_]/g, '');
      
      // 2. Surgical Cleaning for Matching: 
      // - Strip leading whitespace and list dashes
      // - Strip list numbering ONLY if followed by a dot and space (e.g., "1. ")
      const matchingLine = cleanLineFull
        .replace(/^[\s\-]+/, '') 
        .replace(/^\d+\.\s+/, '')
        .trim();
      
      if (!matchingLine) return <div key={i} className="mb-1" />;

      let matchedHeader = null;
      const sortedKeys = Object.keys(highlights).sort((a, b) => b.length - a.length);
      
      for (const header of sortedKeys) {
        if (matchingLine.toUpperCase().startsWith(header.toUpperCase())) {
          matchedHeader = header;
          break;
        }
      }

      if (matchedHeader) {
        // Find the colon or end of header to split title from content
        const colonIndex = matchingLine.indexOf(':');
        
        let headerLabel = matchedHeader;
        let value = matchingLine;

        if (colonIndex !== -1) {
          headerLabel = matchingLine.substring(0, colonIndex).trim();
          value = matchingLine.substring(colonIndex + 1).trim();
        } else {
          // No colon? Use the keyword as label and rest as value
          // Only if it's not the EXACT same string
          if (matchingLine.toUpperCase() !== matchedHeader.toUpperCase()) {
            value = matchingLine.substring(matchedHeader.length).trim();
          } else {
            value = ""; // It's just a header line
          }
        }
        
        return (
          <div key={i} className="mb-4">
            <span style={{ 
              color: highlights[matchedHeader], 
              fontWeight: '900', 
              letterSpacing: '0.08em',
              background: 'rgba(255,255,255,0.06)',
              padding: '3px 10px',
              borderRadius: '6px',
              fontSize: '0.65rem',
              display: 'inline-block',
              marginBottom: '6px',
              borderLeft: `4px solid ${highlights[matchedHeader]}`,
              textTransform: 'uppercase',
              boxShadow: '0 2px 4px rgba(0,0,0,0.2)'
            }}>
              {headerLabel}
            </span>
            {value && (
              <div className="text-main" style={{ 
                fontSize: '0.9rem', 
                lineHeight: '1.6', 
                paddingLeft: '6px',
                opacity: '1'
              }}>
                {value}
              </div>
            )}
          </div>
        );
      }

      // Special styling for section intros
      if (matchingLine.endsWith(':')) {
        return (
          <div key={i} className="mt-6 mb-3 font-bold text-primary flex items-center gap-2" style={{ fontSize: '0.8rem', letterSpacing: '1px' }}>
            <Zap size={14} /> {matchingLine.toUpperCase()}
          </div>
        );
      }

      // Render as a bullet point if it started with one
      const isBullet = /^[\s*-]/.test(line);
      return (
        <div key={i} className={`mb-2 text-muted ${isBullet ? 'pl-4 relative' : ''}`} style={{ lineHeight: '1.6', fontSize: '0.88rem' }}>
          {isBullet && <span className="absolute left-0 text-primary">•</span>}
          {matchingLine}
        </div>
      );
    });
  };

  const chartData = [
    { name: 'Start', price: data.prev_cycle?.price || data.price * 0.999 },
    { name: 'Now', price: data.price }
  ];

  return (
    <div className="dashboard-root">
      {/* Premium Header */}
      <header className="main-header">
        <div className="logo-section">
          <div className="bot-icon">
            <Cpu className="text-white" size={24} />
          </div>
          <div>
            <h1 style={{ fontSize: '1.25rem' }}>ANTIGRAVITY <span className="text-dim">OS</span></h1>
            <div className="flex items-center gap-2">
               <span className="pulse-emerald" style={{ width: '6px', height: '6px', background: 'var(--bullish)', borderRadius: '50%' }}></span>
               <span className="text-dim uppercase font-bold" style={{ fontSize: '0.65rem', letterSpacing: '2px' }}>Network Synchronized</span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-12">
          <div className="price-ticker">
            <span className="text-dim uppercase font-bold" style={{ fontSize: '0.6rem', letterSpacing: '1px' }}>BTC/USDT Real-time</span>
            <div className="price-main glow-text">
              ${data.price.toLocaleString(undefined, { minimumFractionDigits: 2 })}
              {isLong ? <TrendingUp size={24} className="text-bullish" /> : isShort ? <TrendingDown size={24} className="text-bearish" /> : null}
            </div>
          </div>
          <div className="flex flex-col items-end">
            <span className="text-dim uppercase font-bold mb-1" style={{ fontSize: '0.6rem', letterSpacing: '1px' }}>Global Status</span>
            <div className={`badge ${getBadgeClass(data.analysis)}`}>
              <Shield size={14} /> {data.decision || "WAITING"}
            </div>
          </div>
        </div>
      </header>

      <div className="dashboard-container">
        
        <div className="dashboard-grid">
          
          {/* Main Intelligence Card */}
          <div className="col-span-8 flex flex-col gap-6">
            
            <motion.section 
              initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}
              className="card"
            >
              <div className="flex justify-between items-start mb-8">
                <div>
                  <h3 className="flex items-center gap-2 text-xl mb-1">
                    <Target className="text-primary" size={20} />
                    Current Cycle Logic
                  </h3>
                  <p className="text-muted text-sm">Decision-making process based on multi-timeframe confluence.</p>
                </div>
                <div className="text-right">
                  <p className="text-dim uppercase font-bold" style={{ fontSize: '0.65rem' }}>Next Refresh</p>
                  <p className="font-mono text-sm">~{data.next_refresh?.split(' ')[1] || '--:--:--'}</p>
                </div>
              </div>

              <div className="flex flex-col gap-6">
                <div className="flex gap-4">
                  <div className="condition-bubble flex-1" style={{ borderLeft: '4px solid var(--bullish)' }}>
                    <p className="text-dim font-bold uppercase mb-2" style={{ fontSize: '0.65rem' }}>Entry Trigger</p>
                    <p className="text-main font-medium leading-snug">{data.entry || "No entry trigger defined."}</p>
                  </div>
                  <div className="condition-bubble flex-1" style={{ borderLeft: '4px solid var(--bearish)' }}>
                    <p className="text-dim font-bold uppercase mb-2" style={{ fontSize: '0.65rem' }}>Invalidation Point</p>
                    <p className="text-main font-medium leading-snug">{data.invalidation || "No invalidation point defined."}</p>
                  </div>
                </div>

                <div className="card" style={{ background: 'rgba(255,255,255,0.03)', padding: '1.25rem' }}>
                   <p className="text-dim font-bold uppercase mb-4" style={{ fontSize: '0.65rem' }}>AI Context Analysis</p>
                   <div style={{ fontSize: '0.92rem', lineHeight: '1.7' }}>
                     {formatAnalysisText(data.analysis)}
                   </div>
                </div>
              </div>
            </motion.section>

            {/* --- 💰 TRADE MANAGEMENT LAYER --- */}
            <AnimatePresence mode="wait">
              {data.bot_status === "TRADE_ACTIVE" && data.active_trade ? (
                /* ACTIVE TRADE MONITOR */
                <motion.section 
                  key="active-trade"
                  initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.95 }}
                  className="card border-primary/30"
                  style={{ background: 'linear-gradient(180deg, rgba(var(--primary-rgb), 0.1) 0%, rgba(0,0,0,0) 100%)' }}
                >
                  <div className="flex justify-between items-center mb-6">
                    <div className="flex items-center gap-3">
                      <div className={`p-2 rounded-lg ${data.active_trade.direction === 'LONG' ? 'bg-bullish/20 text-bullish' : 'bg-bearish/20 text-bearish'}`}>
                        {data.active_trade.direction === 'LONG' ? <TrendingUp size={20} /> : <TrendingDown size={20} />}
                      </div>
                      <div>
                        <h3 className="font-bold text-lg">ACTIVE {data.active_trade.direction} POSITION</h3>
                        <p className="text-dim text-[10px] uppercase font-bold tracking-wider">Status: {data.active_trade.status} — Tracking Live</p>
                      </div>
                    </div>
                    <button 
                      onClick={() => tradeAction('close')}
                      className="px-4 py-2 bg-bearish/10 border border-bearish/20 text-bearish hover:bg-bearish hover:text-white rounded-xl text-xs font-black transition-all"
                    >
                      CLOSE TRADE
                    </button>
                  </div>

                  <div className="grid grid-cols-4 gap-4 mb-6">
                    <div className="bg-white/5 p-3 rounded-xl border border-white/5">
                      <p className="text-[10px] text-dim font-bold uppercase mb-1">Entry</p>
                      <p className="font-mono text-lg">${data.active_trade.entry_price.toLocaleString()}</p>
                    </div>
                    <div className="bg-white/5 p-3 rounded-xl border border-white/5">
                      <p className="text-[10px] text-dim font-bold uppercase mb-1">Stop Loss</p>
                      <p className="font-mono text-lg text-bearish">${data.active_trade.stop_loss.toLocaleString()}</p>
                      {data.active_trade.stop_loss === data.active_trade.entry_price && <span className="text-[8px] text-bullish font-bold">BREAKEVEN ✅</span>}
                    </div>
                    <div className="bg-white/5 p-3 rounded-xl border border-white/5">
                      <p className="text-[10px] text-dim font-bold uppercase mb-1">Target 1</p>
                      <p className={`font-mono text-lg ${data.active_trade.tp1_hit ? 'text-bullish line-through opacity-50' : ''}`}>${data.active_trade.tp1.toLocaleString()}</p>
                      {data.active_trade.tp1_hit && <span className="text-[8px] text-bullish font-bold underline">HIT ✅</span>}
                    </div>
                    <div className="bg-white/5 p-3 rounded-xl border border-white/5">
                      <p className="text-[10px] text-dim font-bold uppercase mb-1">Target 2</p>
                      <p className={`font-mono text-lg ${data.active_trade.tp2_hit ? 'text-bullish' : ''}`}>${data.active_trade.tp2 ? data.active_trade.tp2.toLocaleString() : 'N/A'}</p>
                    </div>
                  </div>

                  <div className="flex items-center gap-6 p-4 bg-primary/5 rounded-2xl border border-primary/10">
                    <div className="flex-1">
                      <div className="flex justify-between mb-2">
                        <span className="text-xs text-dim">Trade Progress</span>
                        <span className={`text-xs font-bold ${data.price > data.active_trade.entry_price === (data.active_trade.direction === 'LONG') ? 'text-bullish' : 'text-bearish'}`}>
                          {data.price > data.active_trade.entry_price === (data.active_trade.direction === 'LONG') ? '+' : ''}
                          {((Math.abs(data.price - data.active_trade.entry_price) / data.active_trade.entry_price) * 100).toFixed(2)}%
                        </span>
                      </div>
                      <div className="h-1.5 w-full bg-white/5 rounded-full overflow-hidden">
                        <motion.div 
                          className="h-full bg-primary"
                          initial={{ width: 0 }}
                          animate={{ width: '45%' }} // Simplified for visual
                        />
                      </div>
                    </div>
                    <div className="text-right min-w-[120px]">
                      <p className="text-[10px] text-dim font-bold uppercase">Current P&L</p>
                      <p className={`text-2xl font-mono ${(data.active_trade.direction === 'LONG' ? data.price - data.active_trade.entry_price : data.active_trade.entry_price - data.price) >= 0 ? 'text-bullish' : 'text-bearish'}`}>
                        {(data.active_trade.direction === 'LONG' ? data.price - data.active_trade.entry_price : data.active_trade.entry_price - data.price).toFixed(2)}
                      </p>
                    </div>
                  </div>
                </motion.section>
              ) : data.bot_status === "SIGNAL_PENDING" && data.pending_signal ? (
                /* NEW SIGNAL CARD */
                <motion.section 
                  key="new-signal"
                  initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -20 }}
                  className={`card border-2 ${data.pending_signal.direction === 'LONG' ? 'border-bullish/30' : 'border-bearish/30'}`}
                >
                  <div className="flex justify-between items-start mb-6">
                    <div>
                      <div className="flex items-center gap-2 mb-1">
                        <Zap className={data.pending_signal.direction === 'LONG' ? 'text-bullish' : 'text-bearish'} size={18} />
                        <h3 className="text-xl font-bold uppercase tracking-tight">
                          {data.pending_signal.direction} Signal Detected
                        </h3>
                      </div>
                      <p className="text-muted text-xs">Confluence Score: <span className="text-main font-bold">{data.pending_signal.score}</span> | Confidence: <span className="text-primary font-bold">HIGH</span></p>
                    </div>
                    <div className={`px-3 py-1 rounded-full text-[10px] font-black tracking-widest ${data.pending_signal.direction === 'LONG' ? 'bg-bullish/10 text-bullish' : 'bg-bearish/10 text-bearish'}`}>
                      {data.decision}
                    </div>
                  </div>

                  {data.pending_signal.refreshed && (
                    <div className="flex items-center gap-3 bg-secondary/10 p-3 rounded-xl border border-secondary/20 mb-6">
                      <RefreshCw className="text-secondary animate-spin-slow" size={16} />
                      <p className="text-xs text-secondary font-bold uppercase tracking-widest">Signal still active — Conditions persisting</p>
                    </div>
                  )}

                  <div className="grid grid-cols-3 gap-6 mb-8">
                    <div className="space-y-1">
                      <p className="text-dim text-[10px] uppercase font-bold tracking-widest">Entry Target</p>
                      <p className="text-2xl font-mono text-main">${data.pending_signal.entry.toLocaleString()}</p>
                    </div>
                    <div className="space-y-1">
                      <p className="text-dim text-[10px] uppercase font-bold tracking-widest">Inval / SL</p>
                      <p className="text-2xl font-mono text-bearish">${data.pending_signal.sl.toLocaleString()}</p>
                      <p className="text-[10px] text-dim opacity-60">Risk defined by volatility</p>
                    </div>
                    <div className="space-y-1">
                      <p className="text-dim text-[10px] uppercase font-bold tracking-widest">Objective (TP1)</p>
                      <div className="flex items-end gap-2">
                        <p className="text-2xl font-mono text-bullish">${data.pending_signal.tp1.toLocaleString()}</p>
                      </div>
                    </div>
                  </div>

                  <div className="flex gap-4">
                    <button 
                      onClick={() => tradeAction('take')}
                      className={`flex-1 flex items-center justify-center gap-3 p-4 rounded-2xl font-black text-sm tracking-widest transition-all
                        ${data.pending_signal.direction === 'LONG' ? 'bg-bullish text-dark hover:shadow-[0_0_20px_rgba(var(--bullish-rgb),0.4)]' : 'bg-bearish text-white hover:shadow-[0_0_20px_rgba(var(--bearish-rgb),0.4)]'}
                      `}
                    >
                      <CheckCircle2 size={18} /> TAKE TRADE
                    </button>
                    <button 
                      onClick={() => tradeAction('skip')}
                      className="flex-1 bg-white/5 border border-white/10 hover:bg-white/10 p-4 rounded-2xl font-bold text-xs text-dim tracking-widest transition-all"
                    >
                      SKIP SETUP
                    </button>
                  </div>
                </motion.section>
              ) : data.bot_status === "TRADE_CLOSED" ? (
                <motion.section 
                  initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                  className="card bg-white/5 border-dashed border-white/10 flex flex-col items-center py-8"
                >
                   <CheckCircle2 className="text-dim mb-4" size={40} />
                   <h3 className="text-lg font-bold uppercase tracking-widest text-dim">Trade Cycle Complete</h3>
                   <p className="text-xs text-dim opacity-60 mt-1 uppercase font-bold">Cooldown Period Active — Next analysis soon</p>
                </motion.section>
              ) : null}
            </AnimatePresence>

            {/* Performance/Memory Card */}
            <motion.section 
              initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }}
              className="card"
            >
              <div className="flex justify-between items-center mb-6">
                 <h3 className="flex items-center gap-2 text-lg">
                   <Clock className="text-secondary" size={18} />
                   Memory Layer Check
                 </h3>
                 {data.prev_cycle && (
                  <div className={`badge ${data.prev_cycle.price_change >= 0 ? 'badge-enforced' : 'badge-invalidated'}`}>
                    {data.prev_cycle.price_change >= 0 ? '+' : ''}{data.prev_cycle.price_change.toFixed(2)}% since last
                  </div>
                 )}
              </div>

              <div className="flex gap-12 items-center">
                <div style={{ flex: '1' }}>
                  <p className="text-muted text-sm mb-4">
                    The bot is currently comparing the market state against the decision made at 
                    <span className="text-main mx-1">{data.prev_cycle?.timestamp?.split(' ')[1] || 'T-Minus 15m'}</span>.
                  </p>
                  <div className="flex gap-8">
                    <div>
                      <p className="text-dim font-bold uppercase text-[10px] mb-1">Last Exit Price</p>
                      <p className="text-xl font-mono">${data.prev_cycle?.price?.toLocaleString() || '---'}</p>
                    </div>
                    <div>
                      <p className="text-dim font-bold uppercase text-[10px] mb-1">Previous Bias</p>
                      <p className="text-xl font-bold uppercase text-primary">{data.prev_cycle?.decision || 'None'}</p>
                    </div>
                  </div>
                </div>
                
                <div style={{ flex: '1', height: '120px' }}>
                   <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={chartData}>
                      <defs>
                        <linearGradient id="priceGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="var(--primary)" stopOpacity={0.3}/>
                          <stop offset="95%" stopColor="var(--primary)" stopOpacity={0}/>
                        </linearGradient>
                      </defs>
                      <Area type="monotone" dataKey="price" stroke="var(--primary)" fill="url(#priceGrad)" strokeWidth={3} />
                    </AreaChart>
                   </ResponsiveContainer>
                </div>
              </div>
            </motion.section>

          </div>

          {/* Sidebar Confluence & Indicators */}
          <div className="col-span-4 flex flex-col gap-6">
            
            {/* Confluence Score */}
            <motion.section 
              initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }}
              className="card flex flex-col items-center text-center py-10"
              style={{ background: 'linear-gradient(135deg, rgba(8,8,12,0.8) 0%, rgba(20,20,30,0.8) 100%)' }}
            >
              <p className="text-dim font-bold uppercase tracking-[0.2em] mb-4" style={{ fontSize: '0.7rem' }}>Confluence Score</p>
              <div className="confluence-score mb-2">{data.score}</div>
              <p className={`text-lg font-bold uppercase tracking-widest ${isLong ? 'text-bullish' : isShort ? 'text-bearish' : 'text-dim'}`}>
                {data.decision}
              </p>
              
              <div className="w-full mt-8 flex flex-col gap-3 px-4">
                {data.reasons.map((reason, i) => (
                  <div key={i} className="flex items-center gap-3 text-xs text-left text-muted bg-white/5 p-3 rounded-lg border border-white/5">
                    <Activity size={14} className="text-primary" />
                    {reason}
                  </div>
                ))}
              </div>
            </motion.section>

            {/* Indicator Health */}
            <motion.section 
              initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.1 }}
              className="card"
            >
              <h4 className="flex items-center gap-2 text-sm mb-6 uppercase tracking-widest text-dim font-bold">
                 <BarChart3 size={16} /> Momentum Health
              </h4>
              
              <div className="flex flex-col gap-6">
                {Object.entries(data.indicators).map(([tf, vals]) => (
                  <div key={tf} className="flex flex-col gap-2">
                    <div className="flex justify-between items-center text-xs">
                       <span className="font-bold uppercase text-main">{tf} Timeframe</span>
                       <div className="flex flex-col items-end gap-1">
                         <span className="font-mono text-dim">RSI {vals.rsi.toFixed(1)}</span>
                         {vals.macd_status && (
                           <span className={`text-[9px] px-1.5 py-0.5 rounded ${vals.macd_status.includes("Strong") ? 'badge-enforced' : vals.macd_status.includes("Exhaustive") ? 'badge-invalidated' : 'badge-neutral'}`}>
                             {vals.macd_status}
                           </span>
                         )}
                       </div>
                    </div>
                    <div className="progress-bar-container">
                      <div 
                        className="progress-bar-fill" 
                        style={{ 
                          width: `${vals.rsi}%`, 
                          backgroundColor: vals.rsi > 70 ? 'var(--bearish)' : vals.rsi < 30 ? 'var(--bullish)' : 'var(--primary)' 
                        }} 
                      />
                    </div>
                  </div>
                ))}
              </div>
            </motion.section>

            {/* Paper Trading Balance */}
            {data.paper_balance && (
              <motion.section
                initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }}
                className="card"
                style={{ background: 'linear-gradient(135deg, rgba(20,20,30,0.9) 0%, rgba(30,30,50,0.9) 100%)' }}
              >
                <h4 className="flex items-center gap-2 text-sm mb-4 uppercase tracking-widest text-dim font-bold">
                  <BarChart3 size={16} /> Paper Trading
                </h4>
                <div className="flex flex-col gap-4">
                  <div className="text-center">
                    <p className="text-dim font-bold uppercase text-[10px] tracking-widest mb-1">Simulated Balance</p>
                    <p className="text-3xl font-mono font-bold text-bullish">${data.paper_balance.balance.toFixed(2)}</p>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div className="bg-white/5 p-3 rounded-xl border border-white/5 text-center">
                      <p className="text-[10px] text-dim font-bold uppercase mb-1">Peak</p>
                      <p className="text-sm font-mono text-main">${data.paper_balance.peak_balance.toFixed(2)}</p>
                    </div>
                    <div className="bg-white/5 p-3 rounded-xl border border-white/5 text-center">
                      <p className="text-[10px] text-dim font-bold uppercase mb-1">Trades</p>
                      <p className="text-sm font-mono text-main">{data.paper_balance.total_trades}</p>
                    </div>
                  </div>
                  <div className="text-center bg-white/5 p-2 rounded-lg border border-white/5">
                    <p className="text-[10px] text-dim font-bold uppercase mb-1">Net P&L</p>
                    <p className={`text-lg font-mono font-bold ${data.paper_balance.balance >= 100 ? 'text-bullish' : 'text-bearish'}`}>
                      {data.paper_balance.balance >= 100 ? '+' : ''}${(data.paper_balance.balance - 100).toFixed(2)}
                      <span className="text-xs text-dim ml-1">({((data.paper_balance.balance - 100) / 100 * 100).toFixed(1)}%)</span>
                    </p>
                  </div>
                </div>
              </motion.section>
            )}

            {/* Structural Detections */}
            <motion.section
              initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.2 }}
              className="card"
            >
               <h4 className="flex items-center gap-2 text-sm mb-4 uppercase tracking-widest text-dim font-bold">
                 <Zap size={16} /> Active Structures
              </h4>
              <div className="flex flex-col gap-2">
                 {Object.entries(data.signals).map(([tf, sigs]) => (
                   sigs.map((s, i) => (
                     <div key={`${tf}-${i}`} className="flex justify-between items-center p-3 bg-white/5 rounded-lg border border-white/5">
                        <div className="flex flex-col">
                           <span className="text-[10px] font-bold text-primary uppercase">{tf}</span>
                           <span className="text-xs font-medium">{s.type}</span>
                        </div>
                        <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${s.size === 'BIG' ? 'badge-invalidated' : 'badge-neutral'}`}>
                          {s.size}
                        </span>
                     </div>
                   ))
                 ))}
                 {Object.values(data.signals).flat().length === 0 && (
                   <p className="text-dim text-center py-4 italic text-xs">No structural signals active.</p>
                 )}
              </div>
            </motion.section>

          </div>

        </div>

      </div>
    </div>
  );
}

export default App;
