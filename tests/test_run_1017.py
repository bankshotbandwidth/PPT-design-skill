"""No internet/keys. Protocol fixtures exercise the real CLI, not a model evaluation."""
import json
from pathlib import Path
import sys
import subprocess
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

    def test_noop_compile_preserves_live_export_only(self):
        def invoke(*args):
            return self.local.ppt(list(args), 20)
        bp = self.work/"brief.yaml"
        bp.write_text("slides: [{macro: cover_editorial, title: First}]")
        compile_args = ("compile", "brief.yaml", "-o", "deck")
        invoke(*compile_args)
        invoke("export", "deck", "-o", "out.pptx")
        self.assertTrue(invoke(*compile_args)["same_deck_as_last_export"])
        self.assertIn(self.work/"out.pptx", self.local.exports)
        bp.write_text("slides: [{macro: cover_editorial, title: Second}]")
        self.assertFalse(invoke(*compile_args)["same_deck_as_last_export"])
        self.assertFalse(self.local.exports)

    def test_summary_omits_tools_and_records_usage(self):
        self.client.model = agent.TARGET
        response = packet()
        response["usage"] = dict(prompt_tokens=123, completion_tokens=45, prompt_tokens_details={"cached_tokens": 10})
        with patch.object(self.client, "request", return_value=response) as call:
            self.client.chat([{"role":"user","content":"test"}], tools=[])
        self.assertNotIn("tools", call.call_args.args[1])
        self.assertNotIn("tool_choice", call.call_args.args[1])
        self.assertTrue(self.client.calls[-1]["summary"])
        self.assertEqual(self.client.calls[-1]["cached_tokens"], 10)

    def test_candidate_sheet_is_local_and_logged_without_query(self):
        self.client.bailian = True
        query = "园区 光伏 private-label"
        path = "lookup.jpg"
        args = ["example", "--query", query, "-o", path]
        steps = [LIST, packet(), packet(calls=[("ppt", {"args": args})]),
                 packet(calls=[("read_image", {"path": path})]), packet(), packet()]
        report = {"tools": []}
        with patch.object(self.client, "request", side_effect=steps):
            self.client.verify()
            with self.assertRaisesRegex(agent.Stop, "NO_EXPORT"):
                agent.run_agent(self.client, self.local, ["draft"], [], agent.parse_args([]), report)
        first, second = report["tools"]
        self.assertTrue(first["ok"] and second["ok"])
        self.assertEqual(len(first["query_id"]), 12)
        self.assertEqual(first["sheet_id"], second["file_id"])
        self.assertEqual(len(first["candidate_ids"]), sum(first["visual_options"].values()))
        self.assertNotIn("cov_illus_", json.dumps(report))
        self.assertIn("direct", first["matches"]["cover_split_image.image"])
        self.assertEqual(self.client.visual_calls, 1)
        self.assertNotIn("private-label", json.dumps(report))
        self.assertLess((self.work/path).stat().st_size, 512*1024)
        for target in ("../outside.jpg", "inputs/old.jpg", "assets/themes/new.jpg"):
            with self.assertRaises(ValueError):
                self.local.ppt(args[:-1]+[target], 10)
        (self.work/path).write_bytes(b"unchanged")
        result = self.local.ppt(args, 10)
        self.assertIn("sheet_warning", result)
        self.assertNotIn("candidate_sheet", result)
        self.assertTrue(result["visual_options"])
        self.assertEqual((self.work/path).read_bytes(), b"unchanged")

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

    def test_curated_image_is_read_only_and_catalogued(self):
        item = self.local.ppt(["media", "--category", "3d", "--top", "1"], 10)["items"][0]
        path = item["file"]
        image = self.local.image_path(path)
        self.assertTrue(image.is_file())
        self.assertEqual(image, self.local.image_path("assets/curated_media/" + path))
        for bad in ("cutouts_png/../manifest.json", "cutouts_png/absent.png", "assets/curated_media/manifest.json"):
            with self.assertRaises(ValueError):
                self.local.image_path(bad)
        with self.assertRaises(ValueError):
            self.local.path("assets/curated_media/" + path, write=True)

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

    def test_converted_entry_and_help(self):
        from pptx import Presentation
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_textbox(100, 100, 900000, 900000).text = "Example"
        deck.save(self.work/"source.pptx")
        self.assertTrue(self.local.ppt(["convert", "--help"], 10)["ok"])
        result = self.local.ppt(["convert", "source.pptx", "-o", "copy"], 15)
        self.assertTrue(result["ok"])
        self.assertIn("copy/source.pptd", result["pptd"].replace(chr(92), "/"))
        self.assertTrue(self.local.ppt(["export", "copy/source.pptd", "-o", "out.pptx"], 15)["ok"])
        with self.assertRaises(ValueError):
            self.local.ppt(["export", "copy/unknown.pptd", "-o", "out.pptx"], 10)
        with self.assertRaisesRegex(ValueError, "Missing value"):
            self.local.ppt(["export", "copy", "-o"], 10)

    def test_tool_metrics_do_not_log_arguments(self):
        calls = [("read_file", {"path": "private-label.md"}),
                 ("ppt", {"args": ["example", "private-label"]})]
        report = {"tools": []}
        with patch.object(self.client, "request", side_effect=[LIST, packet(), packet(calls=calls), packet()]):
            self.client.verify()
            with self.assertRaisesRegex(agent.Stop, "NO_EXPORT"):
                agent.run_agent(self.client, self.local, ["fixture"], [], agent.parse_args([]), report)
        self.assertNotIn("private-label", json.dumps(report))
        self.assertEqual([e["failure"] for e in report["tools"]], ["FileNotFoundError", "UnknownExample"])
        self.assertIn("file_id", report["tools"][0])
        self.assertGreater(report["tools"][1]["response_chars"], 0)

    def test_gallery_preview_before_plan_uses_shared_vision_budget(self):
        self.client.bailian = True
        path = "assets/themes/design_gallery.jpg"
        with self.assertRaises(ValueError):
            self.local.path(path, write=True)
        with self.assertRaisesRegex(ValueError, "read_image"):
            self.local.invoke("read_file", {"path": path}, 5)
        steps = [LIST, packet(), packet(calls=[("read_image", {"path": path})]), packet(),
                 packet(calls=[("write_file", {"path": "plan.yaml", "content": "slides: []"})]), packet()]
        report = {"tools": []}
        with patch.object(self.client, "request", side_effect=steps) as request:
            self.client.verify()
            with self.assertRaisesRegex(agent.Stop, "NO_EXPORT"):
                agent.run_agent(self.client, self.local, ["draft"], [], agent.parse_args([]), report)
        first, second = report["tools"]
        self.assertTrue(first["ok"] and first["design_gallery"] and second["plan_write"])
        self.assertEqual(self.client.visual_calls, 1)
        self.assertNotIn("base64", json.dumps(report))
        self.assertIsNone(report["timings"][0]["last_export_s"])

    def test_timing_per_input_excludes_stale_and_failed_outputs(self):
        report = {"tools": []}
        export = ("ppt", {"args":["export","deck","-o","file.pptx"]})
        steps = [LIST, packet(), packet(calls=[export, export, export]), packet(), packet(),
                 packet(calls=[export]), packet()]
        calls = iter([True, False, True, True])
        def invoke(*args):
            if not next(calls):
                return {"ok": False, "error_type": "CheckError"}
            self.local.export_ready_at = time.monotonic()
            self.local.exports[self.work/"file.pptx"] = {"clean": True}
            return {"ok": True, "pptx": "file.pptx", "verification": {"clean": True}}
        with patch.object(self.client, "request", side_effect=steps), patch.object(
                self.local, "invoke", side_effect=invoke):
            self.client.verify()
            agent.run_agent(self.client, self.local, ["draft","ask","edit"], [], agent.parse_args([]), report)
        draft, ask, edit = report["timings"]
        self.assertEqual([len(t["exports"]) for t in report["timings"]], [2,0,1])
        self.assertIsNone(ask["first_verified_s"])
        self.assertIsNone(ask["last_export_s"])
        self.assertEqual(draft["input_at_s"], 0)
        self.assertEqual(draft["first_verified_s"], draft["exports"][0]["seconds"])
        self.assertEqual(draft["last_export_s"], draft["exports"][-1]["seconds"])
        self.assertLessEqual(edit["last_export_s"], edit["answer_s"])
        self.assertAlmostEqual(edit["input_at_s"]+edit["last_export_s"],edit["exports"][0]["at_s"],delta=.002)

    def test_budget_is_shared_and_no_visual_overrun(self):
        self.assertEqual(agent.parse_args([]).max_rounds, 65)
        opts = agent.parse_args(["--max-rounds", "2"])
        call = ("read_image", {"path": "page.png"})
        (self.work / "page.png").write_bytes(b"fixture")
        c = self.client
        c.bailian = True
        report = {"tools": []}
        with patch.object(c, "request", side_effect=[LIST, packet(), packet(calls=[call, call]), packet()]):
            c.verify()
            with self.assertRaisesRegex(agent.Stop, "ROUND_LIMIT"):
                agent.run_agent(c, self.local, ["task"], [], opts, report)
        self.assertEqual([r["visual"] for r in c.calls], [False, False, True])
        self.assertEqual([t["round"] for t in report["tools"]], [1, 1])
        self.assertFalse(report["tools"][1]["ok"])
        self.assertIsNone(report["timings"][0]["answer_s"])

    def test_budget_visible_only_on_latest_tool_result(self):
        read = packet(calls=[("read_file", {"path": "."})])
        for flags in ([], ["--hide-budget"]):
            c = agent.Client(agent.PUBLIC, "fixture", time.monotonic()+30, "enabled")
            opts = agent.parse_args(["--max-rounds", "3", *flags])
            with patch.object(c, "request", side_effect=[LIST, packet(), read, read, packet()]) as request:
                c.verify()
                with self.assertRaisesRegex(agent.Stop, "NO_EXPORT"):
                    agent.run_agent(c, self.local, ["task"], [], opts, {"tools": []})
                history = request.call_args.args[1]["messages"]
                receipts = [m["content"] for m in history if m["role"] == "tool"]
                self.assertEqual("剩余请求 1" in receipts[-1], not flags)
                self.assertNotIn("剩余请求", receipts[0])

    def test_patch_list_noop_and_invalid_brand_preserve_bytes(self):
        def ppt(*args):
            return self.local.ppt(list(args), 20)
        d = self.work/"deck"
        (self.work/"brief.yaml").write_text("slides: [{macro: cover_editorial, title: Review}]", encoding="utf8")
        self.assertTrue(ppt("compile","brief.yaml","-o","deck")["ok"])
        self.assertTrue(ppt("export","deck","-o","out.pptx")["ok"])
        def snapshot():
            return {p.relative_to(d):p.read_bytes() for p in d.rglob("*") if p.is_file()}
        initial = snapshot()
        self.assertIn("--brand-logo", ppt("patch","theme","--help")["help"])
        self.assertEqual(len(ppt("example")["brands"]), 7)
        item = ppt("patch","list","deck","--id","cover_title")
        self.assertEqual(item["elements"][0]["text"], "Review")
        self.assertEqual(ppt("patch","text","deck","--id","cover_title","--text","Review")["status"], "unchanged")
        self.assertFalse(ppt("patch","text","deck","--id","cover_title")["ok"])
        for flag in ("--brand","--theme"):
            self.assertFalse(ppt("patch","theme","deck",flag,"unknown_id")["ok"])
        self.assertEqual(snapshot(), initial)
        self.assertIn(self.work/"out.pptx", self.local.exports)
        receipt = ppt("patch","theme","deck","--brand","denza","--brand-logo")
        self.assertEqual(receipt["logo_pages"],[1])
        self.assertEqual(receipt["brandId"], "denza")
        self.assertNotIn(self.work/"out.pptx", self.local.exports)

    def test_content_only_followup_does_not_authorize_a_theme(self):
        opts = agent.parse_args(["--case", "E5"])
        report = {"tools": []}
        def export(*args):
            self.local.exports[self.work/"out.pptx"] = {"verified": True}
            return {"ok": True}
        steps = [LIST, packet(), packet(), packet(calls=[("ppt", {"args":["export","deck","-o","out.pptx"]})]), packet()]
        with patch.object(self.client, "request", side_effect=steps), patch.object(
                self.local, "invoke", side_effect=export):
            self.client.verify()
            with self.assertRaisesRegex(agent.Stop, "THEME_NOT_SELECTED"):
                agent.run_agent(self.client, self.local, agent.fixture("E5")[0], [], opts, report)
        self.assertEqual([r["verified_exports"] for r in report["turns"]], [0, 1])

    def test_explicit_theme_wait_is_reviewable_not_a_delivery(self):
        opts = agent.parse_args(["--case", "E5"])
        with patch.object(self.client, "request", side_effect=[LIST, packet(), packet(), packet()]):
            self.client.verify()
            result = agent.run_agent(self.client, self.local, agent.fixture("E5")[0], [], opts, {"tools":[]})
        self.assertEqual(result, "INTERACTION_REVIEW")

    def test_missing_patch_stays_failed_but_later_turn_is_measured(self):
        opts = agent.parse_args(["--case","E3","--then-e6"])
        report = {"tools":[]}
        self.local.exports[self.work/"output.pptx"] = {"clean": True}
        steps = [LIST, packet(), packet(), packet(calls=[("ppt",{"args":["patch","theme","--help"]})]),
                 packet(), packet(calls=[("ppt",{"args":["patch","theme","deck","--brand","demo"]}),
                                          ("ppt",{"args":["export","deck","-o","output.pptx"]})]), packet()]
        with patch.object(self.client, "request", side_effect=steps), patch.object(
                self.local, "invoke", return_value={"ok": True}):
            self.client.verify()
            with self.assertRaisesRegex(agent.Stop, "E6_PATCH_MISSING"):
                agent.run_agent(self.client, self.local, ["base","unavailable","independent"], [], opts, report)
        self.assertEqual(report["missing_patch_turns"], [2])
        self.assertEqual(len(report["turns"]), 3)

    def test_narrow_read_and_exact_edit_are_session_only(self):
        def call(name, **args):
            return self.local.invoke(name, args, 5)
        path = "稿件.yaml"
        initial = "title: " + "数据" * 1000 + "\nvalue: 1,200\n"
        call("write_file", path=path, content=initial)
        hit = call("read_file", path=path, query="1,200")
        self.assertEqual(hit["match"], initial.index("1,200"))
        self.assertLess(len(hit["content"]), 400)
        self.assertIsNone(call("read_file", path=path, query="1,200", offset=hit["match"]+1)["match"])
        for params in ({"old_text": ""}, {"old_text": "数据"}, {"old_text": "absent"},
                       {"old_text": "1,200", "append": True}, {"old_text": "1,200", "content": None}):
            with self.assertRaises(ValueError):
                call("write_file", path=path, **{"content": "x", **params})
            self.assertEqual((self.work/path).read_text(encoding="utf8"), initial)
        for bad in ("../file.yaml","inputs/file.yaml","references/sample.yaml"):
            with self.assertRaises(ValueError):
                call("write_file", path=bad, old_text="1,200", content="x")
        call("write_file", path=path, old_text="1,200", content='"1,200"')
        self.assertEqual((self.work/path).read_text(encoding="utf8"), initial.replace("1,200", '"1,200"'))
        call("write_file", path=path, content="slides: [}")
        with self.assertRaisesRegex(ValueError, "line 1, column"):
            self.local.ppt(["compile",path,"-o","deck"], 5)

    def test_unknown_tool_denied_without_execution_or_aborting_session(self):
        bad = packet(calls=[("not_a_real_tool", {"secret": "do_not_record"})])
        calls = [LIST, packet(), bad, packet(calls=[("read_file", {"path":"."})]), packet()]
        report = {"tools": []}
        with patch.object(self.client, "request", side_effect=calls), patch.object(
                self.local, "invoke", wraps=self.local.invoke) as invoke:
            self.client.verify()
            with self.assertRaisesRegex(agent.Stop, "NO_EXPORT"):
                agent.run_agent(self.client, self.local, ["task"], [], agent.parse_args([]), report)
            invoke.assert_called_once()
            self.assertEqual(invoke.call_args.args[0], "read_file")
        self.assertEqual(report["tools"][0]["failure"], "UNKNOWN_TOOL")
        for private in ("not_a_real_tool", "do_not_record"):
            self.assertNotIn(private, json.dumps(report))

    def test_failed_compile_can_retry_only_its_own_directory(self):
        brief = self.work/"brief.yaml"
        brief.write_text("slides: [{macro: cover_editorial, title: Demo}]", encoding="utf8")
        def compile_to(name):
            return self.local.ppt(["compile","brief.yaml","-o",name], 10)
        with patch("local_ppt_tools.subprocess.run", return_value=subprocess.CompletedProcess(
                [], 1, '{"ok":false,"error_type":"ValueError"}', "")):
            self.assertFalse(compile_to("mine")["ok"])
        for d in ("mine","other"):
            (self.work/d/"media").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "fresh"):
            compile_to("other")
        with self.assertRaisesRegex(ValueError, "independent"):
            compile_to("mine/subdir")
        self.assertTrue(compile_to("mine")["ok"])

    def test_output_limit_does_not_execute_partial_tool(self):
        truncated = packet(calls=[("write_file", {"path": "unfinished.yaml", "content":"x"})])
        truncated["choices"][0]["finish_reason"] = "length"
        with patch.object(self.client, "request", side_effect=[LIST, packet(), truncated]) as request:
            self.client.verify()
            with self.assertRaisesRegex(agent.Stop, "OUTPUT_TOKEN_LIMIT"):
                agent.run_agent(self.client, self.local, ["fixture"], [], agent.parse_args([]), {"tools":[]})
            body = request.call_args.args[1]
            self.assertIn(str(body["max_tokens"]), body["messages"][0]["content"])
        self.assertFalse((self.work / "unfinished.yaml").exists())

    def test_theme_catalogue_read_only(self):
        def read(path):
            return self.local.invoke("read_file", {"path": path}, 5)
        self.assertIn("themes_picker.png", read("assets/themes"))
        catalogue = read("assets/themes/themes.json")
        self.assertIn("cleanroom_optical_silver", catalogue["content"])
        with self.assertRaisesRegex(ValueError, "read_image"):
            read("assets/themes/themes_picker.png")
        for path in ("assets/themes/themes.json", "assets/themes/new.md", "assets/new.yaml"):
            with self.assertRaises(ValueError):
                self.local.path(path, write=True)
        for path in ("assets", "assets/curated_media", "assets/themes/../fonts", "assets/themes/other.md"):
            with self.assertRaises(ValueError):
                read(path)

    def test_verified_export_state_and_page_coverage(self):
        def ppt(*args):
            return self.local.ppt(list(args), 30)
        data = {"slides": [{"macro": "cover_editorial", "title": x} for x in ("First", "Second")]}
        (self.work / "brief.yaml").write_text(json.dumps(data), encoding="utf8")
        self.assertTrue(ppt("compile","brief.yaml","-o","deck")["ok"])
        for bad in ("../preview", "inputs/preview", "references/shots"):
            with self.assertRaises(ValueError):
                ppt("export","deck","-o","output.pptx","--verify",bad)
        self.assertTrue(ppt("check","deck")["ok"])
        receipt = ppt("export","deck","-o","output.pptx")
        self.assertFalse(receipt["verification"]["preview"])
        dest = self.work / "output.pptx"
        self.assertTrue(ppt("screenshot","deck","-o","shots","-p","1")["ok"])
        self.assertFalse(self.local.exports[dest]["preview"])
        self.assertTrue(ppt("screenshot","deck","-o","shots","-p","2")["ok"])
        self.assertTrue(all(self.local.exports[dest].values()))
        self.assertFalse(ppt("patch","text","deck","--id","absent","--text","Hi")["ok"])
        self.assertTrue(all(self.local.exports[dest].values()))
        self.assertTrue(ppt("patch","text","deck","--id","cover_title","--text","Edited")["ok"])
        self.assertNotIn(dest, self.local.exports)
        self.assertEqual(self.local.preview_pages[self.work/"deck"], {2})
        result = ppt("export","deck","-o","output.pptx","--verify","shots")
        self.assertTrue(all(result["verification"].values()))
        self.assertEqual(result["preview"]["rendered_pages"], [1])
        self.assertEqual(result["preview"]["reused_pages"], [2])

    def test_metric_anchors_allow_spacing_but_not_different_values_or_units(self):
        from eval_ooxml_audit import _has_anchor, _extract_plain_text
        sample = b"""<a:root xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
          <a:p><a:r><a:t>03</a:t></a:r></a:p>
          <a:p><a:r><a:t>98.6</a:t></a:r><a:r><a:t>%</a:t></a:r></a:p>
        </a:root>"""
        self.assertTrue(_has_anchor(_extract_plain_text(sample), "98.6%"))
        self.assertFalse(_has_anchor(_extract_plain_text(sample), "0398.6%"))
        self.assertTrue(_has_anchor("耗时 24 ms", "24ms"))
        self.assertTrue(_has_anchor("占比 72.1\u202f%", "72.1%"))
        self.assertTrue(_has_anchor("旧数据 1,200 ms", "1,200ms"))
        for text in ("124 ms", "1,024 ms", "1.24 ms", "24\nms", "24 min", "24 msec"):
            self.assertFalse(_has_anchor(text, "24ms"), text)

    def test_activity_after_export_includes_same_batch_but_excludes_followups(self):
        def event(cmd, n, turn=1, ok=True):
            return dict(command=cmd, round=n, turn=turn, ok=ok, verification={"clean":ok})
        events = [event("export", 1, ok=False), event("check", 2), event("export", 3),
                  event("audit", 3), event("compile", 5), event("export", 6, ok=False),
                  event("export", 7), event("patch", 9, 2), event("export", 10, 2)]
        self.assertIsNone(agent.post_export_activity(events[:2], 1))
        self.assertEqual(agent.post_export_activity(events, 1),
                         dict(round=3, later_tools=4, later_compiles=1, later_exports=1))
        self.assertEqual(agent.post_export_activity(events, 2)["later_tools"], 0)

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
        self.assertGreater(report["first_checked_export_s"], 0)
        self.assertEqual(report["tools"][-1]["options"], ["-o"])


if __name__ == "__main__":
    unittest.main()
