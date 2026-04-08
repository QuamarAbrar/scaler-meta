import React, { useState, useEffect, useRef, useCallback } from 'react';
import { gsap } from 'gsap';
import { Power3 } from 'gsap';
import { Terminal, RefreshCcw, Activity, Sparkles, Database, Monitor, AlertCircle, MessageSquare, Send, Zap, Layers, Palette, Wand2 } from 'lucide-react';

// ---- Types ----------------------------------------------------------------
type Phase = 0 | 1 | 2 | 3 | 4 | 5;

interface EnvState {
  current_phase: Phase;
  brand_data: { brand_name: string | null; purpose: string | null };
  design_system: {
    palette: Record<string, string> | null;
    typography: Record<string, string> | null;
    value_propositions: string[] | null;
    wireframe_constraints: Record<string, any> | null;
  };
  code_buffer: {
    layout_code: string | null;
    styles: string | null;
    animations_interactions: string | null;
  };
}

const API_URL = 'http://localhost:8000';


const PHASE_ICONS: Record<number, React.ReactNode> = {
  1: <Database size={14} />,
  2: <Layers size={14} />,
  3: <Palette size={14} />,
  4: <Wand2 size={14} />,
};

const PHASE_TITLES: Record<number, string> = {
  0: 'Uninitialised',
  1: 'Planning & Identity',
  2: 'HTML Architecture',
  3: 'Design System & CSS',
  4: 'Animation & Polish',
  5: 'Complete',
};

const DEFAULT_STATE: EnvState = {
  current_phase: 0,
  brand_data: { brand_name: null, purpose: null },
  design_system: { palette: null, typography: null, value_propositions: null, wireframe_constraints: null },
  code_buffer: { layout_code: null, styles: null, animations_interactions: null },
};

