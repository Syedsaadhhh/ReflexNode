import React from 'react';
import { useMission } from '../context/MissionContext';
import { AgentNode } from './AgentNode';
import { Users, Cpu, CheckCircle, RefreshCw } from 'lucide-react';

export const AssemblyField: React.FC = () => {
  const { agents, award1, award2, currentAward, autonomyStep } = useMission();

  const award1Members = new Set(award1?.selected_agent_ids || []);
  const award2Members = new Set(award2?.selected_agent_ids || []);
  const currentMembers = new Set(currentAward?.selected_agent_ids || []);

  const isReauctioning = autonomyStep === 'PLAN INVALIDATED' || autonomyStep === 'RE-AUCTIONING';
  const isAward2Active = award2 !== null && currentAward?.id === award2.id;

  return (
    <div className="border border-reflex-border bg-reflex-surface/90 rounded-lg p-5 shadow-sm">
      {/* Section Header */}
      <div className="flex flex-col md:flex-row items-start md:items-center justify-between border-b border-reflex-border/60 pb-3.5 mb-4 gap-2">
        <div className="flex items-center space-x-3">
          <div className="w-8 h-8 rounded bg-reflex-card border border-reflex-border flex items-center justify-center text-reflex-accent">
            <Users className="w-4 h-4" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <h2 className="text-sm font-bold text-reflex-text tracking-wide font-mono">
                ASSEMBLY FIELD — CAPABILITY ROSTER
              </h2>
              <span className="text-[10px] px-2 py-0.5 rounded bg-reflex-card border border-reflex-border text-reflex-muted font-mono">
                OR-TOOLS CP-SAT SOLVER
              </span>
            </div>
            <p className="text-[11px] text-reflex-muted font-mono">
              Autonomous multi-agent coalition assembly and reassembly
            </p>
          </div>
        </div>

        {/* Live Coalition Award Status Banner */}
        <div className="font-mono text-xs">
          {isAward2Active && award2 ? (
            <div className="flex items-center space-x-2 px-3 py-1 rounded bg-reflex-greenBg border border-reflex-green text-reflex-green font-semibold">
              <CheckCircle className="w-3.5 h-3.5" />
              <span>AWARD 2 COMMITTED: [{award2.selected_agent_ids.join(', ').toUpperCase()}]</span>
            </div>
          ) : isReauctioning ? (
            <div className="flex items-center space-x-2 px-3 py-1 rounded bg-reflex-redBg border border-reflex-red text-reflex-red font-semibold animate-pulse">
              <RefreshCw className="w-3.5 h-3.5 animate-spin" />
              <span>REPAIR UNAVAILABLE → RE-AUCTIONING CREW</span>
            </div>
          ) : award1 ? (
            <div className="flex items-center space-x-2 px-3 py-1 rounded bg-blue-500/20 border border-reflex-accent text-reflex-accent font-semibold">
              <Users className="w-3.5 h-3.5" />
              <span>AWARD 1 COMMITTED: [{award1.selected_agent_ids.join(', ').toUpperCase()}]</span>
            </div>
          ) : (
            <div className="flex items-center space-x-2 px-3 py-1 rounded bg-reflex-card border border-reflex-border text-reflex-muted">
              <Cpu className="w-3.5 h-3.5 text-reflex-subtle" />
              <span>STANDBY — 4 REGISTERED CAPABILITIES</span>
            </div>
          )}
        </div>
      </div>

      {/* 4 Capability Nodes Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {(['investigator', 'repair', 'scope', 'release'] as const).map((aid) => (
          <AgentNode
            key={aid}
            agent={agents[aid]}
            isAward1Member={award1Members.has(aid)}
            isAward2Member={award2Members.has(aid)}
            isCurrentCoalition={currentMembers.has(aid)}
          />
        ))}
      </div>

      {/* Solver Decision Rationale Summary */}
      {currentAward?.evidence?.explanation && (
        <div className="mt-4 p-3 rounded bg-reflex-card/40 border border-reflex-border text-xs font-mono text-reflex-muted flex items-start space-x-2">
          <Cpu className="w-4 h-4 text-reflex-accent shrink-0 mt-0.5" />
          <div>
            <span className="text-reflex-text font-semibold">Solver Decision: </span>
            <span>{currentAward.evidence.explanation}</span>
            {currentAward.evidence.solver_wall_time_sec !== undefined && (
              <span className="text-reflex-subtle text-[10px] ml-2">
                (Solved in {(currentAward.evidence.solver_wall_time_sec * 1000).toFixed(1)}ms)
              </span>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
