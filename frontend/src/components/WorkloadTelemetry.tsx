import React from 'react';
import { useMission } from '../context/MissionContext';
import { Terminal, Shield, Database, Cpu, Activity } from 'lucide-react';

export const WorkloadTelemetry: React.FC = () => {
  const { workload, mission, health, autonomyStep } = useMission();

  return (
    <div className="border border-reflex-border bg-reflex-surface/90 rounded-lg p-5 shadow-sm font-mono text-xs">
      <div className="flex items-center space-x-2 border-b border-reflex-border/60 pb-3 mb-3.5">
        <Terminal className="w-4 h-4 text-reflex-accent" />
        <h3 className="font-bold text-reflex-text tracking-wide text-xs">
          WORKLOAD & RUNTIME TELEMETRY
        </h3>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-[11px]">
        {/* Metric 1 */}
        <div className="p-2.5 rounded bg-reflex-card/60 border border-reflex-border">
          <div className="text-reflex-muted text-[10px] mb-1">LOOPBACK BINDING</div>
          <div className="text-reflex-text font-bold">
            {workload.port ? `127.0.0.1:${workload.port}` : 'Unassigned'}
          </div>
          <div className="text-reflex-subtle text-[10px] mt-0.5">Dynamic Port Allocator</div>
        </div>

        {/* Metric 2 */}
        <div className="p-2.5 rounded bg-reflex-card/60 border border-reflex-border">
          <div className="text-reflex-muted text-[10px] mb-1">PID LIFECYCLE</div>
          <div className="text-reflex-text font-bold">
            {workload.currentPid > 0 ? (
              workload.initialPid && workload.currentPid !== workload.initialPid ? (
                <span className="text-reflex-green">
                  {workload.initialPid} → {workload.currentPid}
                </span>
              ) : (
                workload.currentPid
              )
            ) : (
              'Standby'
            )}
          </div>
          <div className="text-reflex-subtle text-[10px] mt-0.5">Process Ownership Verified</div>
        </div>

        {/* Metric 3 */}
        <div className="p-2.5 rounded bg-reflex-card/60 border border-reflex-border">
          <div className="text-reflex-muted text-[10px] mb-1">STATE MACHINE VERSION</div>
          <div className="text-reflex-text font-bold">
            World Version {mission?.world_version || 1}
          </div>
          <div className="text-reflex-subtle text-[10px] mt-0.5">CAS Optimistic Locking</div>
        </div>

        {/* Metric 4 */}
        <div className="p-2.5 rounded bg-reflex-card/60 border border-reflex-border">
          <div className="text-reflex-muted text-[10px] mb-1">AUTONOMY POLICY</div>
          <div className="text-reflex-text font-bold">Level 3 (Pre-Authorized)</div>
          <div className="text-reflex-subtle text-[10px] mt-0.5">Zero Human Intervention</div>
        </div>
      </div>
    </div>
  );
};
