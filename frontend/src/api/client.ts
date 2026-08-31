import { SystemHealth, Mission, BackendEvent, EdgeProfile, SandboxState } from '../types';

export interface CurrentMissionResponse {
  mission: Mission;
  agents: Record<string, { available: boolean; capabilities: string[] }>;
  sandbox_state: SandboxState;
  backrunner_status: string;
  product: string;
  engine: string;
  detector: string;
}

export interface EdgeStatusResponse {
  daemon_active: boolean;
  daemon_pid: number | null;
  api_url: string;
  registered_profiles_count: number;
  enabled_profiles: string[];
  last_mission_id: string;
  last_mission_status: string;
  backrunner_status: string;
}

class ApiClient {
  private baseUrl = '';

  async getHealth(): Promise<SystemHealth> {
    const res = await fetch(`${this.baseUrl}/healthz`);
    if (!res.ok) throw new Error(`Health check failed: HTTP ${res.status}`);
    return res.json();
  }

  async getCurrentMission(): Promise<CurrentMissionResponse> {
    const res = await fetch(`${this.baseUrl}/api/missions/current`);
    if (!res.ok) throw new Error(`Get current mission failed: HTTP ${res.status}`);
    return res.json();
  }

  async getCurrentEvents(): Promise<BackendEvent[]> {
    const res = await fetch(`${this.baseUrl}/api/missions/current/events`);
    if (!res.ok) throw new Error(`Get events failed: HTTP ${res.status}`);
    return res.json();
  }

  async getEdgeStatus(): Promise<EdgeStatusResponse> {
    const res = await fetch(`${this.baseUrl}/api/edge/status`);
    if (!res.ok) throw new Error(`Get edge status failed: HTTP ${res.status}`);
    return res.json();
  }

  async getEdgeProfiles(): Promise<EdgeProfile[]> {
    const res = await fetch(`${this.baseUrl}/api/edge/profiles`);
    if (!res.ok) throw new Error(`Get profiles failed: HTTP ${res.status}`);
    return res.json();
  }

  async runEdgeProfile(profileId: string = 'local-release'): Promise<any> {
    const res = await fetch(`${this.baseUrl}/api/edge/profiles/${profileId}/run`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    });
    if (!res.ok) throw new Error(`Run edge profile failed: HTTP ${res.status}`);
    return res.json();
  }

  async startReleaseRehearsal(): Promise<any> {
    const res = await fetch(`${this.baseUrl}/api/demo/start-release-rehearsal`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    });
    if (!res.ok) throw new Error(`Start rehearsal failed: HTTP ${res.status}`);
    return res.json();
  }

  async resetAndArm(): Promise<any> {
    const res = await fetch(`${this.baseUrl}/api/demo/reset-and-arm`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    });
    if (!res.ok) throw new Error(`Reset and arm failed: HTTP ${res.status}`);
    return res.json();
  }
}

export const api = new ApiClient();
