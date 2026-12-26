import type { Envelope } from "../../../shared/protocol";

export class HermesWSClient {
  private ws: WebSocket | null = null;
  private retryMs = 1000;
  private closedByUser = false;

  constructor(
    private baseUrl: string,
    private token: string,
    private onMessage: (msg: Envelope) => void,
    private onStatus: (status: "connected" | "reconnecting" | "offline") => void
  ) {}

  connect() {
    this.closedByUser = false;
    const wsUrl = this.baseUrl.replace(/^http/, "ws").replace(/\/$/, "") + `/ws?token=${encodeURIComponent(this.token)}`;
    this.ws = new WebSocket(wsUrl);
    this.ws.onopen = () => {
      this.retryMs = 1000;
      this.onStatus("connected");
    };
    this.ws.onmessage = (ev) => {
      try {
        this.onMessage(JSON.parse(ev.data));
      } catch {
        // ignore malformed frame
      }
    };
    this.ws.onclose = () => {
      if (this.closedByUser) {
        this.onStatus("offline");
        return;
      }
      this.onStatus("reconnecting");
      setTimeout(() => this.connect(), this.retryMs);
      this.retryMs = Math.min(this.retryMs * 2, 15000);
    };
  }

  send(type: string, payload: Record<string, unknown>) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type, ts: Date.now() / 1000, payload }));
    }
  }

  close() {
    this.closedByUser = true;
    this.ws?.close();
  }
}
