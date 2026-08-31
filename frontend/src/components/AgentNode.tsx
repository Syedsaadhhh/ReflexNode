import React from 'react';
import { AgentCard } from '../types';
import { Shield, Wrench, Search, Scissors, Cpu, Check } from 'lucide-react';
import { motion } from 'framer-motion';

interface AgentNodeProps {
  agent: AgentCard;
  isAward1Member: boolean;
  isAward2Member: boolean;
  isCurrentCoalition: boolean;
}

const AGENT_ICONS = {
  investigator: Search,
  repair: Wrench,
  scope: Scissors,
  release: Shield,
};

export const AgentNode: React.FC<AgentNodeProps> = ({
  agent,
  isAward1Member,
  isAward2Member,
  isCurrentCoalition,
}) => {
  const Icon = AGENT_ICONS[agent.id] || Cpu;
  const bid = agent.currentBid;
  const isUnavailable = !agent.available || agent.status === 'UNAVAILABLE';
  const isSubmitted = bid && bid.status === 'SUBMITTED';
  const isDeclined = bid && bid.status === 'DECLINED';

  let borderStyle = 'border-reflex-border bg-reflex-card/40';
  let badgeStyle = 'bg-reflex-surface text-reflex-muted border-reflex-border';

  if (isUnavailable) {
    borderStyle = 'border-reflex-red/60 bg-reflex-redBg/30 opacity-70';
    badgeStyle = 'bg-reflex-redBg text-reflex-red border-reflex-red/40';
  } else if (isCurrentCoalition) {
    borderStyle = 'border-reflex-green/80 bg-reflex-greenBg/30 shadow-md shadow-reflex-green/5';
    badgeStyle = 'bg-reflex-greenBg text-reflex-green border-reflex-green/50';
  } else if (isSubmitted) {
    borderStyle = 'border-reflex-accent/60 bg-blue-500/10 shadow-sm';
    badgeStyle = 'bg-blue-500/20 text-reflex-accent border-reflex-accent/40';
  } else if (agent.status === 'BIDDING') {
    borderStyle = 'border-reflex-amber/60 bg-reflex-amberBg animate-pulse';
    badgeStyle = 'bg-reflex-amberBg text-reflex-amber border-reflex-amber/40';
  }

  return (
    <motion.div
      layout
      initial={{ opacity: 0, scale: 0.96 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.2 }}
      className={`rounded-lg border p-4 font-mono text-xs flex flex-col justify-between transition-all ${borderStyle}`}
    >
      <div>
        {/* Top Header */}
        <div className="flex items-center justify-between mb-2.5">
          <div className="flex items-center space-x-2">
            <div
              className={`w-7 h-7 rounded flex items-center justify-center border ${
                isCurrentCoalition
                  ? 'bg-reflex-green/20 border-reflex-green text-reflex-green'
                  : isUnavailable
                  ? 'bg-reflex-red/20 border-reflex-red text-reflex-red'
                  : 'bg-reflex-surface border-reflex-border text-reflex-accent'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
            </div>
            <div>
              <div className="font-bold text-reflex-text text-xs tracking-wide">
                {agent.name.toUpperCase()}
              </div>
              <div className="text-[10px] text-reflex-muted leading-tight">{agent.role}</div>
            </div>
          </div>

          <span className={`text-[10px] px-2 py-0.5 rounded border font-semibold ${badgeStyle}`}>
            {isUnavailable
              ? 'UNAVAILABLE'
              : isCurrentCoalition
              ? 'COALITION AWARD'
              : agent.status}
          </span>
        </div>

        {/* Capabilities List */}
        <div className="mb-3">
          <div className="text-[10px] text-reflex-subtle mb-1">CAPABILITIES:</div>
          <div className="flex flex-wrap gap-1">
            {agent.capabilities.map((cap) => {
              const isOffered = bid?.offered_capabilities.includes(cap);
              return (
                <span
                  key={cap}
                  className={`text-[10px] px-1.5 py-0.5 rounded border ${
                    isOffered
                      ? 'bg-reflex-accent/20 border-reflex-accent/50 text-reflex-text font-semibold'
                      : 'bg-reflex-surface/60 border-reflex-border/60 text-reflex-muted'
                  }`}
                >
                  {cap}
                </span>
              );
            })}
          </div>
        </div>

        {/* Bid Details */}
        {bid && (
          <div className="pt-2 border-t border-reflex-border/40 text-[11px] space-y-1.5">
            <div className="flex items-center justify-between text-reflex-muted">
              <span>Risk: <span className="text-reflex-text">{bid.risk}</span></span>
              <span>Cost: <span className="text-reflex-text">${bid.cost}</span></span>
              <span>Time: <span className="text-reflex-text">{bid.duration_minutes}m</span></span>
            </div>
            {bid.rationale && (
              <p className="text-[10px] text-reflex-muted/90 italic line-clamp-2 bg-reflex-surface/80 p-1.5 rounded border border-reflex-border/40">
                "{bid.rationale}"
              </p>
            )}
            {bid.model_id && (
              <div className="text-[9px] text-reflex-subtle flex items-center justify-between pt-0.5">
                <span>Model: {bid.model_id}</span>
                <span>Source: {bid.source}</span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Coalition Membership Tag */}
      <div className="mt-3 pt-2 border-t border-reflex-border/40 flex items-center justify-between text-[10px]">
        <div className="text-reflex-subtle">
          {isAward1Member && <span className="text-reflex-muted mr-1.5">[Award 1]</span>}
          {isAward2Member && <span className="text-reflex-green font-semibold">[Award 2]</span>}
        </div>
        {isCurrentCoalition && (
          <span className="text-reflex-green flex items-center space-x-1 font-semibold">
            <Check className="w-3 h-3" />
            <span>Active Recovery Crew</span>
          </span>
        )}
      </div>
    </motion.div>
  );
};
