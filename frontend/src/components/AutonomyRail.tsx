import React from 'react';
import { useMission } from '../context/MissionContext';
import { AlertTriangle, Users, Play, RefreshCw, CheckCircle2, Activity, Cpu } from 'lucide-react';

const STAGES = [
  { id: 'OBSERVING', label: '1. OBSERVING', icon: Activity },
  { id: 'THREAT DETECTED', label: '2. THREAT DETECTED', icon: AlertTriangle },
  { id: 'BIDDING', label: '3. GEMINI BIDDING', icon: Cpu },
  { id: 'COALITION COMMITTED', label: '4. AWARD 1 COMMITTED', icon: Users },
  { id: 'PLAN INVALIDATED', label: '5. PLAN INVALIDATED', icon: RefreshCw },
  { id: 'RE-AUCTIONING', label: '6. RE-AUCTION / AWARD 2', icon: Users },
  { id: 'VERIFYING', label: '7. HEALTH VERIFYING', icon: Play },
  { id: 'GREEN', label: '8. RELEASE GREEN', icon: CheckCircle2 },
];

export const AutonomyRail: React.FC = () => {
  const { autonomyStep, osAlertNotice } = useMission();

  const getStageIndex = (step: string) => {
    switch (step) {
      case 'OBSERVING':
        return 0;
      case 'THREAT DETECTED':
        return 1;
      case 'BIDDING':
        return 2;
      case 'COALITION COMMITTED':
      case 'EXECUTING':
        return 3;
      case 'PLAN INVALIDATED':
        return 4;
      case 'RE-AUCTIONING':
      case 'RECOVERING':
        return 5;
      case 'VERIFYING':
        return 6;
      case 'GREEN':
        return 7;
      default:
        return 0;
    }
  };

  const currentIndex = getStageIndex(autonomyStep);

  return (
    <div className="border-b border-reflex-border bg-reflex-surface/50 px-6 py-2.5 flex flex-col md:flex-row items-center justify-between gap-3 text-xs font-mono">
      {/* Stages Rail */}
      <div className="flex items-center space-x-1.5 overflow-x-auto w-full md:w-auto scrollbar-none">
        {STAGES.map((st, idx) => {
          const isPassed = idx < currentIndex;
          const isCurrent = idx === currentIndex;
          const Icon = st.icon;

          let badgeColor = 'text-reflex-subtle border-reflex-border/40 bg-reflex-bg/40';
          let textColor = 'text-reflex-subtle';

          if (isCurrent) {
            if (st.id === 'THREAT DETECTED' || st.id === 'PLAN INVALIDATED') {
              badgeColor = 'border-reflex-red bg-reflex-redBg text-reflex-red shadow-sm';
              textColor = 'text-reflex-red font-semibold';
            } else if (st.id === 'GREEN') {
              badgeColor = 'border-reflex-green bg-reflex-greenBg text-reflex-green shadow-sm';
              textColor = 'text-reflex-green font-semibold';
            } else {
              badgeColor = 'border-reflex-accent bg-blue-500/10 text-reflex-accent shadow-sm';
              textColor = 'text-reflex-text font-semibold';
            }
          } else if (isPassed) {
            badgeColor = 'border-reflex-border text-reflex-muted bg-reflex-card';
            textColor = 'text-reflex-muted';
          }

          return (
            <div key={st.id} className="flex items-center space-x-1 shrink-0">
              <div
                className={`flex items-center space-x-1.5 px-2.5 py-1 rounded border transition-all ${badgeColor}`}
              >
                <Icon className="w-3 h-3" />
                <span className={`text-[11px] ${textColor}`}>{st.label}</span>
              </div>
              {idx < STAGES.length - 1 && (
                <span className="text-reflex-subtle text-[10px] px-0.5">→</span>
              )}
            </div>
          );
        })}
      </div>

      {/* OS Alert Dispatch Indicator */}
      {osAlertNotice && (
        <div className="flex items-center space-x-2 shrink-0 px-2.5 py-1 rounded bg-reflex-card border border-reflex-border text-[11px]">
          <span className="w-1.5 h-1.5 rounded-full bg-reflex-accent animate-ping" />
          <span className="text-reflex-muted">OS ALERT:</span>
          <span className="text-reflex-text">{osAlertNotice.subtitle}</span>
        </div>
      )}
    </div>
  );
};
