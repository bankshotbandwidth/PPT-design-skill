"""Offline tests. Only the last test requires the optional pinned DeerFlow environment."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests/eval"))
import run_deerflow as df
import run_1017 as base
import run_deerflow_suite as suite


class DeerFlowTests(unittest.TestCase):
    def test_layout_cases_reuse_sanitized_inputs(self):
        for label in ("A", "B"):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                turns, files = base.prepare(base.parse_args(suite.arguments(label)), Path(tmp))
                self.assertEqual(len(turns), 1)
                self.assertEqual(sum(f.endswith(".png") for f in files), 5)
                self.assertEqual(sum(f.endswith(".pptx") for f in files), int(label == "B"))
                self.assertEqual(sum(f.endswith(".md") for f in files), 1 if label == "A" else 2)

    def test_frozen_suite_prepares_all_inputs_offline(self):
        self.assertEqual(len(set(suite.CASES)), 15)
        for label in suite.CASES:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                options = base.parse_args(suite.arguments(label))
                turns, files = base.prepare(options, Path(tmp))
                turns.extend(suite.followups(label))
                self.assertEqual(len(turns), {"E3": 4, "T": 4, "E5": 2, "W": 3}.get(label, 1))
                if label == "T":
                    self.assertEqual(files, ["inputs/01_arch_overview.png"])
                self.assertTrue(all(turns))

    def test_core_followups_and_item_repeats(self):
        self.assertEqual(set(suite.CORE), set(suite.CASES) - {"J", "L", "W", "X", "Y"})
        self.assertEqual(suite.followups("E5", True), suite.followups("W"))
        self.assertEqual(len(suite.followups("E1", True)), 1)
        metrics = suite.usage_metrics({"tools": [
            dict(command="example", theme_number=2, field_ids=["abc", "def"]),
            dict(command="example", theme_number=2, field_ids=["abc"]),
            dict(command="patch", theme_number=2)],
            "calls":[dict(summary=True, seconds=1.25, prompt_tokens=500, completion_tokens=25)]})
        self.assertEqual((metrics["theme_repeats"], metrics["field_repeats"]), (1, 1))
        self.assertEqual((metrics["summaries"], metrics["summary_prompt_tokens"]), (1, 500))

    def test_paths_stay_within_local_tools_policy(self):
        path = df.relative_arg
        self.assertEqual(path("/mnt/user-data/uploads/图.png"), "inputs/图.png")
        self.assertEqual(path("/mnt/user-data/outputs/abc.pptx"), "abc.pptx")
        self.assertEqual(path("/mnt/skills/public/byd-ppt-maker/SKILL.md"), "SKILL.md")
        with tempfile.TemporaryDirectory() as tmp:
            tools = base.LocalTools(ROOT, Path(tmp))
            for name in ("/mnt/user-data/uploads/a.md", "/mnt/user-data/workspace/../a.md",
                         "/mnt/skills/public/byd-ppt-maker/SKILL.md", "/mnt/skills/other/a.md"):
                with self.assertRaises(ValueError):
                    tools.path(path(name), write=True)

    def test_budget_counts_failed_visual_requests_and_final_answer(self):
        client = Mock(calls=[], visual_calls=0, bailian=True)
        client.chat.side_effect = [base.Stop("HTTP_429"), {"content": "done"}]
        session = df.Session(client, None, base.parse_args(["--max-rounds", "2"]), {})
        with self.assertRaisesRegex(base.Stop, "HTTP_429"):
            session.chat([], visual=True)
        self.assertEqual(session.chat([{"role": "user"}])["content"], "done")
        with self.assertRaisesRegex(base.Stop, "ROUND_LIMIT"):
            session.chat([])
        self.assertEqual(client.chat.call_count, 2)
        self.assertEqual(session.report["attempts"], 2)

    @unittest.skipUnless(importlib.util.find_spec("deerflow"), "optional DeerFlow environment")
    def test_real_lead_graph_offline(self):
        # Keep process-wide config, skill storage and model reflection isolated.
        for flag in ("--fixture", "--summary-fixture"):
            subprocess.run([sys.executable, __file__, flag], cwd=ROOT, check=True, timeout=90)


def offline_graph():
    # Use the current instruction body to check progressive disclosure across versions.
    skill_body = (ROOT / "SKILL.md").read_text(encoding="utf8").split("\n---\n", 1)[1]
    instruction = next(line for line in skill_body.splitlines() if line.strip() and not line.startswith("#"))
    assert len(instruction) >= 10
    client = base.Client(base.PUBLIC, "fixture-only", time.monotonic()+80, "enabled")
    client.model = base.TARGET
    client.calls.append({"probe": True})
    calls = [
        ("read_file", dict(path="/mnt/skills/public/byd-ppt-maker/SKILL.md")),
        ("ask_clarification", dict(question="选择主题", clarification_type="approach_choice")),
        ("write_file", dict(path="/mnt/user-data/workspace/brief.yaml", content="slides: []")),
        ("ppt", dict(args=["example", "--help"])),
    ]

    def fake_chat(messages, *, tools):
        assert sorted(t["function"]["name"] for t in tools) == df.ALLOWED
        assert "byd-ppt-maker" in str(messages[0])
        assert instruction not in str(messages[0])
        i = len(client.calls)
        if i == 2:
            assert any(instruction in str(m) for m in messages if m["role"] == "tool")
            assert any("剩余请求 64" in str(m) for m in messages if m["role"] == "tool")
            assert any(m.get("reasoning_content") == "fixture-private" for m in messages)
        client.calls.append({})
        if i > len(calls):
            return dict(content="完成")
        name, args = calls[i-1]
        return dict(content="", reasoning_content="fixture-private", tool_calls=[
            dict(id=f"call_{i}", type="function", function=dict(name=name, arguments=json.dumps(args)))])

    client.chat = fake_chat
    report = {"tools": []}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)/"work"
        work.mkdir()
        status = df.run_agent(client, base.LocalTools(ROOT, work), ["做 PPT", "选 2"], [],
                              base.parse_args(["--case", "E5"]), report)
        assert status == "INTERACTION_REVIEW"
        assert report["skill_listed"] and report["tools"][0]["scope"] == "skill"
        assert [e["name"] for e in report["tools"]] == [n for n, _ in calls]
        assert all(e["ok"] for e in report["tools"])
        assert report["attempts"] == 5 and len(report["timings"]) == 2
        assert (work/"brief.yaml").read_text() == "slides: []"
        assert "fixture-private" not in json.dumps(report)
        for file in work.parent.rglob("*"):
            if file.is_file():
                assert b"fixture-private" not in file.read_bytes()


def offline_summary():
    client = base.Client(base.PUBLIC, "fixture-only", time.monotonic()+80, "enabled")
    client.model = base.TARGET
    client.calls.append({"probe": True})
    normal = 0
    def fake_chat(messages, *, tools):
        nonlocal normal
        client.calls.append({})
        if not tools:
            return dict(content="offline summary marker")
        normal += 1
        if normal == 7:
            assert "offline summary marker" in str(messages)
            return dict(content="完成")
        return dict(content="", tool_calls=[dict(id=f"step{normal}", type="function",
                    function=dict(name="ppt", arguments=json.dumps({"args":["example", "--theme", str(normal)]})))])
    client.chat = fake_chat
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)/"work"
        work.mkdir()
        report = {"tools": []}
        options = base.parse_args(["--case", "E5", "--summary-tokens", "500"])
        df.run_agent(client, base.LocalTools(ROOT, work), ["test"], [], options, report)
        n = sum(bool(c.get("summary")) for c in client.calls)
        assert n > 0 and normal == 7 and report["attempts"] == n + normal


if __name__ == "__main__":
    if sys.argv[1:] == ["--summary-fixture"]:
        offline_summary()
    elif sys.argv[1:] == ["--fixture"]:
        offline_graph()
    else:
        unittest.main()
