import difflib
import subprocess
from pathlib import Path
from typing import Dict, List, Optional


class CodingSuite:
    """Surgical file editing, search, unified diffs, and git checkpointing."""

    def __init__(self, workspace: Path) -> None:
        self.workspace = Path(workspace).resolve()

    def search_text(self, query: str, max_results: int = 50) -> List[Dict[str, object]]:
        if not query:
            return []
        try:
            proc = subprocess.run(
                ["rg", "--line-number", "--no-heading", "--color", "never", query, str(self.workspace)],
                capture_output=True,
                text=True,
                timeout=10,
            )
            hits = []
            for line in proc.stdout.splitlines()[:max_results]:
                parts = line.split(":", 2)
                if len(parts) == 3:
                    hits.append({"path": parts[0], "line": int(parts[1]), "text": parts[2]})
            return hits
        except FileNotFoundError:
            hits = []
            for path in self.workspace.rglob("*"):
                if not path.is_file() or ".git" in path.parts:
                    continue
                try:
                    for idx, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                        if query in line:
                            hits.append({"path": str(path), "line": idx, "text": line})
                            if len(hits) >= max_results:
                                return hits
                except OSError:
                    continue
            return hits

    def create_git_checkpoint(self, message: str = "hermes-checkpoint") -> Optional[str]:
        if not (self.workspace / ".git").exists():
            return None
        subprocess.run(["git", "-C", str(self.workspace), "add", "-A"], capture_output=True, text=True)
        res = subprocess.run(
            ["git", "-C", str(self.workspace), "commit", "--allow-empty", "-m", message],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            return None
        rev = subprocess.run(
            ["git", "-C", str(self.workspace), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
        )
        return rev.stdout.strip() or None

    def rollback_checkpoint(self, ref: str) -> bool:
        if not (self.workspace / ".git").exists() or not ref:
            return False
        res = subprocess.run(
            ["git", "-C", str(self.workspace), "reset", "--hard", ref],
            capture_output=True,
            text=True,
        )
        return res.returncode == 0

    def surgical_replace(self, rel_path: str, target: str, replacement: str) -> Dict[str, object]:
        path = (self.workspace / rel_path).resolve()
        if not str(path).startswith(str(self.workspace)):
            raise ValueError("Path escapes workspace root")
        original = path.read_text(encoding="utf-8")
        if target not in original:
            raise ValueError("Target snippet not found in file")
        updated = original.replace(target, replacement, 1)
        diff = "".join(
            difflib.unified_diff(
                original.splitlines(keepends=True),
                updated.splitlines(keepends=True),
                fromfile=f"a/{rel_path}",
                tofile=f"b/{rel_path}",
            )
        )
        path.write_text(updated, encoding="utf-8")
        return {"path": rel_path, "diff": diff}
