import tempfile
import unittest
from pathlib import Path

from hermes_host.coding import CodingSuite
from hermes_host.memory import StudioStore
from hermes_host.security import PermissionPolicyEngine, redact_secrets, verify_token
from hermes_host.skills import load_skills, save_skill, seed_default_skills


class TestSecurity(unittest.TestCase):
    def test_redact_secrets(self):
        sample = "OPENAI_API_KEY=sk-1234567890abcdef123456\nAuthorization: Bearer abcdefghijklmno123"
        out = redact_secrets(sample)
        self.assertNotIn("sk-1234567890abcdef123456", out)
        self.assertNotIn("abcdefghijklmno123", out)
        self.assertIn("REDACTED", out)

    def test_verify_token(self):
        self.assertTrue(verify_token("hs_abc", "hs_abc"))
        self.assertFalse(verify_token("hs_abc", "hs_xyz"))
        self.assertFalse(verify_token("", "hs_xyz"))

    def test_policy_engine(self):
        engine = PermissionPolicyEngine(mode="ask_destructive")
        self.assertTrue(engine.evaluate_command("ls -la").allowed)
        decision = engine.evaluate_command("rm -rf /tmp/foo")
        self.assertFalse(decision.allowed)
        self.assertTrue(decision.requires_approval)
        self.assertEqual(decision.risk, "high")

        strict = PermissionPolicyEngine(mode="strict_manual")
        self.assertTrue(strict.evaluate_command("echo hi").requires_approval)


class TestMemoryAndSkills(unittest.TestCase):
    def test_store_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StudioStore(Path(tmp) / "test.db")
            tid = store.create_task("Build feature", mode="code")
            store.update_task(tid, "done", "Finished with sk-1234567890abcdef123456")
            tasks = store.list_tasks()
            self.assertEqual(len(tasks), 1)
            self.assertEqual(tasks[0]["status"], "done")
            self.assertNotIn("sk-1234567890abcdef123456", tasks[0]["result"])

            store.set_memory("project", "stack", "FastAPI + Tauri")
            self.assertEqual(len(store.list_memories("project")), 1)

            jid = store.upsert_cron_job("Morning check", 3600, "Run tests")
            self.assertTrue(jid)
            self.assertEqual(len(store.list_cron_jobs()), 1)

    def test_skills_loader(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "skills"
            seed_default_skills(root)
            save_skill("custom", "demo", "---\nname: demo\ndescription: Demo skill.\n---\n# Demo\n", root)
            skills = load_skills(root)
            names = {s["name"] for s in skills}
            self.assertIn("git-pr-workflow", names)
            self.assertIn("macos-app-automator", names)
            self.assertIn("demo", names)


class TestCodingSuite(unittest.TestCase):
    def test_surgical_replace_and_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            target = ws / "app.py"
            target.write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
            suite = CodingSuite(ws)
            hits = suite.search_text("greet")
            self.assertEqual(len(hits), 1)
            res = suite.surgical_replace("app.py", "return 'hi'", "return 'hello'")
            self.assertIn("-    return 'hi'", res["diff"])
            self.assertIn("+    return 'hello'", res["diff"])
            self.assertIn("hello", target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
