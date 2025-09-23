import { authService } from './auth'

const API_BASE = process.env.NEXT_PUBLIC_FORGE_API_URL ?? "http://localhost:8100";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  // Get authentication headers
  const authHeaders = authService.getAuthHeaders();

  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...authHeaders,
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  // Handle authentication errors
  if (response.status === 401) {
    try {
      // Attempt to refresh token
      const newToken = await authService.refreshToken();
      if (newToken) {
        // Retry the request with new token
        const retryResponse = await fetch(`${API_BASE}${path}`, {
          headers: {
            "Content-Type": "application/json",
            "Authorization": `Bearer ${newToken}`,
            ...(init?.headers ?? {}),
          },
          ...init,
        });

        if (retryResponse.ok) {
          return (await retryResponse.json()) as T;
        }
      }
    } catch (refreshError) {
      // Token refresh failed, clear tokens and redirect
      authService.clearTokens();
      if (typeof window !== 'undefined') {
        window.location.href = '/auth/login';
      }
      throw new Error('Authentication failed');
    }
  }

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`Request to ${path} failed (${response.status}): ${detail}`);
  }

  return (await response.json()) as T;
}

export interface TaskSummary {
  task_id: string;
  description: string;
  required_capabilities: string[];
  status: string;
  last_run_id?: string | null;
}

export interface ForgeRun {
  run_id: string;
  task_id: string;
  plan: string;
  build_summary: string;
  log: string[];
  status: string;
}

export interface ConnectorInfo {
  name: string;
  capabilities: string[];
  mode?: string;
  timeout_seconds?: number;
  command?: string;
}

export interface ConnectorArtifact {
  name: string;
  type: string;
  uri?: string | null;
  content?: string | null;
}

export interface ConnectorRun {
  id: number;
  task_id: string;
  connector_name: string;
  stage: string;
  action: string;
  request_id: string;
  status: string;
  summary: string;
  objective: string;
  artifacts: ConnectorArtifact[];
  log: string[];
  created_at: string;
}

export interface ConnectorExecutePayload {
  task_id: string;
  action: string;
  objective: string;
  stage: string;
  metadata?: Record<string, unknown>;
  context?: Record<string, unknown>;
}

export interface ConnectorResult {
  request_id: string;
  task_id: string;
  status: string;
  summary: string;
  artifacts: ConnectorArtifact[];
  log: string[];
  error?: {
    code: string;
    message: string;
  } | null;
}

export const api = {
  tasks: () => request<TaskSummary[]>("/tasks"),
  latestRun: (taskId: string) => request<ForgeRun>(`/forge/tasks/${taskId}/runs/latest`),
  connectors: () => request<ConnectorInfo[]>("/connectors"),
  connectorRuns: (name: string) => request<ConnectorRun[]>(`/connectors/${name}/runs`),
  executeConnector: (name: string, payload: ConnectorExecutePayload) =>
    request<ConnectorResult>(`/connectors/${name}/execute`, {
      method: "POST",
      body: JSON.stringify({
        metadata: {},
        context: {},
        ...payload,
      }),
    }),
  metrics: async () => {
    const res = await fetch(`${API_BASE}/metrics`);
    if (!res.ok) {
      throw new Error(`Request to /metrics failed (${res.status})`);
    }
    return res.text();
  },
};

export { API_BASE };
