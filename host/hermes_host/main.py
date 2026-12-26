import asyncio
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from . import __version__
from .computer import capture_screen_jpeg_b64, check_macos_permissions, dispatch_hid_event
from .config import DEFAULT_MODEL, load_or_create_token
from .memory import StudioStore
from .orchestrator import ModelOrchestrator
from .pty_manager import PTYManager
from .security import PermissionPolicyEngine, verify_token
from .skills import load_skills, save_skill, seed_default_skills

app = FastAPI(title="Hermes Studio Host", version=__version__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

TOKEN = load_or_create_token()
STORE = StudioStore()
POLICY = PermissionPolicyEngine(mode="ask_destructive")
ORCHESTRATOR = ModelOrchestrator()
PTY = PTYManager()
seed_default_skills()


class TaskRequest(BaseModel):
    prompt: str
    mode: str = "auto"
    model: Optional[str] = None


class SkillRequest(BaseModel):
    category: str = "custom"
    name: str
    content: str


class MemoryRequest(BaseModel):
    scope: str = "global"
    key: str
    content: str


class CronRequest(BaseModel):
    name: str
    interval_seconds: int
    prompt: str
    enabled: bool = True


def require_auth(authorization: Optional[str] = Header(default=None)) -> None:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    if not verify_token(token, TOKEN):
        raise HTTPException(status_code=401, detail="Invalid bearer token")


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "ok": True,
        "version": __version__,
        "model": DEFAULT_MODEL,
        "permissions": check_macos_permissions(),
        "skills_count": len(load_skills()),
    }


@app.get("/api/tasks", dependencies=[Depends(require_auth)])
def list_tasks() -> Dict[str, List[Dict[str, Any]]]:
    return {"tasks": STORE.list_tasks()}


@app.post("/api/tasks", dependencies=[Depends(require_auth)])
async def create_task(req: TaskRequest) -> Dict[str, Any]:
    task_id = STORE.create_task(req.prompt, mode=req.mode, model=req.model)
    STORE.log_event("info", f"Task queued: {task_id[:8]} ({req.mode})")
    return {"task_id": task_id, "status": "queued"}


@app.get("/api/skills", dependencies=[Depends(require_auth)])
def get_skills() -> Dict[str, List[Dict[str, Any]]]:
    return {"skills": load_skills()}


@app.post("/api/skills", dependencies=[Depends(require_auth)])
def upsert_skill(req: SkillRequest) -> Dict[str, str]:
    path = save_skill(req.category, req.name, req.content)
    STORE.log_event("info", f"Saved skill: {req.category}/{req.name}")
    return {"ok": "true", "path": str(path)}


@app.get("/api/memory", dependencies=[Depends(require_auth)])
def get_memory(scope: Optional[str] = None) -> Dict[str, List[Dict[str, Any]]]:
    return {"memories": STORE.list_memories(scope=scope)}


@app.post("/api/memory", dependencies=[Depends(require_auth)])
def add_memory(req: MemoryRequest) -> Dict[str, str]:
    mid = STORE.set_memory(req.scope, req.key, req.content)
    return {"id": mid}


@app.get("/api/cron", dependencies=[Depends(require_auth)])
def get_cron() -> Dict[str, List[Dict[str, Any]]]:
    return {"jobs": STORE.list_cron_jobs()}


@app.post("/api/cron", dependencies=[Depends(require_auth)])
def add_cron(req: CronRequest) -> Dict[str, str]:
    jid = STORE.upsert_cron_job(req.name, req.interval_seconds, req.prompt, req.enabled)
    return {"id": jid}


@app.get("/api/events", dependencies=[Depends(require_auth)])
def get_events() -> Dict[str, List[Dict[str, Any]]]:
    return {"events": STORE.list_events()}


def _envelope(msg_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": msg_type, "ts": time.time(), "payload": payload}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket, token: str = Query(default="")) -> None:
    if not verify_token(token, TOKEN):
        await ws.close(code=4401)
        return
    await ws.accept()
    STORE.log_event("info", "Studio client connected over WebSocket")

    manual_control = False
    screen_fps = 2

    async def send_telemetry() -> None:
        while True:
            await ws.send_json(
                _envelope(
                    "telemetry",
                    {
                        "cpu_pct": 0.0,
                        "mem_pct": 0.0,
                        "disk_pct": 0.0,
                        "active_model": DEFAULT_MODEL,
                        "fps": screen_fps,
                        "permissions": check_macos_permissions(),
                    },
                )
            )
            await asyncio.sleep(5)

    async def send_screen() -> None:
        while True:
            frame = capture_screen_jpeg_b64()
            if frame["data_b64"]:
                await ws.send_json(
                    _envelope(
                        "screen_frame",
                        {**frame, "cursor": None, "reticle": None},
                    )
                )
            await asyncio.sleep(max(0.2, 1.0 / max(1, screen_fps)))

    bg_tasks = [
        asyncio.create_task(send_telemetry()),
        asyncio.create_task(send_screen()),
    ]
    try:
        while True:
            msg = await ws.receive_json()
            mtype = msg.get("type")
            payload = msg.get("payload") or {}
            if mtype == "ping":
                await ws.send_json(_envelope("pong", {}))
            elif mtype == "control_mode":
                manual_control = bool(payload.get("manual"))
            elif mtype == "screen_config":
                screen_fps = max(1, min(int(payload.get("fps", 2)), 10))
            elif mtype == "hid_event" and manual_control:
                dispatch_hid_event(payload)
            elif mtype == "pty_input":
                sess = PTY.get_or_create(payload.get("session_id", "default"))
                sess.write(payload.get("data", ""))
            elif mtype == "pty_resize":
                sess = PTY.get_or_create(payload.get("session_id", "default"))
                sess.resize(int(payload.get("cols", 80)), int(payload.get("rows", 24)))
            elif mtype == "task_submit":
                prompt = payload.get("prompt", "")
                mode = payload.get("mode", "auto")
                tid = STORE.create_task(prompt, mode=mode, model=payload.get("model"))
                await ws.send_json(_envelope("agent_event", {"task_id": tid, "phase": "plan", "message": "Task accepted"}))
                decision = POLICY.evaluate_action(mode, is_destructive=False)
                if decision.requires_approval:
                    await ws.send_json(
                        _envelope(
                            "approval_request",
                            {"request_id": tid, "action": prompt[:120], "reason": decision.reason, "risk": decision.risk},
                        )
                    )
                else:
                    STORE.update_task(tid, "running")
                    await ws.send_json(_envelope("agent_event", {"task_id": tid, "phase": "act", "message": "Calling model..."}))
                    try:
                        reply = await ORCHESTRATOR.complete([{"role": "user", "content": prompt}], model=payload.get("model"))
                        STORE.update_task(tid, "done", reply)
                        await ws.send_json(_envelope("agent_event", {"task_id": tid, "phase": "done", "message": reply}))
                    except Exception as exc:
                        STORE.update_task(tid, "error", str(exc))
                        await ws.send_json(_envelope("agent_event", {"task_id": tid, "phase": "error", "message": str(exc)}))
    except WebSocketDisconnect:
        pass
    finally:
        for t in bg_tasks:
            t.cancel()
        STORE.log_event("info", "Studio client disconnected")
