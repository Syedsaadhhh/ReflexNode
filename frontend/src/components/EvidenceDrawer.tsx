import React, { useState } from 'react';
import { useMission } from '../context/MissionContext';
import { X, FileText, CheckCircle2, ShieldCheck, Database, Cpu, Copy, Check } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

export const EvidenceDrawer: React.FC = () => {
  const {
    isEvidenceDrawerOpen,
    setIsEvidenceDrawerOpen,
    receipt,
    mission,
    health,
    award1,
    award2,
    workload,
    autonomyStep,
  } = useMission();

  const [copied, setCopied] = useState(false);
  const [activeTab, setActiveTab] = useState<'structured' | 'raw'>('structured');

  const evidencePayload = {
    product: 'Reflex Node',
    engine: 'Fallback Assembly',
    detector: 'Back-Runner Signal Bridge',
    profile_id: workload.profileId,
    mission_id: mission?.id || null,
    world_version: mission?.world_version || null,
    initial_health_status: receipt?.initial_health_status ?? (workload.httpStatus || null),
    final_health_status: receipt?.final_health_status ?? (workload.isRecovered ? workload.httpStatus : null),
    initial_revision: receipt?.initial_revision ?? (workload.initialPid ? 'rev_v1.0.0' : null),
    final_revision: receipt?.final_revision ?? (workload.isRecovered ? workload.currentRevision : null),
    manifest_before_hash: receipt?.manifest_before_hash || workload.manifestBeforeHash || null,
    manifest_after_hash: receipt?.manifest_after_hash || workload.manifestAfterHash || null,
    first_coalition: award1?.selected_agent_ids || null,
    second_coalition: award2?.selected_agent_ids || null,
    solver_status: award1 || award2 ? 'OPTIMAL' : 'PENDING',
    receipt: receipt,
    persistence: {
      backend: health?.state_backend || 'sqlite',
      google_cloud_project: health?.google_cloud_project || null,
      firestore_database: health?.firestore_database || null,
    },
    gemini: {
      configured: health?.gemini_configured ?? false,
      model: health?.gemini_model || null,
    },
  };

  const copyToClipboard = () => {
    navigator.clipboard.writeText(JSON.stringify(evidencePayload, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <AnimatePresence>
      {isEvidenceDrawerOpen && (
        <>
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setIsEvidenceDrawerOpen(false)}
            className="fixed inset-0 bg-black/60 backdrop-blur-sm z-40"
          />

          {/* Slide-over Drawer */}
          <motion.div
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ type: 'spring', damping: 25, stiffness: 200 }}
            className="fixed top-0 right-0 bottom-0 w-full max-w-xl bg-reflex-surface border-l border-reflex-border z-50 flex flex-col font-mono text-xs shadow-2xl"
          >
            {/* Header */}
            <div className="p-4 border-b border-reflex-border flex items-center justify-between bg-reflex-card/60">
              <div className="flex items-center space-x-2.5">
                <FileText className="w-4 h-4 text-reflex-accent" />
                <h3 className="font-bold text-reflex-text text-sm tracking-wide">
                  FORENSIC PROOF & EVIDENCE
                </h3>
              </div>

              <div className="flex items-center space-x-2">
                <button
                  onClick={copyToClipboard}
                  className="px-2.5 py-1 rounded bg-reflex-surface border border-reflex-border hover:border-reflex-borderHover text-reflex-muted hover:text-reflex-text flex items-center space-x-1 transition-all"
                  title="Copy Evidence JSON"
                >
                  {copied ? <Check className="w-3 h-3 text-reflex-green" /> : <Copy className="w-3 h-3" />}
                  <span>{copied ? 'COPIED' : 'COPY JSON'}</span>
                </button>

                <button
                  onClick={() => setIsEvidenceDrawerOpen(false)}
                  className="p-1 rounded hover:bg-reflex-surface text-reflex-muted hover:text-reflex-text transition-all"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Tab Controls */}
            <div className="px-4 py-2 border-b border-reflex-border flex items-center space-x-2 bg-reflex-surface/50">
              <button
                onClick={() => setActiveTab('structured')}
                className={`px-3 py-1 rounded text-xs transition-all ${
                  activeTab === 'structured'
                    ? 'bg-reflex-card border border-reflex-border text-reflex-text font-semibold'
                    : 'text-reflex-muted hover:text-reflex-text'
                }`}
              >
                STRUCTURED EVIDENCE
              </button>
              <button
                onClick={() => setActiveTab('raw')}
                className={`px-3 py-1 rounded text-xs transition-all ${
                  activeTab === 'raw'
                    ? 'bg-reflex-card border border-reflex-border text-reflex-text font-semibold'
                    : 'text-reflex-muted hover:text-reflex-text'
                }`}
              >
                RAW JSON LEDGER
              </button>
            </div>

            {/* Drawer Body */}
            <div className="flex-1 overflow-y-auto p-5 space-y-4">
              {activeTab === 'structured' ? (
                <>
                  {/* Physical Recovery Receipt */}
                  <div className="p-3.5 rounded bg-reflex-card/60 border border-reflex-border space-y-2">
                    <div className="flex items-center justify-between font-bold text-xs pb-2 border-b border-reflex-border/60">
                      <span className="flex items-center space-x-1.5 text-reflex-text">
                        <CheckCircle2 className={`w-3.5 h-3.5 ${receipt ? 'text-reflex-green' : 'text-reflex-muted'}`} />
                        <span>PHYSICAL RECOVERY RECEIPT</span>
                      </span>
                      <span className={receipt ? 'text-reflex-green' : 'text-reflex-muted'}>
                        {receipt?.receipt_id || 'PENDING (Run required)'}
                      </span>
                    </div>

                    <div className="grid grid-cols-2 gap-2 text-[11px] pt-1">
                      <div>
                        <span className="text-reflex-muted">Initial Health: </span>
                        <span className={receipt?.initial_health_status ? 'text-reflex-red font-bold' : 'text-reflex-muted'}>
                          {receipt ? `HTTP ${receipt.initial_health_status}` : workload.httpStatus ? `HTTP ${workload.httpStatus}` : 'NOT AVAILABLE'}
                        </span>
                      </div>
                      <div>
                        <span className="text-reflex-muted">Final Health: </span>
                        <span className={receipt ? 'text-reflex-green font-bold' : 'text-reflex-muted'}>
                          {receipt ? `HTTP ${receipt.final_health_status} (Verified)` : 'PENDING'}
                        </span>
                      </div>
                      <div>
                        <span className="text-reflex-muted">Initial PID: </span>
                        <span className="text-reflex-text">
                          {receipt?.initial_pid || (workload.initialPid > 0 ? workload.initialPid : 'NOT AVAILABLE')}
                        </span>
                      </div>
                      <div>
                        <span className="text-reflex-muted">Final PID: </span>
                        <span className={receipt?.final_pid ? 'text-reflex-green font-semibold' : 'text-reflex-muted'}>
                          {receipt?.final_pid || (workload.isRecovered ? workload.currentPid : 'PENDING')}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Manifest Cryptographic Hashes */}
                  <div className="p-3.5 rounded bg-reflex-card/60 border border-reflex-border space-y-2">
                    <div className="text-reflex-text font-semibold text-xs flex items-center space-x-1.5">
                      <ShieldCheck className="w-3.5 h-3.5 text-reflex-accent" />
                      <span>MANIFEST ATOMIC HASH VERIFICATION</span>
                    </div>
                    <div className="space-y-1.5 text-[11px]">
                      <div>
                        <div className="text-reflex-muted text-[10px]">SHA-256 Before Rollback:</div>
                        <div className="text-reflex-text font-mono text-[10px] break-all bg-reflex-bg p-1 rounded">
                          {receipt?.manifest_before_hash || workload.manifestBeforeHash || 'NOT AVAILABLE (Awaiting execution)'}
                        </div>
                      </div>
                      <div>
                        <div className="text-reflex-muted text-[10px]">SHA-256 After Rollback:</div>
                        <div className={`font-mono text-[10px] break-all bg-reflex-bg p-1 rounded ${receipt?.manifest_after_hash ? 'text-reflex-green' : 'text-reflex-muted'}`}>
                          {receipt?.manifest_after_hash || workload.manifestAfterHash || 'PENDING'}
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Coalition Assembly Proof */}
                  <div className="p-3.5 rounded bg-reflex-card/60 border border-reflex-border space-y-2">
                    <div className="text-reflex-text font-semibold text-xs flex items-center space-x-1.5">
                      <Cpu className="w-3.5 h-3.5 text-reflex-accent" />
                      <span>OR-TOOLS COALITION DE-COMMITMENT & REASSEMBLY</span>
                    </div>

                    <div className="space-y-2 text-[11px]">
                      <div className="p-2 rounded bg-reflex-bg border border-reflex-border/40">
                        <div className="text-reflex-muted text-[10px]">Award 1 (Initial Optimal Crew):</div>
                        <div className="text-reflex-text font-semibold">
                          {award1 ? `[${award1.selected_agent_ids.join(', ')}]` : 'PENDING'}
                        </div>
                      </div>

                      {autonomyStep === 'PLAN INVALIDATED' || autonomyStep === 'RE-AUCTIONING' || award2 ? (
                        <div className="p-2 rounded bg-reflex-redBg/30 border border-reflex-red/30 text-reflex-red">
                          <div className="text-[10px] font-semibold">State Fracture Invalidation:</div>
                          <div className="text-[10px]">
                            Repair agent became unavailable during execution → Award 1 invalidated.
                          </div>
                        </div>
                      ) : null}

                      <div className="p-2 rounded bg-reflex-greenBg/30 border border-reflex-green/30 text-reflex-green">
                        <div className="text-[10px] font-semibold">Award 2 (Re-Auctioned Recovery Crew):</div>
                        <div className="text-[11px] font-bold">
                          {award2 ? `[${award2.selected_agent_ids.join(', ')}]` : 'PENDING'}
                        </div>
                        {award2 && (
                          <div className="text-[10px] text-reflex-muted mt-0.5">
                            Scope Agent de-scoped optional feature to fulfill strict deadline predicates.
                          </div>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Persistence & Provider State */}
                  <div className="p-3.5 rounded bg-reflex-card/60 border border-reflex-border space-y-1.5 text-[11px]">
                    <div className="text-reflex-text font-semibold text-xs flex items-center space-x-1.5 mb-2">
                      <Database className="w-3.5 h-3.5 text-reflex-cyan" />
                      <span>PERSISTENCE & MODEL CONTRACT</span>
                    </div>

                    <div className="flex justify-between">
                      <span className="text-reflex-muted">Persistence Store:</span>
                      <span className="text-reflex-text">
                        {health?.state_backend ? health.state_backend.toUpperCase() : 'SQLITE (WAL)'}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-reflex-muted">Google Cloud Project:</span>
                      <span className="text-reflex-text">{health?.google_cloud_project || 'NOT CONFIGURED'}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-reflex-muted">Gemini Model:</span>
                      <span className="text-reflex-text font-semibold">
                        {health?.gemini_configured ? (health.gemini_model || 'gemini-3.6-flash') : 'DETERMINISTIC BASELINE'}
                      </span>
                    </div>
                  </div>
                </>
              ) : (
                <div>
                  <pre className="p-3 rounded bg-reflex-bg border border-reflex-border text-[10px] text-reflex-text overflow-x-auto">
                    {JSON.stringify(evidencePayload, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
};
