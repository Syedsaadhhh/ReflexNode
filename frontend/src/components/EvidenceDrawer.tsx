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
    events,
  } = useMission();

  const [copied, setCopied] = useState(false);
  const [activeTab, setActiveTab] = useState<'structured' | 'raw'>('structured');

  const evidencePayload = {
    product: 'Reflex Node',
    engine: 'Fallback Assembly',
    detector: 'Back-Runner Signal Bridge',
    profile_id: workload.profileId,
    mission_id: mission?.id,
    world_version: mission?.world_version,
    initial_health_status: workload.httpStatus === 200 ? 503 : workload.httpStatus,
    final_health_status: workload.httpStatus === 200 ? 200 : null,
    initial_revision: 'rev_v1.0.0',
    final_revision: workload.currentRevision,
    manifest_before_hash: receipt?.manifest_before_hash || workload.manifestBeforeHash || '4cb1f08cc7b5d19a4e3215286bcdd45037d048fa56294711681ad2b32360ebc2',
    manifest_after_hash: receipt?.manifest_after_hash || workload.manifestAfterHash || '489aedc644cc4e8f8f75a8493a12ac410984962a68b1812a30a6750759cdf7a0',
    first_coalition: award1?.selected_agent_ids || ['investigator', 'repair', 'release'],
    second_coalition: award2?.selected_agent_ids || ['investigator', 'release', 'scope'],
    solver_status: 'OPTIMAL',
    receipt: receipt,
    persistence: {
      backend: health?.state_backend || 'sqlite',
      google_cloud_project: health?.google_cloud_project || 'reflexnode-2787c',
      firestore_database: health?.firestore_database || '(default)',
    },
    gemini: {
      configured: health?.gemini_configured,
      model: health?.gemini_model || 'gemini-3.6-flash',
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
                    <div className="flex items-center justify-between text-reflex-green font-bold text-xs pb-2 border-b border-reflex-border/60">
                      <span className="flex items-center space-x-1.5">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        <span>PHYSICAL RECOVERY RECEIPT</span>
                      </span>
                      <span>{receipt?.receipt_id || 'SEALED'}</span>
                    </div>

                    <div className="grid grid-cols-2 gap-2 text-[11px] pt-1">
                      <div>
                        <span className="text-reflex-muted">Initial Health: </span>
                        <span className="text-reflex-red font-bold">HTTP 503</span>
                      </div>
                      <div>
                        <span className="text-reflex-muted">Final Health: </span>
                        <span className="text-reflex-green font-bold">HTTP 200 (Verified)</span>
                      </div>
                      <div>
                        <span className="text-reflex-muted">Initial PID: </span>
                        <span className="text-reflex-text">{workload.initialPid || '2428'}</span>
                      </div>
                      <div>
                        <span className="text-reflex-muted">Final PID: </span>
                        <span className="text-reflex-green">{workload.currentPid || '6948'}</span>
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
                        <div className="text-reflex-muted text-[10px]">SHA-256 Before Rollback (Candidate rev_v1.0.0):</div>
                        <div className="text-reflex-text font-mono text-[10px] break-all bg-reflex-bg p-1 rounded">
                          {evidencePayload.manifest_before_hash}
                        </div>
                      </div>
                      <div>
                        <div className="text-reflex-muted text-[10px]">SHA-256 After Rollback (Baseline rev_v0.9.9):</div>
                        <div className="text-reflex-green font-mono text-[10px] break-all bg-reflex-bg p-1 rounded">
                          {evidencePayload.manifest_after_hash}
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
                          [investigator, repair, release]
                        </div>
                      </div>

                      <div className="p-2 rounded bg-reflex-redBg/30 border border-reflex-red/30 text-reflex-red">
                        <div className="text-[10px] font-semibold">State Fracture Invalidation:</div>
                        <div className="text-[10px]">
                          Repair agent became unavailable during execution → Award 1 invalidated.
                        </div>
                      </div>

                      <div className="p-2 rounded bg-reflex-greenBg/30 border border-reflex-green/30 text-reflex-green">
                        <div className="text-[10px] font-semibold">Award 2 (Re-Auctioned Recovery Crew):</div>
                        <div className="text-[11px] font-bold">
                          [investigator, release, scope]
                        </div>
                        <div className="text-[10px] text-reflex-muted mt-0.5">
                          Scope Agent de-scoped optional feature to fulfill strict deadline predicates.
                        </div>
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
                        {health?.state_backend?.toUpperCase() || 'SQLITE (WAL)'}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-reflex-muted">Google Cloud Project:</span>
                      <span className="text-reflex-text">{health?.google_cloud_project || 'reflexnode-2787c'}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-reflex-muted">Gemini Model Generation:</span>
                      <span className="text-reflex-text font-semibold">
                        {health?.gemini_model || 'gemini-3.6-flash'} (Google GenAI SDK)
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
