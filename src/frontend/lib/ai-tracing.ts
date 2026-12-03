export type AiRun = {
  id: string;
  trace_id: string;
  parent_id: string | null;
  name: string;
  status: "success" | "error" | "pending";
  started_at: string | null;
  latency_ms: number | null;
  metadata: Record<string, string | number>;
};

export type AiTraces = {
  configuration: {
    host?: string;
    enabled: boolean;
    configured: boolean;
    project: string;
    environment: string;
    privacy: string;
    last_error_at: string | null;
    last_error_code: string | null;
  };
  items: AiRun[];
  since: string;
  until: string;
  limit: number;
  page?: number;
  connection: "not_checked" | "not_configured" | "connected" | "project_missing" | "error";
  message: string | null;
};

export type AiTraceDetail = { root: AiRun; runs: AiRun[]; truncated: boolean };
