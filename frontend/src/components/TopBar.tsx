import React from 'react';
import { useMission } from '../context/MissionContext';
import { Database, Sparkles, FileText, Play, RotateCcw } from 'lucide-react';

export const TopBar: React.FC = () => {
  const {
    health,
    mission,
    sseState,
    isRunning,
    startEdgeRelease,
    rearmReferenceRun,
    isEvidenceDrawerOpen,
    setIsEvidenceDrawerOpen,
  } = useMission();

  const isGeminiActive = health?.gemini_configured;
  const isFirestoreActive = health?.firestore_active || health?.state_backend === 'firestore';

  return (
    <header className="border-b border-reflex-border bg-reflex-surface/90 backdrop-blur px-6 py-3 sticky top-0 z-30 flex items-center justify-between">
      {/* Product Brand & Operating Surface */}
      <div className="flex items-center space-x-4">
        <div className="flex items-center space-x-2.5">
          <div className="w-7 h-7 rounded bg-reflex-card border border-reflex-border flex items-center justify-center text-reflex-text font-mono font-bold text-sm shadow-sm">
            <span className="text-reflex-accent">R</span>
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-bold tracking-wider text-sm text-reflex-text">REFLEX NODE</span>
              <span className="text-[10px] px-1.5 py-0.5 rounded bg-reflex-card border border-reflex-border text-reflex-muted font-mono">
                ASSEMBLY BAY
              </span>
            </div>
            <p className="text-[11px] text-reflex-muted leading-tight">Autonomous Edge Release Recovery Agent</p>
          </div>
        </div>
      </div>

      {/* System Status Indicators */}
      <div className="hidden md:flex items-center space-x-3 text-xs font-mono">
        {/* SSE Stream State */}
        <div className="flex items-center space-x-1.5 px-2.5 py-1 rounded bg-reflex-card border border-reflex-border">
          <span
            className={`w-2 h-2 rounded-full ${
              sseState === 'CONNECTED' ? 'bg-reflex-green animate-pulse' : 'bg-reflex-amber'
            }`}
          />
          <span className="text-reflex-muted text-[11px]">STREAM:</span>
          <span className="text-reflex-text font-medium text-[11px]">{sseState}</span>
        </div>

        {/* Gemini Provider */}
        <div className="flex items-center space-x-1.5 px-2.5 py-1 rounded bg-reflex-card border border-reflex-border">
          <Sparkles className="w-3 h-3 text-reflex-accent" />
          <span className="text-reflex-muted text-[11px]">BIDDER:</span>
          <span className="text-reflex-text text-[11px]">
            {isGeminiActive ? health?.gemini_model || 'gemini-3.6-flash' : 'Deterministic'}
          </span>
        </div>

        {/* Persistence Store */}
        <div className="flex items-center space-x-1.5 px-2.5 py-1 rounded bg-reflex-card border border-reflex-border">
          <Database className="w-3 h-3 text-reflex-cyan" />
          <span className="text-reflex-muted text-[11px]">STORE:</span>
          <span className="text-reflex-text text-[11px]">
            {isFirestoreActive ? 'Firestore' : 'SQLite (WAL)'}
          </span>
        </div>

        {/* Active Mission Tag */}
        {mission && (
          <div className="flex items-center space-x-1.5 px-2.5 py-1 rounded bg-reflex-card border border-reflex-border">
            <span className="text-reflex-muted text-[11px]">MISSION:</span>
            <span className="text-reflex-text text-[11px] font-semibold">{mission.id.slice(0, 16)}</span>
            <span className="text-reflex-subtle text-[10px]">v{mission.world_version}</span>
          </div>
        )}
      </div>

      {/* Primary Action Controls */}
      <div className="flex items-center space-x-2.5">
        <button
          onClick={() => setIsEvidenceDrawerOpen(!isEvidenceDrawerOpen)}
          className={`flex items-center space-x-1.5 px-3 py-1.5 rounded text-xs font-mono border transition-all ${
            isEvidenceDrawerOpen
              ? 'bg-reflex-accent/20 border-reflex-accent text-reflex-text'
              : 'bg-reflex-card border-reflex-border hover:border-reflex-borderHover text-reflex-muted hover:text-reflex-text'
          }`}
          title="Toggle Forensic Evidence Drawer"
        >
          <FileText className="w-3.5 h-3.5" />
          <span>EVIDENCE</span>
        </button>

        <button
          onClick={rearmReferenceRun}
          disabled={isRunning}
          className="flex items-center space-x-1.5 px-3 py-1.5 rounded text-xs font-mono bg-reflex-card border border-reflex-border hover:border-reflex-borderHover text-reflex-muted hover:text-reflex-text transition-all disabled:opacity-50"
          title="Re-arm reference workload for a clean run"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          <span>RE-ARM REFERENCE RUN</span>
        </button>

        <button
          onClick={startEdgeRelease}
          disabled={isRunning}
          className="flex items-center space-x-2 px-4 py-1.5 rounded text-xs font-mono font-semibold bg-reflex-accent hover:bg-blue-600 text-white shadow-sm transition-all disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <Play className="w-3.5 h-3.5 fill-current" />
          <span>{isRunning ? 'AGENT ACTING...' : 'LAUNCH REGISTERED RELEASE'}</span>
        </button>
      </div>
    </header>
  );
};