// ---- Component ------------------------------------------------------------
export default function App() {
  const [envState, setEnvState] = useState<EnvState>(DEFAULT_STATE);
  const [logs, setLogs] = useState<string[]>(['[SYSTEM] OpenEnv Autonomous Engine started.']);
  const [isGenerating, setIsGenerating] = useState(false);
  const [generationPhase, setGenerationPhase] = useState(0);
  const [generationStatus, setGenerationStatus] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [previewReady, setPreviewReady] = useState(false);
  const [isComplete, setIsComplete] = useState(false);

  // Brand inputs
  const [brandName, setBrandName] = useState('');
  const [purpose, setPurpose] = useState('');

  // LLM State
  const [model, setModel] = useState('groq/llama-3.3-70b-versatile');
  const [apiKey, setApiKey] = useState('');

  // Chat Sidebar
  const [showChat, setShowChat] = useState(false);
  const [promptText, setPromptText] = useState('');
  const [promptHistory, setPromptHistory] = useState<{role: 'user'|'agent', msg: string}[]>([]);
  const [isPrompting, setIsPrompting] = useState(false);

  // GSAP refs
  const containerRef = useRef<HTMLDivElement>(null);
  const heroRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLDivElement>(null);
  const logContainerRef = useRef<HTMLDivElement>(null);
  const progressRef = useRef<HTMLDivElement>(null);

  const addLog = useCallback((msg: string) => {
    setLogs(prev => [...prev, msg]);
  }, []);

  // ---- Entrance animation -------------------------------------------------
  useEffect(() => {
    const ctx = gsap.context(() => {
      gsap.fromTo(heroRef.current, { y: 30, opacity: 0 }, { y: 0, opacity: 1, duration: 1.2, ease: Power3.easeOut, delay: 0.3 });
    }, containerRef);
    return () => ctx.revert();
  }, []);

  // ---- Scroll logs --------------------------------------------------------
  useEffect(() => {
    if (!logContainerRef.current) return;
    logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
  }, [logs]);

  // ---- Animate progress bar -----------------------------------------------
  useEffect(() => {
    const pct = generationPhase >= 1 ? Math.min((generationPhase / 4) * 100, 100) : 0;
    if (progressRef.current) {
      gsap.to(progressRef.current, { width: `${pct}%`, duration: 1.2, ease: Power3.easeOut });
    }
  }, [generationPhase]);

  // ---- Poll state on mount ------------------------------------------------
  useEffect(() => {
    fetchState();
  }, []);

  const fetchState = async () => {
    try {
      const res = await fetch(`${API_URL}/state`);
      if (!res.ok) throw new Error(`GET /state ${res.status}`);
      const data = await res.json();
      setEnvState(data.state);
      if (data.state.current_phase >= 5) {
        setIsComplete(true);
        setPreviewReady(true);
      }
    } catch (e: any) {
      setError('Cannot reach backend at localhost:8000.');
    }
  };

  // ---- AUTONOMOUS GENERATION via SSE --------------------------------------
  const handleGenerate = async () => {
    if (!brandName.trim() || !purpose.trim() || isGenerating) return;

    setIsGenerating(true);
    setIsComplete(false);
    setPreviewReady(false);
    setError(null);
    setGenerationPhase(0);
    setGenerationStatus('Initializing...');
    setPromptHistory([]);
    addLog(`> Autonomous generation started for "${brandName}"`);
    addLog(`  Model: ${model} | Purpose: ${purpose}`);

    try {
      const res = await fetch(`${API_URL}/v1/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          brand_name: brandName,
          purpose: purpose,
          model: model,
          api_key: apiKey || undefined,
        }),
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Generation failed' }));
        throw new Error(err.detail || `HTTP ${res.status}`);
      }

      const reader = res.body?.getReader();
      if (!reader) throw new Error('No response stream');

      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });

        // Parse SSE events from buffer
        const events = buffer.split('\n\n');
        buffer = events.pop() || ''; // Keep incomplete event in buffer

        for (const eventStr of events) {
          if (!eventStr.trim()) continue;

          const lines = eventStr.split('\n');
          let eventType = '';
          let eventData = '';

          for (const line of lines) {
            if (line.startsWith('event: ')) eventType = line.slice(7);
            if (line.startsWith('data: ')) eventData = line.slice(6);
          }

          if (!eventType || !eventData) continue;

          try {
            const data = JSON.parse(eventData);

            if (eventType === 'progress') {
              setGenerationPhase(data.phase);
              setGenerationStatus(data.status);
              addLog(`[Phase ${data.phase}/4] ${data.status}`);

              // Animate phase transition
              if (canvasRef.current) {
                gsap.fromTo(canvasRef.current, 
                  { borderColor: 'rgba(201,168,76,0.5)' }, 
                  { borderColor: 'rgba(255,255,255,0.1)', duration: 1, ease: Power3.easeOut }
                );
              }
            } else if (eventType === 'error') {
              addLog(`[Warning] Phase ${data.phase}: ${data.error} — using fallback`);
            } else if (eventType === 'complete') {
              setEnvState(data.state);
              setIsComplete(true);
              setPreviewReady(true);
              setGenerationPhase(5);
              setGenerationStatus('Complete');
              addLog(`[✔] ${data.message}`);

              // Reload preview
              setTimeout(() => {
                const iframe = document.querySelector('iframe');
                if (iframe) iframe.src = iframe.src;
              }, 500);
            }
          } catch (parseErr) {
            // Skip malformed events
          }
        }
      }
    } catch (e: any) {
      setError(e.message);
      addLog(`[ERROR] ${e.message}`);
    } finally {
      setIsGenerating(false);
    }
  };

  // ---- Chat Prompt --------------------------------------------------------
  const handlePromptSubmit = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!promptText.trim() || isPrompting || !isComplete) return;

    const userMsg = promptText.trim();
    setPromptText('');
    setPromptHistory(prev => [...prev, { role: 'user', msg: userMsg }]);
    setIsPrompting(true);
    addLog(`> Chat: "${userMsg}"`);

    try {
      const res = await fetch(`${API_URL}/prompt`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: userMsg, model, api_key: apiKey || undefined }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Prompt failed');

      setEnvState(data.state);
      setPromptHistory(prev => [...prev, { role: 'agent', msg: data.message }]);
      addLog(`[SUCCESS] Iteration applied.`);

      // Reload the iframe
      const iframe = document.querySelector('iframe');
      if (iframe) iframe.src = iframe.src;
    } catch (err: any) {
      setError(err.message);
      addLog(`[ERROR] ${err.message}`);
      setPromptHistory(prev => [...prev, { role: 'agent', msg: `Error: ${err.message}` }]);
    } finally {
      setIsPrompting(false);
    }
  };

  // ---- Magnetic button handler --------------------------------------------
  const handleMagneticMove = (e: React.MouseEvent<HTMLButtonElement>) => {
    const btn = e.currentTarget;
    const r = btn.getBoundingClientRect();
    const x = (e.clientX - r.left - r.width / 2) * 0.15;
    const y = (e.clientY - r.top - r.height / 2) * 0.15;
    gsap.to(btn.querySelector('.btn-content'), { x, y, duration: 0.3, ease: 'power2.out' });
  };
  const handleMagneticLeave = (e: React.MouseEvent<HTMLButtonElement>) => {
    gsap.to(e.currentTarget.querySelector('.btn-content'), { x: 0, y: 0, duration: 0.7, ease: 'elastic.out(1,0.3)' });
  };



  // ---- Render --------------------------------------------------------------
  return (
    <div
      ref={containerRef}
      className="min-h-screen bg-[#0D0D12] text-[#FAF8F5] relative overflow-hidden flex flex-col"
      style={{ backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.65' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.05'/%3E%3C/svg%3E")` }}
    >
      <style>{`
        .glass { background:rgba(13,13,18,0.45); backdrop-filter:blur(24px); -webkit-backdrop-filter:blur(24px); border:1px solid rgba(255,255,255,0.08); }
        ::-webkit-scrollbar { width:4px }
        ::-webkit-scrollbar-thumb { background:rgba(255,255,255,0.1); border-radius:6px }
        ::-webkit-scrollbar-thumb:hover { background:rgba(201,168,76,0.5) }
        .glow-accent { box-shadow: 0 0 40px rgba(201,168,76,0.15), 0 0 80px rgba(201,168,76,0.05); }
        @keyframes shimmer {
          0% { background-position: -200% 0; }
          100% { background-position: 200% 0; }
        }
        .shimmer-bar {
          background: linear-gradient(90deg, rgba(201,168,76,0.1) 25%, rgba(201,168,76,0.3) 50%, rgba(201,168,76,0.1) 75%);
          background-size: 200% 100%;
          animation: shimmer 1.5s infinite;
        }
      `}</style>

      {/* ---- HEADER ---- */}
      <header className="glass h-14 rounded-full flex items-center justify-between px-7 mx-5 mt-5 shrink-0 z-20">
        <div className="flex items-center gap-3">
          <span className="relative flex h-2.5 w-2.5">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#C9A84C] opacity-75" />
            <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-[#C9A84C]" />
          </span>
          <span style={{ fontFamily: "'Instrument Serif', Georgia, serif" }} className="text-xl tracking-widest uppercase">OpenEnv</span>
          <span className="text-white/20 text-xs font-mono ml-2">autonomous engine</span>
        </div>
        <div className="flex items-center gap-3" style={{ fontFamily: "'JetBrains Mono', monospace" }}>
          {isComplete && (
            <button
              onClick={() => setShowChat(!showChat)}
              className={`flex items-center gap-1.5 px-4 py-1.5 rounded-full border text-xs transition-colors ${showChat ? 'border-[#C9A84C] bg-[#C9A84C]/15 text-[#C9A84C]' : 'border-white/10 hover:border-white/30 text-white/60'}`}
            >
              <MessageSquare size={12} /> CHAT
            </button>
          )}
          <div className="flex items-center gap-2 text-xs text-white/30">
            <select
              value={model}
              onChange={e => setModel(e.target.value)}
              className="bg-transparent border border-white/10 rounded-full px-3 py-1 text-[11px] outline-none text-white/60 appearance-none cursor-pointer"
            >
              <option value="instant">⚡ Instant (No LLM)</option>
              <option value="groq/llama-3.3-70b-versatile">🟢 Groq: Llama 3.3 70B (Free)</option>
              <option value="groq/llama-3.1-8b-instant">🟢 Groq: Llama 3.1 8B (Free)</option>
              <option value="gpt-4o">GPT-4o</option>
              <option value="claude-3-5-sonnet-20240620">Claude 3.5</option>
              <option value="gemini/gemini-1.5-pro">Gemini 1.5 Pro</option>
              <option value="ollama/qwen2.5-coder:32b">Qwen 2.5 Coder 32B</option>
            </select>
          </div>
        </div>
      </header>

      {/* ---- ERROR BANNER ---- */}
      {error && (
        <div className="glass rounded-2xl px-5 py-3 mx-5 mt-3 border-[#C9A84C]/30 flex items-center gap-3 text-sm shrink-0">
          <AlertCircle size={16} className="text-[#C9A84C] shrink-0" />
          <span style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-[#C9A84C]/90 text-xs">{error}</span>
          <button onClick={() => setError(null)} className="ml-auto text-white/30 hover:text-white text-xs">✕</button>
        </div>
      )}

      {/* ---- MAIN CONTENT ---- */}
      <div className="flex-1 flex gap-5 p-5 min-h-0 z-10">

        {/* LEFT: Input + Generation Panel */}
        <div className="w-96 flex flex-col gap-5 shrink-0">

          {/* Brand Input Card */}
          <div ref={heroRef} className="glass rounded-3xl p-6 relative overflow-hidden">
            <div className="absolute top-0 right-0 w-40 h-40 bg-[#C9A84C]/5 blur-3xl rounded-full pointer-events-none" />

            <div className="flex items-center gap-2.5 mb-5">
              <Sparkles size={18} className="text-[#C9A84C]" />
              <span style={{ fontFamily: "'Instrument Serif', Georgia, serif" }} className="text-xl">Generate a Website</span>
            </div>

            <div className="space-y-4 mb-6">
              <div>
                <label style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-[10px] text-white/40 tracking-widest uppercase block mb-2">Brand Name</label>
                <input
                  value={brandName}
                  onChange={e => setBrandName(e.target.value)}
                  placeholder="e.g. Nova Quantum"
                  disabled={isGenerating}
                  className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-sm outline-none focus:border-[#C9A84C]/50 transition-colors text-white placeholder:text-white/20 disabled:opacity-40"
                />
              </div>
              <div>
                <label style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-[10px] text-white/40 tracking-widest uppercase block mb-2">Purpose</label>
                <input
                  value={purpose}
                  onChange={e => setPurpose(e.target.value)}
                  placeholder="e.g. AI-powered cybersecurity platform"
                  disabled={isGenerating}
                  className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-sm outline-none focus:border-[#C9A84C]/50 transition-colors text-white placeholder:text-white/20 disabled:opacity-40"
                />
              </div>
              <div>
                <label style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-[10px] text-white/40 tracking-widest uppercase block mb-2">API Key <span className="text-white/20">(if required)</span></label>
                <input
                  type="password"
                  value={apiKey}
                  onChange={e => setApiKey(e.target.value)}
                  placeholder="Groq key (free at console.groq.com)"
                  disabled={isGenerating}
                  className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-sm outline-none focus:border-[#C9A84C]/50 transition-colors text-white placeholder:text-white/20 disabled:opacity-40 font-mono"
                />
              </div>
            </div>

            <button
              onMouseMove={handleMagneticMove}
              onMouseLeave={handleMagneticLeave}
              onClick={handleGenerate}
              disabled={!brandName.trim() || !purpose.trim() || isGenerating}
              className={`w-full relative py-4 rounded-xl overflow-hidden group disabled:opacity-40 disabled:cursor-not-allowed transition-all ${isGenerating ? 'bg-white/[0.03] border border-white/10' : 'bg-[#C9A84C] glow-accent border-0'}`}
            >
              <div className="btn-content flex items-center justify-center gap-2.5 pointer-events-none" style={{ fontFamily: "'JetBrains Mono', monospace" }}>
                {isGenerating
                  ? <RefreshCcw size={15} className="animate-spin text-[#C9A84C]" />
                  : <Zap size={15} className="text-[#0D0D12]" />}
                <span className={`text-xs tracking-widest font-bold ${isGenerating ? 'text-white' : 'text-[#0D0D12]'}`}>
                  {isGenerating ? 'GENERATING...' : isComplete ? 'REGENERATE' : 'GENERATE SITE'}
                </span>
              </div>
            </button>
          </div>

          {/* Phase Progress */}
          {(isGenerating || isComplete) && (
            <div className="glass rounded-3xl p-5">
              <div className="flex items-center gap-2.5 mb-4">
                <Activity size={14} className="text-[#C9A84C]" />
                <span style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-[11px] tracking-widest uppercase text-white/60">Pipeline Status</span>
              </div>

              {/* Progress bar */}
              <div className="w-full h-1 bg-white/5 rounded-full mb-5 overflow-hidden">
                <div
                  ref={progressRef}
                  className={`h-full rounded-full transition-all ${isGenerating ? 'shimmer-bar' : 'bg-[#C9A84C]'}`}
                  style={{ width: `${Math.min((generationPhase / 4) * 100, 100)}%` }}
                />
              </div>

              <div className="space-y-3">
                {[1, 2, 3, 4].map(p => (
                  <div key={p} className={`flex items-center gap-3 transition-all duration-500 ${generationPhase >= p ? 'opacity-100' : 'opacity-30'}`}>
                    <div className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 transition-all
                      ${generationPhase > p ? 'bg-[#C9A84C]/15 text-[#C9A84C]' : generationPhase === p ? 'bg-[#C9A84C]/10 text-[#C9A84C] shadow-[0_0_12px_rgba(201,168,76,0.3)]' : 'bg-white/5 text-white/30'}`}>
                      {PHASE_ICONS[p]}
                    </div>
                    <div className="flex-1 min-w-0">
                      <p style={{ fontFamily: "'JetBrains Mono', monospace" }} className={`text-[11px] tracking-wide ${generationPhase >= p ? 'text-white' : 'text-white/40'}`}>
                        {PHASE_TITLES[p]}
                      </p>
                      {generationPhase === p && isGenerating && (
                        <p style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-[9px] text-[#C9A84C]/70 mt-0.5 truncate">
                          {generationStatus}
                        </p>
                      )}
                    </div>
                    {generationPhase > p && (
                      <span style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-[9px] text-[#C9A84C]">✓</span>
                    )}
                    {generationPhase === p && isGenerating && (
                      <RefreshCcw size={10} className="animate-spin text-[#C9A84C] shrink-0" />
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Sys Log Console */}
          <div className="glass flex-1 rounded-3xl flex flex-col overflow-hidden bg-black/30 min-h-0">
            <div className="px-5 py-3.5 border-b border-white/10 flex items-center gap-2">
              <Terminal size={13} className="text-white/40" />
              <span style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-[11px] text-white/40">SYS.LOG</span>
            </div>
            <div ref={logContainerRef} className="flex-1 overflow-auto px-5 py-4 space-y-1.5">
              {logs.map((log, i) => (
                <div key={i} className="flex gap-3" style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: '10px' }}>
                  <span className="text-white/20 shrink-0">{new Date().toISOString().split('T')[1].slice(0, 8)}</span>
                  <span className={
                    log.includes('SUCCESS') || log.includes('✔') ? 'text-[#C9A84C]'
                    : log.includes('ERROR') ? 'text-red-400/80'
                    : log.includes('Warning') ? 'text-orange-400/70'
                    : log.startsWith('>') ? 'text-white/80'
                    : log.includes('Phase') ? 'text-white/60'
                    : 'text-white/40'
                  }>{log}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* CENTER: Preview Canvas */}
        <div ref={canvasRef} className="glass flex-1 rounded-3xl flex flex-col overflow-hidden">
          <div className="px-5 py-3.5 border-b border-white/10 flex justify-between items-center bg-black/20">
            <div className="flex items-center gap-2.5">
              <Monitor size={14} className="text-white/40" />
              <span style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-[11px] text-white/40 tracking-widest">PREVIEW</span>
              {previewReady && (
                <span style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-[9px] text-[#C9A84C] tracking-widest ml-2">● LIVE</span>
              )}
            </div>
            <div className="flex gap-1.5">
              {[0, 1, 2].map(i => <div key={i} className="w-2.5 h-2.5 rounded-full bg-white/15" />)}
            </div>
          </div>
          <div className="flex-1 relative">
            {previewReady ? (
              <iframe
                src={`${API_URL}/preview/`}
                className="w-full h-full border-0"
                title="Generated Preview"
              />
            ) : (
              <div className="absolute inset-0 flex flex-col items-center justify-center text-center px-8">
                {isGenerating ? (
                  <>
                    <div className="relative mb-6">
                      <div className="w-16 h-16 rounded-2xl bg-[#C9A84C]/10 flex items-center justify-center">
                        <RefreshCcw size={24} className="text-[#C9A84C] animate-spin" />
                      </div>
                    </div>
                    <h2 style={{ fontFamily: "'Instrument Serif', Georgia, serif" }} className="text-2xl text-white/60 mb-2">
                      Building Your Site
                    </h2>
                    <p style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-[11px] text-white/30 max-w-sm">
                      Phase {generationPhase}/4 — {generationStatus}
                    </p>
                  </>
                ) : (
                  <>
                    <div className="w-16 h-16 rounded-2xl bg-white/[0.03] border border-white/10 flex items-center justify-center mb-6">
                      <Sparkles size={24} className="text-white/15" />
                    </div>
                    <h2 style={{ fontFamily: "'Instrument Serif', Georgia, serif" }} className="text-3xl text-white/15 mb-3 tracking-tight">
                      Enter a Brand to Begin
                    </h2>
                    <p style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-xs text-white/25 max-w-sm leading-relaxed">
                      Type your brand name and purpose, then click Generate. The engine will autonomously design, scaffold, style, and animate your landing page.
                    </p>
                  </>
                )}
              </div>
            )}
          </div>
        </div>

        {/* RIGHT: Chat Sidebar */}
        {showChat && isComplete && (
          <aside className="glass w-80 rounded-3xl flex flex-col overflow-hidden shrink-0 z-20">
            <div className="px-5 py-4 border-b border-white/10 flex items-center justify-between bg-black/20">
              <div className="flex items-center gap-2.5">
                <MessageSquare size={14} className="text-[#C9A84C]" />
                <span style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-xs tracking-widest uppercase">Iterate</span>
              </div>
              <button onClick={() => setShowChat(false)} className="text-white/40 hover:text-white transition-colors text-xs">✕</button>
            </div>

            <div className="flex-1 overflow-auto p-5 space-y-4 flex flex-col">
              {promptHistory.length === 0 ? (
                <div className="flex-1 flex flex-col items-center justify-center text-center opacity-30 mt-10">
                  <MessageSquare size={32} className="mb-3" />
                  <p style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-xs leading-relaxed">
                    Modify your generated site with natural language.<br/><br/>
                    e.g. "Change the accent color to electric blue" or "Add a pricing section"
                  </p>
                </div>
              ) : (
                promptHistory.map((item, id) => (
                  <div key={id} className={`flex flex-col gap-1.5 ${item.role === 'user' ? 'items-end' : 'items-start'}`}>
                    <span style={{ fontFamily: "'JetBrains Mono', monospace" }} className="text-[9px] uppercase tracking-widest text-[#C9A84C]/50 px-1">
                      {item.role === 'user' ? 'YOU' : 'ENGINE'}
                    </span>
                    <div className={`text-xs px-3 py-2 rounded-xl max-w-[90%] whitespace-pre-wrap ${
                      item.role === 'user'
                        ? 'bg-[#C9A84C]/10 border border-[#C9A84C]/20 text-[#C9A84C]'
                        : 'bg-black/30 border border-white/10 text-white/80'
                    }`}>
                      {item.msg}
                    </div>
                  </div>
                ))
              )}
              {isPrompting && (
                <div className="flex gap-1.5 px-3 py-2 bg-black/30 w-16 items-center justify-center rounded-xl border border-white/10">
                  <span className="w-1.5 h-1.5 bg-[#C9A84C]/80 rounded-full animate-bounce" />
                  <span className="w-1.5 h-1.5 bg-[#C9A84C]/80 rounded-full animate-bounce" style={{ animationDelay: '0.1s' }} />
                  <span className="w-1.5 h-1.5 bg-[#C9A84C]/80 rounded-full animate-bounce" style={{ animationDelay: '0.2s' }} />
                </div>
              )}
            </div>

            <form onSubmit={handlePromptSubmit} className="p-4 bg-black/40 border-t border-white/10">
              <div className="relative flex items-center">
                <input
                  type="text"
                  placeholder="Describe your changes..."
                  disabled={isPrompting}
                  className="w-full bg-white/5 border border-white/15 rounded-xl pl-4 pr-10 py-3 text-sm outline-none focus:border-[#C9A84C]/50 transition-colors disabled:opacity-50"
                  value={promptText}
                  onChange={e => setPromptText(e.target.value)}
                />
                <button
                  type="submit"
                  disabled={!promptText.trim() || isPrompting}
                  className="absolute right-2 p-1.5 text-white/40 hover:text-[#C9A84C] disabled:opacity-30 transition-colors"
                >
                  <Send size={16} />
                </button>
              </div>
            </form>
          </aside>
        )}
      </div>
    </div>
  );
}
