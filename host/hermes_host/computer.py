import base64
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict


def check_macos_permissions() -> Dict[str, bool]:
    """Best-effort check for Screen Recording and Accessibility permissions."""
    accessibility = False
    screen_recording = False
    try:
        from ApplicationServices import AXIsProcessTrusted  # type: ignore
        accessibility = bool(AXIsProcessTrusted())
    except Exception:
        accessibility = False
    try:
        from Quartz import CGPreflightScreenCaptureAccess  # type: ignore
        screen_recording = bool(CGPreflightScreenCaptureAccess())
    except Exception:
        screen_recording = shutil.which("screencapture") is not None
    return {"screen_recording": screen_recording, "accessibility": accessibility}


def capture_screen_jpeg_b64() -> Dict[str, Any]:
    """Capture primary display as base64 JPEG (uses mss if installed, else screencapture)."""
    try:
        import io
        import mss  # type: ignore
        from PIL import Image  # type: ignore

        with mss.mss() as sct:
            mon = sct.monitors[1]
            raw = sct.grab(mon)
            img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=65)
            return {
                "format": "jpeg",
                "width": raw.width,
                "height": raw.height,
                "data_b64": base64.b64encode(buf.getvalue()).decode("ascii"),
            }
    except Exception:
        pass

    if shutil.which("screencapture"):
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=True) as tmp:
            res = subprocess.run(
                ["screencapture", "-x", "-t", "jpg", tmp.name],
                capture_output=True,
                timeout=5,
            )
            if res.returncode == 0 and Path(tmp.name).stat().st_size > 0:
                data = Path(tmp.name).read_bytes()
                return {
                    "format": "jpeg",
                    "width": 0,
                    "height": 0,
                    "data_b64": base64.b64encode(data).decode("ascii"),
                }
    return {"format": "jpeg", "width": 0, "height": 0, "data_b64": ""}


def dispatch_hid_event(event: Dict[str, Any]) -> Dict[str, Any]:
    """Execute remote mouse/keyboard input via cliclick when available."""
    kind = event.get("kind")
    cliclick = shutil.which("cliclick")
    if not cliclick:
        return {"ok": False, "error": "cliclick not installed (brew install cliclick)"}

    x = int(event.get("x", 0))
    y = int(event.get("y", 0))
    cmd = None
    if kind == "move":
        cmd = [cliclick, f"m:{x},{y}"]
    elif kind == "click":
        cmd = [cliclick, f"rc:{x},{y}" if event.get("button") == "right" else f"c:{x},{y}"]
    elif kind == "dblclick":
        cmd = [cliclick, f"dc:{x},{y}"]
    elif kind == "type":
        cmd = [cliclick, f"t:{event.get('text', '')}"]
    elif kind == "key":
        cmd = [cliclick, f"kp:{event.get('key', '')}"]
    if not cmd:
        return {"ok": False, "error": f"Unsupported HID kind: {kind}"}

    res = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
    return {"ok": res.returncode == 0, "error": res.stderr.strip() if res.returncode != 0 else None}
