import os
import secrets
from pathlib import Path
from typing import Optional

HERMES_HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
SKILLS_DIR = HERMES_HOME / "skills"
DB_PATH = HERMES_HOME / "studio.db"
TOKEN_PATH = HERMES_HOME / "studio_token"
HOST = os.environ.get("HERMES_HOST", "0.0.0.0")
PORT = int(os.environ.get("HERMES_PORT", "8765"))
DEFAULT_MODEL = os.environ.get("HERMES_MODEL", "loyal-6gb-mlx")
LM_STUDIO_URL = os.environ.get("LM_STUDIO_URL", "http://127.0.0.1:1235/v1")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434/v1")


def ensure_dirs() -> None:
    HERMES_HOME.mkdir(parents=True, exist_ok=True)
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)


def load_or_create_token(path: Optional[Path] = None) -> str:
    target = path or TOKEN_PATH
    env_token = os.environ.get("HERMES_TOKEN", "").strip()
    if env_token:
        return env_token
    ensure_dirs()
    if target.exists():
        token = target.read_text(encoding="utf-8").strip()
        if token:
            return token
    token = f"hs_{secrets.token_urlsafe(24)}"
    target.write_text(token, encoding="utf-8")
    try:
        os.chmod(target, 0o600)
    except OSError:
        pass
    return token
