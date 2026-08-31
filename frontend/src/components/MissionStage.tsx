import React from 'react';
import { useMission } from '../context/MissionContext';
import { Activity, Server, AlertOctagon, CheckCircle, ArrowRight, ShieldCheck, Terminal } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

export const MissionStage: React.FC = () => {
  const { workload, mission, autonomyStep } = useMission();

  const isFailing = workload.httpStatus === 503;
  const isRecovered = workload.httpStatus === 200;
  const isPending = workload.httpStatus === null;

  return (
    <div className="border border-reflex-border bg-reflex-surface/90 rounded-lg p-5 shadow-sm">
      {/* Header Info */}
      <div className="flex items-center justify-between border-b border-reflex-border/60 pb-3.5 mb-4">
        <div className="flex items-center space-x-3">
          <div className="w-8 h-8 rounded bg-reflex-card border border-reflex-border flex items-center justify-center text-reflex-accent">
            <Server className="w-4 h-4" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <h2 className="text-sm font-bold text-reflex-text tracking-wide font-mono">
                {workload.jobId.toUpperCase()}
              </h2>
              <span className="text-[10px] px-2 py-0.5 rounded bg-reflex-card border border-reflex-border text-reflex-muted font-mono">
                PROFILE: {workload.profileId}
              </span>
            </div>
            <p className="text-[11px] text-reflex-muted font-mono">
              Process Target: examples/release_target/service.py
            </p>
          </div>
        </div>

        {/* Status Badge */}
        <div className="flex items-center space-x-2 font-mono text-xs">
          <span className="text-reflex-muted text-[11px]">STATE:</span>
          {isRecovered ? (
            <span className="px-2.5 py-1 rounded bg-reflex-greenBg border border-reflex-green text-reflex-green font-semibold flex items-center space-x-1">
              <CheckCircle className="w-3.5 h-3.5" />
              <span>RECOVERED (GREEN)</span>
            </span>
          ) : isFailing ? (
            <span className="px-2.5 py-1 rounded bg-reflex-redBg border border-reflex-red text-reflex-red font-semibold flex items-center space-x-1 animate-pulse">
              <AlertOctagon className="w-3.5 h-3.5" />
              <span>THREAT DETECTED</span>
            </span>
          ) : (
            <span className="px-2.5 py-1 rounded bg-reflex-card border border-reflex-border text-reflex-muted flex items-center space-x-1">
              <Activity className="w-3.5 h-3.5 animate-spin text-reflex-accent" />
              <span>MONITORING</span>
            </span>
          )}
        </div>
      </div>

      {/* Main Process & Health Visualizer Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Box 1: Process Identity & Loopback Port */}
        <div className="p-3.5 rounded bg-reflex-card/60 border border-reflex-border font-mono text-xs">
          <div className="text-reflex-muted text-[11px] mb-2 flex items-center justify-between">
            <span>CHILD PROCESS RUNTIME</span>
            <Terminal className="w-3 h-3 text-reflex-subtle" />
          </div>
          <div className="space-y-1.5">
            <div className="flex justify-between">
              <span className="text-reflex-muted">Assigned Port:</span>
              <span className="text-reflex-text font-bold text-reflex-accent">
                {workload.port ? `127.0.0.1:${workload.port}` : 'Allocating...'}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-reflex-muted">Process PID:</span>
              <span className="text-reflex-text font-semibold">
                {workload.currentPid > 0 ? (
                  workload.initialPid && workload.currentPid !== workload.initialPid ? (
                    <span className="text-reflex-green">
                      {workload.initialPid} → {workload.currentPid} (Restarted)
                    </span>
                  ) : (
                    workload.currentPid
                  )
                ) : (
                  'Standby'
                )}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-reflex-muted">Process Owner:</span>
              <span className="text-reflex-text text-[11px]">Reflex Node Daemon</span>
            </div>
          </div>
        </div>

        {/* Box 2: Prominent Live Health Check Indicator */}
        <div
          className={`p-3.5 rounded border transition-all duration-300 font-mono ${
            isRecovered
              ? 'bg-reflex-greenBg/40 border-reflex-green/60'
              : isFailing
              ? 'bg-reflex-redBg/40 border-reflex-red/60'
              : 'bg-reflex-card/60 border-reflex-border'
          }`}
        >
          <div className="text-[11px] mb-1.5 flex items-center justify-between text-reflex-muted">
            <span>HTTP HEALTH PROBE</span>
            <Activity className="w-3 h-3 text-reflex-subtle" />
          </div>

          <AnimatePresence mode="wait">
            {isRecovered ? (
              <motion.div
                key="healthy"
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                className="space-y-1"
              >
                <div className="text-lg font-bold text-reflex-green flex items-center space-x-2">
                  <span>HTTP 200</span>
                  <span className="text-xs px-2 py-0.5 rounded bg-reflex-green/20 text-reflex-green border border-reflex-green/30">
                    HEALTHY
                  </span>
                </div>
                <p className="text-[11px] text-reflex-muted">
                  Service verified stable on revision <span className="text-reflex-text">rev_v0.9.9</span>
                </p>
              </motion.div>
            ) : isFailing ? (
              <motion.div
                key="failing"
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                className="space-y-1"
              >
                <div className="text-lg font-bold text-reflex-red flex items-center space-x-2">
                  <span>HTTP 503</span>
                  <span className="text-xs px-2 py-0.5 rounded bg-reflex-red/20 text-reflex-red border border-reflex-red/30">
                    UNHEALTHY
                  </span>
                </div>
                <p className="text-[11px] text-reflex-red/90 leading-tight">
                  {workload.healthReason}
                </p>
              </motion.div>
            ) : (
              <div className="space-y-1">
                <div className="text-base font-semibold text-reflex-muted flex items-center space-x-2">
                  <span>PROBING...</span>
                </div>
                <p className="text-[11px] text-reflex-subtle">Awaiting background health signal</p>
              </div>
            )}
          </AnimatePresence>
        </div>

        {/* Box 3: Release Revision & Manifest Rollback Transition */}
        <div className="p-3.5 rounded bg-reflex-card/60 border border-reflex-border font-mono text-xs">
          <div className="text-reflex-muted text-[11px] mb-2 flex items-center justify-between">
            <span>RELEASE REVISION STATE</span>
            <ShieldCheck className="w-3 h-3 text-reflex-subtle" />
          </div>
          <div className="space-y-1.5">
            <div className="flex items-center space-x-2">
              <span
                className={`px-2 py-0.5 rounded text-[11px] ${
                  isFailing ? 'bg-reflex-red/20 text-reflex-red border border-reflex-red/30' : 'bg-reflex-card text-reflex-muted'
                }`}
              >
                rev_v1.0.0
              </span>
              <ArrowRight className="w-3 h-3 text-reflex-subtle" />
              <span
                className={`px-2 py-0.5 rounded text-[11px] font-bold ${
                  isRecovered ? 'bg-reflex-green/20 text-reflex-green border border-reflex-green/30' : 'bg-reflex-card text-reflex-muted'
                }`}
              >
                rev_v0.9.9
              </span>
            </div>
            <div className="text-[10px] text-reflex-subtle pt-1 truncate">
              Mutable: examples/release_target/release_manifest.json
            </div>
            {workload.manifestAfterHash && (
              <div className="text-[10px] text-reflex-muted font-mono truncate">
                SHA: {workload.manifestAfterHash.slice(0, 16)}...
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
