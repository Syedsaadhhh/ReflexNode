import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import {
  Mission,
  AgentCard,
  AgentId,
  BackendEvent,
  SystemHealth,
  EdgeProfile,
  WorkloadTelemetry,
  Award,
  RecoveryReceipt,
} from '../types';
import { api } from '../api/client';
import { useSSE, SSEConnectionState } from '../hooks/useSSE';

interface OSAlertNotice {
  state: string;
  subtitle: string;
  timestamp: number;
}

interface MissionContextType {
  health: SystemHealth | null;
  mission: Mission | null;
  agents: Record<AgentId, AgentCard>;
  workload: WorkloadTelemetry;
  events: BackendEvent[];
  award1: Award | null;
  award2: Award | null;
  currentAward: Award | null;
  receipt: RecoveryReceipt | null;
  autonomyStep: string;
  registeredProfiles: EdgeProfile[];
  selectedProfileId: string;
  setSelectedProfileId: (id: string) => void;
  isRunning: boolean;
  isEvidenceDrawerOpen: boolean;
  setIsEvidenceDrawerOpen: (open: boolean) => void;
  osAlertNotice: OSAlertNotice | null;
  sseState: SSEConnectionState;
  startEdgeRelease: () => Promise<void>;
  rearmReferenceRun: () => Promise<void>;
  refreshSnapshot: () => Promise<void>;
}

const INITIAL_AGENTS: Record<AgentId, AgentCard> = {
  investigator: {
    id: 'investigator',
    name: 'Investigator Agent',
    role: 'Root Cause & Commitment Mapping',
    available: true,
    capabilities: ['diagnose_failure', 'map_threatened_commitments'],
    status: 'IDLE',
  },
  repair: {
    id: 'repair',
    name: 'Repair Agent',
    role: 'Patch Synthesis & Work Item Creation',
    available: true,
    capabilities: ['create_repair_work_item'],
    status: 'IDLE',
  },
  scope: {
    id: 'scope',
    name: 'Scope Agent',
    role: 'Feature De-scoping & Manifest Update',
    available: true,
    capabilities: ['remove_optional_scope', 'update_release_manifest'],
    status: 'IDLE',
  },
  release: {
    id: 'release',
    name: 'Release Agent',
    role: 'Rollback & Smoke Check Verification',
    available: true,
    capabilities: ['rollback_last_good', 'run_smoke_check'],
    status: 'IDLE',
  },
};

const INITIAL_WORKLOAD: WorkloadTelemetry = {
  jobId: 'reflex-reference-service',
  profileId: 'local-release',
  initialPid: 0,
  currentPid: 0,
  port: 8000,
  httpStatus: null,
  healthReason: 'OBSERVING',
  currentRevision: 'rev_v1.0.0',
  targetRevision: 'rev_v0.9.9',
  manifestBeforeHash: '',
  manifestAfterHash: '',
  isObserved: false,
  isRecovered: false,
};

const MissionContext = createContext<MissionContextType | undefined>(undefined);

