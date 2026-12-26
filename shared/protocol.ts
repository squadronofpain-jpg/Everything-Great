export type PermissionMode = "auto_safe" | "ask_destructive" | "strict_manual";
export type AgentMode = "auto" | "code" | "computer" | "plan";

export interface Envelope<T = Record<string, unknown>> {
  type: string;
  ts: number;
  payload: T;
}

export interface TelemetryPayload {
  cpu_pct: number;
  mem_pct: number;
  disk_pct: number;
  active_model: string;
  fps: number;
  permissions: {
    screen_recording: boolean;
    accessibility: boolean;
  };
}

export interface ScreenFramePayload {
  format: "jpeg" | "webp";
  width: number;
  height: number;
  data_b64: string;
  cursor: { x: number; y: number } | null;
  reticle: { x: number; y: number; w: number; h: number; label: string } | null;
}

export interface AgentEventPayload {
  task_id: string;
  phase: "plan" | "act" | "verify" | "self_correct" | "done" | "error";
  message: string;
  tool?: string;
}

export interface FileDiffPayload {
  task_id: string;
  path: string;
  diff: string;
  checkpoint_ref: string;
}

export interface ApprovalRequestPayload {
  request_id: string;
  action: string;
  reason: string;
  risk: "medium" | "high";
}

export interface HidEventPayload {
  kind: "move" | "click" | "dblclick" | "scroll" | "key" | "type";
  x?: number;
  y?: number;
  dx?: number;
  dy?: number;
  button?: "left" | "right";
  key?: string;
  text?: string;
}
