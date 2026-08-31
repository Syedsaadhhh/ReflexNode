export type MissionStatus =
  | 'GREEN'
  | 'THREATENED'
  | 'AUCTIONING'
  | 'COMMITTED'
  | 'EXECUTING'
  | 'REAUCTIONING'
  | 'VERIFYING'
  | 'DEGRADED';

export type AgentId = 'investigator' | 'repair' | 'release' | 'scope';

export interface AgentCard {
  id: AgentId;
  name: string;
  role: string;
  available: boolean;
  capabilities: string[];
  currentBid?: AgentBid | null;
  status: 'IDLE' | 'BIDDING' | 'SUBMITTED' | 'DECLINED' | 'UNAVAILABLE' | 'COMMITTED';
}

export interface AgentBid {
  agent_id: AgentId;
  status: 'SUBMITTED' | 'DECLINED';
  offered_capabilities: string[];
  duration_minutes: number;
  risk: number;
  cost: number;
  rationale: string;
  source: string;
  model_id?: string;
}

export interface AwardEvidence {
  status: string;
  solver_wall_time_sec?: number;
  objective_value?: number;
  selected_agents: string[];
  team_size: number;
  total_risk: number;
  total_duration_minutes: number;
  total_cost: number;
  required_capabilities: string[];
  coverage_map?: Record<string, string[]>;
  agent_bids?: Record<string, any>;
  explanation?: string;
}

export interface Award {
  id: string;
  award_id: string;
  work_package_id: string;
  selected_agent_ids: string[];
  objective_value: number;
  status: string;
  evidence: AwardEvidence;
  created_at: number;
}

export interface Mission {
  id: string;
  deadline: number;
  status: MissionStatus;
  world_version: number;
  required_predicates: string[];
  optional_features: string[];
  current_revision: string;
  last_good_revision: string;
  data_json?: string;
}

export interface SandboxState {
  current_revision: string;
  last_good_revision: string;
  active_optional_features: string[];
  smoke_check_passed: boolean;
  critical_api_operational: boolean;
  repair_items_count: number;
  repair_items: Array<{
    id: string;
    title: string;
    severity: string;
    proposed_fix: string;
    created_at: number;
  }>;
}

export interface BackendEvent {
  id: string;
  type: string;
  mission_id: string;
  payload: Record<string, any>;
  created_at: number;
  trace_id: string;
}

export interface SystemHealth {
  status: string;
  product: string;
  engine: string;
  detector: string;
  track: string;
  version: string;
  framework: string;
  cloud_service: string;
  state_backend: string;
  google_cloud_project: string;
  firestore_database: string;
  firestore_configured: boolean;
  firestore_active: boolean;
  gemini_configured: boolean;
  gemini_model: string;
  gemini_fallback_model: string;
  event_transport: string;
  backrunner_status: string;
  autonomy_level: number;
}

export interface EdgeProfile {
  id: string;
  type: string;
  description: string;
  start_argv: string[];
  health?: {
    url: string;
    timeout_seconds: number;
    healthy_status: number;
  };
  recovery?: {
    last_good_manifest: string;
    mutable_manifest: string;
    max_attempts: number;
  };
  permissions?: {
    automatic: string[];
    approval_required: string[];
  };
  enabled: boolean;
}

export interface RecoveryReceipt {
  receipt_id: string;
  mission_id: string;
  job_id: string;
  profile_id: string;
  assigned_port: number;
  initial_pid: number;
  final_pid: number;
  initial_health_status: number;
  final_health_status: number;
  initial_revision: string;
  final_revision: string;
  manifest_before_hash: string;
  manifest_after_hash: string;
  actions_executed: string[];
  smoke_check_passed: boolean;
  timestamp: number;
}

export interface WorkloadTelemetry {
  jobId: string;
  profileId: string;
  initialPid: number;
  currentPid: number;
  port: number;
  httpStatus: number | null;
  healthReason: string;
  currentRevision: string;
  targetRevision: string;
  manifestBeforeHash: string;
  manifestAfterHash: string;
  isObserved: boolean;
  isRecovered: boolean;
}
