"""No internet/keys. Protocol fixtures exercise the real CLI, not a model evaluation."""
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tests/eval"))
import run_1017 as agent
from local_ppt_tools import LocalTools

ID = agent.TARGET
LIST = {"data": [{"id": ID}]}


def packet(model=ID, calls=()):
    msg = {"role": "assistant", "content": None if calls else "OK", "reasoning_content": "private-test"}
    if calls:
        msg["tool_calls"] = [
            {"id": f"tool_{i}", "type": "function",
             "function": {"name": name, "arguments": json.dumps(args)}}
            for i, (name, args) in enumerate(calls)]
    return {"model": model, "choices": [{"message": msg, "finish_reason": "tool_calls" if calls else "stop"}]}


class StrictTests(unittest.TestCase):
    def setUp(self):
        self.client = agent.Client(agent.PUBLIC, "fixture-only", time.monotonic()+90, "enabled")
        (ROOT/"workspace").mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT/"workspace")
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name)/"work"
        self.work.mkdir()
        self.local = LocalTools(ROOT, self.work)

    def test_stop_before_materials(self):
        with patch.object(self.client, "request", return_value={"data": [
                {"id": "deepseek-flash"}, {"id": "deepseek-v4.1-flash-1214"}]}) as call:
            with self.assertRaisesRegex(agent.Stop, "NO_1017"):
                self.client.verify()
            call.assert_called_once_with("/models")
        for invalid in ("deepseek-v4-flash", ID+"-backup", "1017", "deepseek-flash", "other/"+ID):
            self.assertFalse(agent.exact(invalid))
        self.assertTrue(agent.exact("deepseek-ai/DeepSeek-V4.1-Flash-1017"))

    def test_new_checkout_configures_bailian_without_saving_key(self):
        base = "https://llm-demo.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
        config = self.work/"workspace/ds1017/bailian.json"
        with patch.object(agent, "ROOT", self.work), patch.dict(
                "os.environ", {"DS1017_BASE_URL": "", "DASHSCOPE_API_KEY": "fixture-only"}):
            with patch.object(sys.stdin, "isatty", return_value=False):
                with self.assertRaisesRegex(agent.Stop, "MISSING_ENDPOINT"):
                    agent.default_base()
            with patch.object(sys.stdin, "isatty", return_value=True):
                with patch("builtins.input", return_value=base+"?key=bad"):
                    with self.assertRaises(agent.Stop):
                        agent.default_base()
                self.assertFalse(config.exists())
                with patch("builtins.input", return_value=base+"/") as ask:
                    self.assertEqual(agent.default_base(), base)
                    self.assertEqual(agent.default_base(), base)
                    ask.assert_called_once()
                self.assertEqual(json.loads(config.read_text(encoding="utf8")), {"base_url": base})

    def test_bailian_config_and_version_pin(self):
        base = "https://llm-demo.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
        config = self.work/"workspace/ds1017/bailian.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"base_url": base}), encoding="utf8")
        with patch.object(agent, "ROOT", self.work), patch.dict("os.environ", {"DS1017_BASE_URL": ""}):
            self.assertEqual(agent.default_base(), base)
            self.assertEqual(agent.endpoint(base), "DASHSCOPE_API_KEY")
            config.write_text(json.dumps({"base_url": base.replace(".com/", ".com.invalid/")}), encoding="utf8")
            with self.assertRaisesRegex(agent.Stop, "INVALID_BAILIAN"):
                agent.default_base()
        c = agent.Client(base, "fixture", time.monotonic()+30, "enabled")
        listed = {"data": [{"id": "vanchin/"+ID}, {"id": ID}, {"id": "deepseek-flash"}]}
        with patch.object(c, "request", side_effect=[listed, packet(), packet(), packet("deepseek-flash")]) as request:
            c.verify()
            self.assertEqual(c.model, ID)
            self.assertFalse(request.call_args.args[1]["enable_thinking"])
            c.chat([])
            body = request.call_args.args[1]
            self.assertTrue(body["enable_thinking"])
            self.assertNotIn("thinking", body)
            self.assertIn("tools", body)
            with self.assertRaisesRegex(agent.Stop, "MODEL_CHANGED"):
                c.chat([])

    def test_bailian_read_image(self):
        from PIL import Image
        base = "https://llm-demo.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
        c = agent.Client(base, "fixture", time.monotonic()+30, "enabled")
        Image.new("RGB", (15, 9)).save(self.work/"page.png")
        with patch.object(c, "request", side_effect=[LIST, packet(), packet(), packet("deepseek-flash")]) as request:
            c.verify()
            with self.assertRaises(ValueError):
                agent.inspect_image(c, self.local, {"path": "../page.png"})
            self.assertTrue(agent.inspect_image(c, self.local, {"path": "page.png"})["available"])
            body = request.call_args.args[1]
            self.assertNotIn("tools", body)
            self.assertEqual(body["model"], ID)
            self.assertTrue(body["messages"][0]["content"][0]["image_url"]["url"].startswith("data:image/png;base64,"))
            self.assertNotIn("base64", json.dumps(c.calls))
            with self.assertRaisesRegex(agent.Stop, "MODEL_CHANGED"):
                agent.inspect_image(c, self.local, {"path": "page.png"})
            self.assertFalse(agent.inspect_image(c, self.local, {"path": "page.png"})["available"])

    def test_probe_and_every_round_checked(self):
        with patch.object(self.client, "request", side_effect=[LIST, packet("deepseek-flash")]) as call:
            with self.assertRaisesRegex(agent.Stop, "MODEL_CHANGED"):
                self.client.verify()
            self.assertNotIn("tools", call.call_args.args[1])
        with patch.object(self.client, "request", side_effect=[LIST, packet(), packet(None)]):
            self.client.verify()
            with self.assertRaisesRegex(agent.Stop, "MODEL_CHANGED"):
                self.client.chat([])

    def test_separate_secrets_and_limits(self):
        self.assertEqual(agent.endpoint(agent.PUBLIC), "DEEPSEEK_API_KEY")
        self.assertEqual(agent.endpoint("http://127.0.0.1:8080/v1"), "DS1017_API_KEY")
        for bad in ("http://example.org", "https://u:p@example.org", "https://example.org/?key=1"):
            with self.assertRaises(agent.Stop):
                agent.endpoint(bad)
        self.client.end = time.monotonic()-1
        with self.assertRaisesRegex(agent.Stop, "TIME_LIMIT"):
            self.client.request("/models")

    def test_offline_http_preflight_before_any_task(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from threading import Thread
        traffic = []

        class Gateway(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                traffic.append(self.path)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"data":[{"id":"deepseek-flash"}]}')

        with HTTPServer(("127.0.0.1", 0), Gateway) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with patch.object(agent, "ROOT", self.work), patch.dict(
                    "os.environ", {"DS1017_API_KEY": "test-only", "DS1017_MODEL": "",
                                   "NO_PROXY": "127.0.0.1"}):
                    code = agent.main(["--case", "E8", "--base-url", f"http://127.0.0.1:{server.server_port}/v1"])
                self.assertEqual(code, 2)
                self.assertEqual(traffic, ["/v1/models"])
                report, = self.work.rglob("report.json")
                self.assertNotIn("test-only", report.read_text(encoding="utf8"))
                self.assertFalse((report.parent/"work").exists())
            finally:
                server.shutdown()
                thread.join()

    def test_materials_and_multi_turn(self):
        for n in range(1, 11):
            turns, sources = agent.fixture("E"+str(n))
            self.assertNotIn("Holdout", "".join(turns))
            self.assertNotIn("prompt.md", [p.name for p in sources])
        turns, files = agent.prepare(agent.parse_args(["--case", "E3", "--then-e6"]), self.work)
        self.assertEqual(len(turns), 4)
        self.assertEqual(files, ["inputs/source_data.md"])
        self.assertIn("contain", turns[2])
        self.assertNotIn("99.95", agent.fixture("E5")[0][0])

    def test_paths_and_blueprint(self):
        for path in ("../file", "C:/file", r"..\file", "//host/file", "x:stream",
                     "inputs/f.yaml", "references/f.yaml", "NUL.txt", "SKILL.md"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.local.invoke("write_file", {"path": path, "content": "x"}, 5)
        for args in (["python", "-c", "x"], ["export", "../secret", "-o", "a.pptx"],
                     ["convert", "x", "--output=../f"], ["compile", "f", "-o", "inputs/x"]):
            with self.assertRaises(ValueError):
                self.local.ppt(args, 5)
        for text in ('image: C:/file', 'src: ../../secret', 'slug: a/b', 'src: https://example.org/image'):
            (self.work/"x.yaml").write_text(text, encoding="utf8")
            with self.assertRaises(ValueError):
                self.local.ppt(["compile", "x.yaml", "-o", "deck"], 5)

    def test_real_cli_turn_and_privacy(self):
        # Only this test replays fixed calls, using a shipped example and no model service.
        example = self.local.ppt(["example", "hero"], 10)["examples"]["hero"]["blueprint"]
        calls = [("write_file", {"path": "demo.yaml", "content": json.dumps(example)})]
        for args in (["compile", "demo.yaml", "-o", "deck"], ["check", "deck", "--level", "auto"],
                     ["screenshot", "deck", "-o", "shots", "--scale", "1"],
                     ["export", "deck", "-o", "demo.pptx"]):
            calls.append(("ppt", {"args": args}))
        report = {"tools": [], "calls": self.client.calls}
        with patch.object(self.client, "request", side_effect=[LIST, packet(), packet(calls=calls), packet()]) as req:
            self.client.verify()
            status = agent.run_agent(self.client, self.local, ["fixture"], [], agent.parse_args([]), report)
            final = req.call_args.args[1]["messages"]
            self.assertTrue(any(m.get("reasoning_content") == "private-test" for m in final))
        self.assertEqual(status, "EXPORTED")
        self.assertTrue((self.work/"demo.pptx").is_file())
        self.assertNotIn("private-test", json.dumps(report))
        self.assertNotIn("fixture-only", json.dumps(report))
        self.assertEqual(len(report["tools"]), 5)


if __name__ == "__main__":
    unittest.main()
