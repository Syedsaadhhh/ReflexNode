import React from 'react';
import { useMission } from '../context/MissionContext';
import { Play, Terminal } from 'lucide-react';

export const IdleExperience: React.FC = () => {
  const {
    registeredProfiles,
    selectedProfileId,
    setSelectedProfileId,
    startEdgeRelease,
    startRehearsalDemo,
    isRunning,
    health,
  } = useMission();

  const selectedProfile = registeredProfiles.find((p) => p.id === selectedProfileId);

  return (
    <div className="border border-reflex-border bg-reflex-surface/90 rounded-lg p-6 font-mono text-xs shadow-sm">
      <div className="max-w-3xl mx-auto space-y-6 text-center md:text-left">
        {/* Pitch & Overview */}
        <div>
          <div className="inline-flex items-center space-x-2 px-2.5 py-1 rounded bg-reflex-card border border-reflex-border text-reflex-muted text-[11px] mb-3">
            <span className="w-2 h-2 rounded-full bg-reflex-green animate-pulse" />
            <span>BACKGROUND SIGNAL BRIDGE ACTIVE</span>
          </div>
          <h2 className="text-xl md:text-2xl font-bold text-reflex-text tracking-wide mb-2">
            Autonomous recovery for releases that fail after you leave.
          </h2>
          <p className="text-reflex-muted text-xs md:text-sm leading-relaxed">
            Reflex Node observes registered release processes in the background. When a release fails in production or staging, capability agents bid, Google OR-Tools assembles the smallest recovery crew, and the system atomically de-scopes and restores service health with zero human intervention.
          </p>
        </div>

        {/* Registered Workload Selector */}
        <div className="p-4 rounded-lg bg-reflex-card/60 border border-reflex-border space-y-3 text-left">
          <div className="flex items-center justify-between">
            <span className="text-reflex-text font-bold text-xs flex items-center space-x-2">
              <Terminal className="w-4 h-4 text-reflex-accent" />
              <span>REGISTERED RELEASE PROFILE</span>
            </span>
            <span className="text-[10px] text-reflex-muted">Source: reflex.yaml</span>
          </div>

          <div className="space-y-2">
            {registeredProfiles.map((p) => (
              <div
                key={p.id}
                onClick={() => setSelectedProfileId(p.id)}
                className={`p-3 rounded border cursor-pointer transition-all flex items-center justify-between ${
                  selectedProfileId === p.id
                    ? 'bg-blue-500/10 border-reflex-accent text-reflex-text'
                    : 'bg-reflex-surface/60 border-reflex-border/60 text-reflex-muted hover:border-reflex-borderHover'
                }`}
              >
                <div>
                  <div className="font-bold text-xs flex items-center space-x-2">
                    <span>{p.id}</span>
                    <span className="text-[10px] px-1.5 py-0.2 rounded bg-reflex-card text-reflex-muted">
                      {p.type}
                    </span>
                  </div>
                  <div className="text-[11px] text-reflex-muted mt-0.5">{p.description}</div>
                  <div className="text-[10px] text-reflex-subtle font-mono mt-1">
                    Command: {p.start_argv.join(' ')}
                  </div>
                </div>

                <div className="shrink-0 ml-3">
                  <span
                    className={`w-4 h-4 rounded-full border flex items-center justify-center ${
                      selectedProfileId === p.id
                        ? 'border-reflex-accent bg-reflex-accent text-white'
                        : 'border-reflex-subtle'
                    }`}
                  >
                    {selectedProfileId === p.id && <span className="w-1.5 h-1.5 bg-white rounded-full" />}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Action Button Strip */}
        <div className="flex flex-col sm:flex-row items-center space-y-2 sm:space-y-0 sm:space-x-3 pt-2">
          <button
            onClick={startEdgeRelease}
            disabled={isRunning}
            className="w-full sm:w-auto px-6 py-2.5 rounded font-bold text-xs bg-reflex-accent hover:bg-blue-600 text-white shadow-md transition-all flex items-center justify-center space-x-2 disabled:opacity-50"
          >
            <Play className="w-4 h-4 fill-current" />
            <span>RUN EDGE RELEASE (CANONICAL VERTICAL)</span>
          </button>

          <button
            onClick={startRehearsalDemo}
            disabled={isRunning}
            className="w-full sm:w-auto px-4 py-2.5 rounded text-xs bg-reflex-card border border-reflex-border hover:border-reflex-borderHover text-reflex-muted hover:text-reflex-text transition-all flex items-center justify-center space-x-1.5 disabled:opacity-50"
          >
            <span>RUN REHEARSAL PROFILE</span>
          </button>
        </div>
      </div>
    </div>
  );
};
