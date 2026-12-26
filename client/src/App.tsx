import { useEffect, useRef, useState } from "react";
import { Monitor, Terminal, Send, Shield, Sparkles, Sun, Moon, Coffee } from "lucide-react";
import { HermesWSClient } from "./lib/wsClient";

type Theme = "dark" | "light" | "chill";
type StageTab = "screen" | "terminal" | "memory";

interface ChatItem {
  id: string;
  role: "user" | "agent" | "system";
  phase?: string;
  text: string;
}

export default function App() {
  const [theme, setTheme] = useState<Theme>("chill");
  const [connected, setConnected] = useState(false);
  const [wsStatus, setWsStatus] = useState<"connected" | "reconnecting" | "offline">("offline");
  const [hostUrl, setHostUrl] = useState("http://localhost:8765");
  const [username, setUsername] = useState<"Primary" | "Guest">("Primary");
  const [token, setToken] = useState("");
  const [stageTab, setStageTab] = useState<StageTab>("screen");
  const [manualControl, setManualControl] = useState(false);
  const [frameSrc, setFrameSrc] = useState<string>("");
  const [prompt, setPrompt] = useState("");
  const [mode, setMode] = useState<"auto" | "code" | "computer" | "plan">("auto");
  const [items, setItems] = useState<ChatItem[]>([]);
  const clientRef = useRef<HermesWSClient | null>(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  const handleConnect = () => {
    if (!token.trim()) return;
    clientRef.current?.close();
    const client = new HermesWSClient(
      hostUrl,
      token.trim(),
      (msg) => {
        if (msg.type === "screen_frame" && msg.payload.data_b64) {
          setFrameSrc(`data:image/jpeg;base64,${String(msg.payload.data_b64)}`);
        } else if (msg.type === "agent_event") {
          setItems((prev) => [
            ...prev,
            {
              id: `${Date.now()}-${Math.random()}`,
              role: "agent",
              phase: String(msg.payload.phase || ""),
              text: String(msg.payload.message || ""),
            },
          ]);
        }
      },
      (status) => {
        setWsStatus(status);
        setConnected(status === "connected");
      }
    );
    clientRef.current = client;
    client.connect();
  };

  const handleSend = () => {
    if (!prompt.trim()) return;
    setItems((prev) => [...prev, { id: String(Date.now()), role: "user", text: prompt }]);
    clientRef.current?.send("task_submit", { prompt, mode });
    setPrompt("");
  };

  const toggleControl = () => {
    const next = !manualControl;
    setManualControl(next);
    clientRef.current?.send("control_mode", { manual: next });
  };

  if (!connected && wsStatus === "offline") {
    return (
      <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24 }}>
        <div
          className="anim-in"
          style={{
            width: "100%",
            maxWidth: 420,
            background: "var(--surface)",
            border: "1px solid var(--border)",
            borderRadius: 18,
            padding: 28,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Sparkles size={18} color="var(--accent)" />
              <strong style={{ fontSize: 18, letterSpacing: "-0.02em" }}>Hermes Studio</strong>
            </div>
            <div style={{ display: "flex", gap: 6 }}>
              <button className="btn" onClick={() => setTheme("dark")} title="Dark"><Moon size={14} /></button>
              <button className="btn" onClick={() => setTheme("light")} title="Light"><Sun size={14} /></button>
              <button className="btn" onClick={() => setTheme("chill")} title="Chill"><Coffee size={14} /></button>
            </div>
          </div>
          <p style={{ color: "var(--muted)", fontSize: 13.5, marginTop: 0 }}>
            Connect to your Mac Mini over home Wi-Fi (or Tailscale later).
          </p>
          <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
            {(["Primary", "Guest"] as const).map((u) => (
              <button
                key={u}
                className={`btn ${username === u ? "btn-primary" : ""}`}
                style={{ flex: 1 }}
                onClick={() => setUsername(u)}
              >
                {u}
              </button>
            ))}
          </div>
          <label style={{ fontSize: 12, color: "var(--muted)" }}>Mac Mini Host URL</label>
          <input className="input" value={hostUrl} onChange={(e) => setHostUrl(e.target.value)} style={{ margin: "6px 0 12px" }} />
          <label style={{ fontSize: 12, color: "var(--muted)" }}>Pairing Token / Passcode</label>
          <input
            className="input"
            type="password"
            placeholder="Paste token from ~/.hermes/studio_token"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            style={{ margin: "6px 0 16px" }}
          />
          <button className="btn btn-primary" style={{ width: "100%" }} onClick={handleConnect}>
            Connect as {username}
          </button>
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: "grid", gridTemplateColumns: "220px 1fr 440px", height: "100vh" }}>
      {/* Left sidebar */}
      <aside style={{ background: "var(--surface)", borderRight: "1px solid var(--border)", padding: 16, display: "flex", flexDirection: "column", gap: 12 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Sparkles size={16} color="var(--accent)" />
          <strong>Hermes Studio</strong>
        </div>
        <div style={{ fontSize: 12, color: "var(--muted)" }}>
          {username} · {wsStatus}
        </div>
        <div style={{ display: "flex", gap: 6, marginTop: 4 }}>
          <button className="btn" onClick={() => setTheme("dark")}><Moon size={13} /></button>
          <button className="btn" onClick={() => setTheme("light")}><Sun size={13} /></button>
          <button className="btn" onClick={() => setTheme("chill")}><Coffee size={13} /></button>
        </div>
        <div style={{ marginTop: "auto", fontSize: 12, color: "var(--muted)" }}>
          <Shield size={13} style={{ verticalAlign: "middle", marginRight: 6 }} />
          Local-first · OmniRoute ready
        </div>
      </aside>

      {/* Center chat & agent timeline */}
      <main style={{ display: "flex", flexDirection: "column", padding: 16, minWidth: 0 }}>
        <div style={{ flex: 1, overflowY: "auto", display: "flex", flexDirection: "column", gap: 10 }}>
          {items.length === 0 && (
            <div style={{ color: "var(--muted)", margin: "auto", textAlign: "center" }}>
              Give {username}'s Mac Mini any task to begin.
            </div>
          )}
          {items.map((item) => (
            <div
              key={item.id}
              className="anim-in"
              style={{
                alignSelf: item.role === "user" ? "flex-end" : "flex-start",
                maxWidth: "82%",
                background: item.role === "user" ? "var(--accent-soft)" : "var(--surface)",
                border: "1px solid var(--border)",
                borderRadius: 14,
                padding: "10px 14px",
                fontSize: 13.5,
                whiteSpace: "pre-wrap",
              }}
            >
              {item.phase && <div style={{ fontSize: 11, color: "var(--accent)", marginBottom: 4 }}>{item.phase.toUpperCase()}</div>}
              {item.text}
            </div>
          ))}
        </div>
        <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
          <select className="btn" value={mode} onChange={(e) => setMode(e.target.value as typeof mode)}>
            <option value="auto">Auto</option>
            <option value="code">Code</option>
            <option value="computer">Computer</option>
            <option value="plan">Plan</option>
          </select>
          <input
            className="input"
            placeholder="Ask Hermes to edit code, control the Mac, or research..."
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSend()}
          />
          <button className="btn btn-primary" onClick={handleSend}><Send size={14} /></button>
        </div>
      </main>

      {/* Right stage: Live Screen / Terminal / Memory */}
      <section style={{ background: "var(--surface)", borderLeft: "1px solid var(--border)", display: "flex", flexDirection: "column" }}>
        <div style={{ display: "flex", gap: 6, padding: 12, borderBottom: "1px solid var(--border)" }}>
          <button className={`btn ${stageTab === "screen" ? "btn-primary" : ""}`} onClick={() => setStageTab("screen")}>
            <Monitor size={13} style={{ verticalAlign: "middle", marginRight: 5 }} />Screen
          </button>
          <button className={`btn ${stageTab === "terminal" ? "btn-primary" : ""}`} onClick={() => setStageTab("terminal")}>
            <Terminal size={13} style={{ verticalAlign: "middle", marginRight: 5 }} />Terminal
          </button>
          <button className={`btn ${stageTab === "memory" ? "btn-primary" : ""}`} onClick={() => setStageTab("memory")}>
            Memory
          </button>
          {stageTab === "screen" && (
            <button className={`btn ${manualControl ? "btn-primary" : ""}`} style={{ marginLeft: "auto" }} onClick={toggleControl}>
              {manualControl ? "Hand Back" : "Take Control"}
            </button>
          )}
        </div>
        <div style={{ flex: 1, padding: 12, overflow: "auto", display: "grid", placeItems: "center" }}>
          {stageTab === "screen" && (
            frameSrc ? (
              <img src={frameSrc} alt="Mac Mini live view" style={{ width: "100%", borderRadius: 10, border: "1px solid var(--border)" }} />
            ) : (
              <div style={{ color: "var(--muted)", fontSize: 13 }}>Waiting for live screen frames…</div>
            )
          )}
          {stageTab === "terminal" && (
            <div style={{ color: "var(--muted)", fontSize: 13 }}>PTY terminal streams over `/ws` (`pty_output`).</div>
          )}
          {stageTab === "memory" && (
            <div style={{ color: "var(--muted)", fontSize: 13 }}>Persistent SQLite memory synced from `~/.hermes/studio.db`.</div>
          )}
        </div>
      </section>
    </div>
  );
}
