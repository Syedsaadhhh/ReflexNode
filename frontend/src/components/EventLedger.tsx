import React, { useState } from 'react';
import { useMission } from '../context/MissionContext';
import { ListFilter, ChevronDown, ChevronRight } from 'lucide-react';
import { BackendEvent } from '../types';

export const EventLedger: React.FC = () => {
  const { events } = useMission();
  const [expandedEventId, setExpandedEventId] = useState<string | null>(null);

  const toggleExpand = (id: string) => {
    setExpandedEventId(expandedEventId === id ? null : id);
  };

  const getEventBadgeColor = (type: string) => {
    if (type.includes('FAILED') || type.includes('THREATENED') || type.includes('INVALIDATED')) {
      return 'bg-reflex-redBg text-reflex-red border-reflex-red/40';
    }
    if (type.includes('GREEN') || type.includes('RESOLVED') || type.includes('PASSED') || type.includes('COMPLETED')) {
      return 'bg-reflex-greenBg text-reflex-green border-reflex-green/40';
    }
    if (type.includes('BID') || type.includes('AUCTION') || type.includes('AWARD')) {
      return 'bg-blue-500/10 text-reflex-accent border-reflex-accent/40';
    }
    return 'bg-reflex-card text-reflex-muted border-reflex-border';
  };

  const formatPayloadSummary = (event: BackendEvent) => {
    const p = event.payload || {};
    if (event.type === 'RELEASE_HEALTH_FAILED') {
      return `HTTP ${p.status_code} (${p.reason_code}) on port ${p.port}`;
    }
    if (event.type === 'BID_SUBMITTED') {
      return `${p.agent_id?.toUpperCase()} offered [${(p.offered || []).join(', ')}] (risk: ${p.risk}, cost: $${p.cost})`;
    }
    if (event.type === 'AWARD_TRANSITION_COMMITTED') {
      return `Selected coalition: [${(p.selected_agents || []).join(', ')}]`;
    }
    if (event.type === 'ACTION_COMPLETED') {
      return `Tool '${p.tool}' executed by ${p.actor}`;
    }
    if (event.type === 'MISSION_TRANSITION_GREEN') {
      return `All predicates verified: smoke_check_passed=true, critical_api_operational=true`;
    }
    if (event.type === 'DETECTION_RESOLVED') {
      return `Release recovered to GREEN. Final health: HTTP 200, receipt: ${p.receipt_id || 'sealed'}`;
    }
    return p.summary || p.reason || JSON.stringify(p);
  };

  // Reverse so newest events are at the top
  const sortedEvents = [...events].reverse();

  return (
    <div className="border border-reflex-border bg-reflex-surface/90 rounded-lg p-5 shadow-sm font-mono text-xs">
      <div className="flex items-center justify-between border-b border-reflex-border/60 pb-3 mb-3.5">
        <div className="flex items-center space-x-2">
          <ListFilter className="w-4 h-4 text-reflex-accent" />
          <h3 className="font-bold text-reflex-text tracking-wide text-xs">
            EVENT LEDGER — REAL-TIME TELEMETRY
          </h3>
        </div>
        <span className="text-[11px] text-reflex-muted">
          {events.length} Events Logged
        </span>
      </div>

      <div className="space-y-1.5 max-h-[360px] overflow-y-auto pr-1">
        {sortedEvents.length === 0 ? (
          <div className="text-reflex-subtle text-center py-8">
            Awaiting runtime events from Back-Runner bridge...
          </div>
        ) : (
          sortedEvents.map((ev) => {
            const isExpanded = expandedEventId === ev.id;
            const timeStr = new Date(ev.created_at * 1000).toLocaleTimeString();
            const badgeColor = getEventBadgeColor(ev.type);

            return (
              <div
                key={ev.id}
                className="border border-reflex-border/60 rounded bg-reflex-card/40 hover:bg-reflex-card/80 transition-all p-2 text-xs"
              >
                <div
                  className="flex items-center justify-between cursor-pointer"
                  onClick={() => toggleExpand(ev.id)}
                >
                  <div className="flex items-center space-x-2.5 truncate mr-2">
                    <span className="text-reflex-subtle text-[10px] shrink-0">{timeStr}</span>
                    <span className={`text-[10px] px-2 py-0.5 rounded border font-semibold shrink-0 ${badgeColor}`}>
                      {ev.type}
                    </span>
                    <span className="text-reflex-muted text-[11px] truncate">
                      {formatPayloadSummary(ev)}
                    </span>
                  </div>

                  <button className="text-reflex-subtle hover:text-reflex-text shrink-0">
                    {isExpanded ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
                  </button>
                </div>

                {isExpanded && (
                  <div className="mt-2.5 pt-2 border-t border-reflex-border/60">
                    <div className="text-[10px] text-reflex-subtle mb-1">
                      Event ID: {ev.id} | Trace: {ev.trace_id}
                    </div>
                    <pre className="p-2 rounded bg-reflex-bg text-[10px] text-reflex-text overflow-x-auto">
                      {JSON.stringify(ev.payload, null, 2)}
                    </pre>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