export const MissionProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [mission, setMission] = useState<Mission | null>(null);
  const [agents, setAgents] = useState<Record<AgentId, AgentCard>>(INITIAL_AGENTS);
  const [workload, setWorkload] = useState<WorkloadTelemetry>(INITIAL_WORKLOAD);
  const [events, setEvents] = useState<BackendEvent[]>([]);
  const [award1, setAward1] = useState<Award | null>(null);
  const [award2, setAward2] = useState<Award | null>(null);
  const [currentAward, setCurrentAward] = useState<Award | null>(null);
  const [receipt, setReceipt] = useState<RecoveryReceipt | null>(null);
  const [autonomyStep, setAutonomyStep] = useState<string>('OBSERVING');
  const [registeredProfiles, setRegisteredProfiles] = useState<EdgeProfile[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<string>('local-release');
  const [isRunning, setIsRunning] = useState<boolean>(false);
  const [isEvidenceDrawerOpen, setIsEvidenceDrawerOpen] = useState<boolean>(false);
  const [osAlertNotice, setOsAlertNotice] = useState<OSAlertNotice | null>(null);

  // Maintain stable ref for event dispatching without re-subscribing SSE
  const handleEvent = useCallback((event: BackendEvent) => {
    setEvents((prev) => {
      if (prev.some((e) => e.id === event.id)) return prev;
      return [...prev, event];
    });

    const payload = event.payload || {};

    switch (event.type) {
      case 'BACKRUNNER_MONITORING':
        setAutonomyStep('OBSERVING');
        setWorkload((w) => ({
          ...w,
          isObserved: true,
          profileId: payload.profile_id || w.profileId,
        }));
        break;

      case 'RELEASE_PROCESS_STARTED':
        setWorkload((w) => ({
          ...w,
          initialPid: payload.pid || w.initialPid,
          currentPid: payload.pid || w.currentPid,
          port: payload.port || w.port,
          isObserved: true,
        }));
        break;

      case 'RELEASE_HEALTH_FAILED':
        setAutonomyStep('THREAT DETECTED');
        setWorkload((w) => ({
          ...w,
          currentPid: payload.pid || w.currentPid,
          port: payload.port || w.port,
          httpStatus: payload.status_code || 503,
          healthReason: payload.reason_code || 'OPTIONAL_COMPONENT_CONFIG_MISSING',
          currentRevision: 'rev_v1.0.0',
        }));
        setOsAlertNotice({
          state: 'detected',
          subtitle: 'Release health check failed (HTTP 503)',
          timestamp: Date.now(),
        });
        break;

      case 'DETECTION_RAISED':
        setAutonomyStep('THREAT DETECTED');
        break;

      case 'MISSION_TRANSITION_THREATENED':
        setMission((m) => (m ? { ...m, status: 'THREATENED', world_version: payload.new_world_version || 2 } : null));
        setAutonomyStep('THREAT DETECTED');
        break;

      case 'MISSION_TRANSITION_AUCTIONING':
        setAutonomyStep('BIDDING');
        setMission((m) => (m ? { ...m, status: 'AUCTIONING', world_version: payload.new_world_version || 3 } : null));
        setAgents((prev) => {
          const next = { ...prev };
          (Object.keys(next) as AgentId[]).forEach((aid) => {
            if (next[aid].available) {
              next[aid] = { ...next[aid], status: 'BIDDING' };
            }
          });
          return next;
        });
        break;

      case 'BID_SUBMITTED': {
        const subAgentId = payload.agent_id as AgentId;
        if (subAgentId) {
          setAgents((prev) => ({
            ...prev,
            [subAgentId]: {
              ...prev[subAgentId],
              status: 'SUBMITTED',
              currentBid: {
                agent_id: subAgentId,
                status: 'SUBMITTED',
                offered_capabilities: payload.offered || [],
                duration_minutes: payload.duration || 15.0,
                risk: payload.risk ?? 0.1,
                cost: payload.cost ?? 5.0,
                rationale: payload.rationale || '',
                source: payload.source || 'gemini',
                model_id: payload.model_id || '',
              },
            },
          }));
        }
        break;
      }

      case 'BID_DECLINED': {
        const decAgentId = payload.agent_id as AgentId;
        if (decAgentId) {
          setAgents((prev) => ({
            ...prev,
            [decAgentId]: {
              ...prev[decAgentId],
              status: 'DECLINED',
              currentBid: {
                agent_id: decAgentId,
                status: 'DECLINED',
                offered_capabilities: [],
                duration_minutes: 0,
                risk: payload.risk ?? 1.0,
                cost: 0,
                rationale: payload.rationale || 'No matching capabilities or unavailable',
                source: payload.source || 'gemini',
                model_id: payload.model_id || '',
              },
            },
          }));
        }
        break;
      }

      case 'AWARD_PROPOSED':
      case 'AWARD_TRANSITION_COMMITTED': {
        const awardObj: Award = {
          id: payload.award_id || `award_${Date.now()}`,
          award_id: payload.award_id || '',
          work_package_id: payload.work_package_id || '',
          selected_agent_ids: payload.selected_agents || [],
          objective_value: payload.evidence?.objective_value || 0,
          status: 'COMMITTED',
          evidence: payload.evidence || { selected_agents: payload.selected_agents || [] },
          created_at: Date.now(),
        };
        setCurrentAward(awardObj);
        setAutonomyStep('COALITION COMMITTED');

        setAgents((prev) => {
          const next = { ...prev };
          const selected = new Set(payload.selected_agents || []);
          (Object.keys(next) as AgentId[]).forEach((aid) => {
            if (selected.has(aid)) {
              next[aid] = { ...next[aid], status: 'COMMITTED' };
            }
          });
          return next;
        });

        // Award 1 vs Award 2 distinction based on agent identity
        if ((payload.selected_agents || []).includes('repair')) {
          setAward1(awardObj);
        } else if ((payload.selected_agents || []).includes('scope')) {
          setAward2(awardObj);
        }
        break;
      }

      case 'MISSION_TRANSITION_EXECUTING':
        setAutonomyStep('EXECUTING');
        setMission((m) => (m ? { ...m, status: 'EXECUTING', world_version: payload.new_world_version || m.world_version } : null));
        break;

      case 'AWARD_TRANSITION_INVALIDATED':
        setAutonomyStep('PLAN INVALIDATED');
        setAgents((prev) => ({
          ...prev,
          repair: { ...prev.repair, available: false, status: 'UNAVAILABLE' },
        }));
        setOsAlertNotice({
          state: 'reauctioning',
          subtitle: 'Repair unavailable — re-auctioning recovery crew',
          timestamp: Date.now(),
        });
        break;

      case 'MISSION_TRANSITION_REAUCTIONING':
        setAutonomyStep('RE-AUCTIONING');
        setMission((m) => (m ? { ...m, status: 'REAUCTIONING', world_version: payload.new_world_version || 6 } : null));
        setAgents((prev) => {
          const next = { ...prev };
          next.repair = { ...next.repair, available: false, status: 'UNAVAILABLE' };
          ['investigator', 'release', 'scope'].forEach((aid) => {
            next[aid as AgentId] = { ...next[aid as AgentId], status: 'BIDDING' };
          });
          return next;
        });
        break;

      case 'MISSION_TRANSITION_VERIFYING':
        setAutonomyStep('VERIFYING');
        setMission((m) => (m ? { ...m, status: 'VERIFYING', world_version: payload.new_world_version || 8 } : null));
        break;

      case 'MISSION_TRANSITION_GREEN':
        setAutonomyStep('GREEN');
        setMission((m) => (m ? { ...m, status: 'GREEN', world_version: payload.new_world_version || 9 } : null));
        setOsAlertNotice({
          state: 'recovered',
          subtitle: 'Release recovered (rev_v0.9.9)',
          timestamp: Date.now(),
        });
        break;

      case 'RECOVERY_RECEIPT_SEALED': {
        // Physical receipt sealed with verified evidence
        const sealedReceipt: RecoveryReceipt = {
          receipt_id: payload.receipt_id || `receipt_${Date.now()}`,
          mission_id: payload.mission_id || event.mission_id,
          job_id: payload.job_id || 'reflex-reference-service',
          profile_id: payload.profile_id || 'local-release',
          assigned_port: payload.assigned_port || 0,
          initial_pid: payload.initial_pid || 0,
          final_pid: payload.final_pid || 0,
          initial_health_status: payload.initial_health_status || 503,
          final_health_status: payload.final_health_status || 200,
          initial_revision: payload.initial_revision || 'rev_v1.0.0',
          final_revision: payload.final_revision || 'rev_v0.9.9',
          manifest_before_hash: payload.manifest_before_hash || '',
          manifest_after_hash: payload.manifest_after_hash || '',
          actions_executed: payload.actions_executed || ['restore_allowlisted_manifest', 'restart_owned_process', 'run_health_check'],
          smoke_check_passed: payload.smoke_check_passed ?? true,
          timestamp: payload.timestamp || Date.now() / 1000,
        };
        setReceipt(sealedReceipt);
        setWorkload((w) => ({
          ...w,
          httpStatus: sealedReceipt.final_health_status,
          healthReason: 'HEALTHY',
          currentRevision: sealedReceipt.final_revision,
          initialPid: sealedReceipt.initial_pid || w.initialPid,
          currentPid: sealedReceipt.final_pid || w.currentPid,
          manifestBeforeHash: sealedReceipt.manifest_before_hash || w.manifestBeforeHash,
          manifestAfterHash: sealedReceipt.manifest_after_hash || w.manifestAfterHash,
          isRecovered: sealedReceipt.smoke_check_passed && sealedReceipt.final_health_status === 200,
        }));
        break;
      }

      case 'DETECTION_RESOLVED': {
        setAutonomyStep('GREEN');
        const rPayload = payload.receipt || {};
        setWorkload((w) => ({
          ...w,
          httpStatus: payload.final_health_status || rPayload.final_health_status || 200,
          manifestAfterHash: payload.manifest_after_hash || rPayload.manifest_after_hash || w.manifestAfterHash,
          currentPid: rPayload.final_pid || w.currentPid,
          isRecovered: true,
        }));
        if (payload.receipt_id && !receipt) {
          setReceipt({
            receipt_id: payload.receipt_id,
            mission_id: event.mission_id,
            job_id: rPayload.job_id || 'reflex-reference-service',
            profile_id: rPayload.profile_id || 'local-release',
            assigned_port: rPayload.assigned_port || 0,
            initial_pid: rPayload.initial_pid || 0,
            final_pid: rPayload.final_pid || 0,
            initial_health_status: rPayload.initial_health_status || 503,
            final_health_status: payload.final_health_status || rPayload.final_health_status || 200,
            initial_revision: rPayload.initial_revision || 'rev_v1.0.0',
            final_revision: rPayload.final_revision || 'rev_v0.9.9',
            manifest_before_hash: rPayload.manifest_before_hash || '',
            manifest_after_hash: payload.manifest_after_hash || rPayload.manifest_after_hash || '',
            actions_executed: rPayload.actions_executed || ['restore_allowlisted_manifest', 'restart_owned_process', 'run_health_check'],
            smoke_check_passed: rPayload.smoke_check_passed ?? true,
            timestamp: rPayload.timestamp || Date.now() / 1000,
          });
        }
        setIsRunning(false);
        break;
      }

      default:
        break;
    }
  }, []);

  // Connect SSE with stable handleEvent
  const { connectionState } = useSSE(handleEvent);

  // Bootstrap snapshot
  const refreshSnapshot = useCallback(async () => {
    try {
      const [healthData, currentMissionData, eventsData, profilesData] = await Promise.all([
        api.getHealth().catch(() => null),
        api.getCurrentMission().catch(() => null),
        api.getCurrentEvents().catch(() => []),
        api.getEdgeProfiles().catch(() => []),
      ]);

      if (healthData) setHealth(healthData);
      if (currentMissionData && currentMissionData.mission) {
        setMission(currentMissionData.mission);
      }
      if (eventsData && eventsData.length > 0) {
        setEvents(eventsData);
        eventsData.forEach((ev) => handleEvent(ev));
      }
      if (profilesData && profilesData.length > 0) {
        setRegisteredProfiles(profilesData);
      }
    } catch (e) {
      console.error('[BOOTSTRAP] Failed to load initial snapshot:', e);
    }
  }, [handleEvent]);

  useEffect(() => {
    refreshSnapshot();
  }, [refreshSnapshot]);

  const startEdgeRelease = async () => {
    setIsRunning(true);
    setAutonomyStep('OBSERVING');
    setAgents(INITIAL_AGENTS);
    setAward1(null);
    setAward2(null);
    setCurrentAward(null);
    setReceipt(null);
    setWorkload((w) => ({
      ...w,
      httpStatus: null,
      healthReason: 'OBSERVING',
      isRecovered: false,
    }));
    try {
      await api.runEdgeProfile(selectedProfileId);
    } catch (err: any) {
      console.error('Failed to run edge release:', err);
      setIsRunning(false);
    }
  };

  const rearmReferenceRun = async () => {
    setIsRunning(false);
    setAutonomyStep('OBSERVING');
    setAgents(INITIAL_AGENTS);
    setAward1(null);
    setAward2(null);
    setCurrentAward(null);
    setReceipt(null);
    setWorkload(INITIAL_WORKLOAD);
    try {
      await api.rearmReferenceRun();
      await refreshSnapshot();
    } catch (err: any) {
      console.error('Failed to rearm reference run:', err);
    }
  };

  return (
    <MissionContext.Provider
      value={{
        health,
        mission,
        agents,
        workload,
        events,
        award1,
        award2,
        currentAward,
        receipt,
        autonomyStep,
        registeredProfiles,
        selectedProfileId,
        setSelectedProfileId,
        isRunning,
        isEvidenceDrawerOpen,
        setIsEvidenceDrawerOpen,
        osAlertNotice,
        sseState: connectionState,
        startEdgeRelease,
        rearmReferenceRun,
        refreshSnapshot,
      }}
    >
      {children}
    </MissionContext.Provider>
  );
};

export const useMission = () => {
  const context = useContext(MissionContext);
  if (!context) {
    throw new Error('useMission must be used within a MissionProvider');
  }
  return context;
};
