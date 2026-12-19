export interface HealthResponse {
  status: string;
  database: string;
  dry_run: boolean;
  kill_switch: boolean;
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE}/health`);
  const payload = (await response.json()) as HealthResponse;
  if (!response.ok) {
    throw new Error(`Health check failed (${response.status}): ${payload.status}`);
  }
  return payload;
}
