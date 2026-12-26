from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import SKILLS_DIR

DEFAULT_SKILLS: Dict[str, str] = {
    "software-development/git-pr-workflow/SKILL.md": (
        "---\nname: git-pr-workflow\ndescription: Checkpoint, diff, commit, and summarize pull requests safely.\n---\n\n"
        "# Git PR Workflow\n\n1. Check `git status` and create a checkpoint before edits.\n"
        "2. Make minimal surgical edits.\n3. Run tests and inspect `git diff`.\n"
        "4. Write a concise summary of changes and verification.\n"
    ),
    "autonomous-ai-agents/macos-app-automator/SKILL.md": (
        "---\nname: macos-app-automator\ndescription: Automate native macOS apps via Accessibility coordinates and screenshot verification.\n---\n\n"
        "# macOS App Automator\n\n1. Capture a screenshot before acting.\n"
        "2. Locate targets via Accessibility tree first, vision second.\n"
        "3. Execute click/type/hotkey and re-capture to verify state.\n"
    ),
}


def load_skills(skills_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    root = Path(skills_dir or SKILLS_DIR)
    if not root.exists():
        return []
    items: List[Dict[str, Any]] = []
    for path in sorted(root.rglob("SKILL.md")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        name = path.parent.name
        description = ""
        if text.startswith("---"):
            parts = text.split("---", 2)
            if len(parts) >= 3:
                for line in parts[1].splitlines():
                    if line.startswith("name:"):
                        name = line.split(":", 1)[1].strip()
                    elif line.startswith("description:"):
                        description = line.split(":", 1)[1].strip()
        items.append(
            {
                "name": name,
                "description": description,
                "path": str(path),
                "category": path.parent.parent.name if path.parent.parent != root else "general",
                "content": text,
            }
        )
    return items


def save_skill(category: str, name: str, content: str, skills_dir: Optional[Path] = None) -> Path:
    root = Path(skills_dir or SKILLS_DIR)
    safe_cat = "".join(c for c in category if c.isalnum() or c in "-_").strip() or "custom"
    safe_name = "".join(c for c in name if c.isalnum() or c in "-_").strip() or "skill"
    target = root / safe_cat / safe_name / "SKILL.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def seed_default_skills(skills_dir: Optional[Path] = None) -> None:
    root = Path(skills_dir or SKILLS_DIR)
    for rel, content in DEFAULT_SKILLS.items():
        target = root / rel
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
