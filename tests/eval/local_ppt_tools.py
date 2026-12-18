"""Local, per-run file and PPT tools for the 1017 evaluator. No shell or model client."""
from __future__ import annotations

import json
import os
from pathlib import Path, PureWindowsPath
import re
import subprocess
import time
import sys

import yaml


def tool(name, desc, required, **props):
    def schema(kind):
        return ({"type": "array", "items": {"type": "string"}} if kind == "array"
                else {"type": kind})
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "additionalProperties": False,
                           "required": required, "properties": {k: schema(v) for k, v in props.items()}}}}


TOOLS = [
    tool("read_file", "读取会话文件或 references 下的资料。支持目录、文本、CSV、XLSX。offset 为字符偏移。query 可定位下一处原文并返回附近内容。PPTX 请用 ppt audit 或 convert。",
         ["path"], path="string", offset="integer", query="string"),
    tool("write_file", "在会话中写蓝图 YAML、JSON 或 brief.md。append=true 可以分段追加。改一处可传唯一原文 old_text 和替换片段 content，省去整篇重写。",
         ["path", "content"], path="string", content="string", append="boolean", old_text="string"),
    tool("ppt", '运行本地 ppt 命令。args 只传子命令和各参数，如 ["compile","brief.yaml","-o","deck"]。'
         '所有路径相对会话目录。compile/convert/screenshot/export 须给 -o，check 使用 --json。compile 返回标题与结论，加 --source 原件可同屏核对原文片段。export --verify shots 同时检查并生成预览，可加 --source 原文件核数。example 版式名列表 --theme 编号 --query 主体 --text 原文要点 --spec 字段列表 可合并，按需选参数。patch list deck -p 1,3 只读查多页对象，写操作限单页。'
         '可用 example,media,probe-media,style-dna,compile,convert,check,screenshot,patch,export,audit。',
         ["args"], args="array"),
    tool("read_image", "按需看构图墙、截图或 media 返回的 file 短路径。question 可说明想比较的构图，最多两次；不可用时离线兜底。", ["path"], path="string", question="string"),
    tool("text2img-drawer", "请求宿主生图。若不可用，使用本地素材或原生排版。", ["prompt"], prompt="string"),
]
FILES = {".txt", ".md", ".csv", ".json", ".yaml", ".yml", ".page", ".pptd", ".xlsx"}
NO_VALUE = {"--force", "--content-only", "--full", "--outline", "--json", "--no-sheet",
            "--refresh", "--update-sheet", "--brand-logo", "--no-brand-logo", "--keep-custom-fonts",
            "--recommend-deck", "--help", "--spec"}
VALUE = {"--query", "--tone", "--top", "--category", "--scenario", "--level", "-p", "--page",
         "--pairs", "--limit", "--id", "--text", "--bounds", "--font-size", "--fit", "--fit-pos",
         "--fill", "--theme", "--brand", "--rev", "--scale", "--verify"}
COMMANDS = {"example", "media", "probe-media", "style-dna", "compile", "convert",
            "check", "screenshot", "patch", "export", "audit"}


def relative(s):
    if (not isinstance(s, str) or not s or re.search(r'[\x00-\x1f:*?"<>|\\]', s)
            or PureWindowsPath(s).anchor or s.startswith("-")
            or any(p == ".." or p.rstrip(" .") != p or
                   re.fullmatch(r"(?i)(con|aux|nul|prn|lpt\d|com\d)(\..*)?", p)
                   for p in Path(s).parts)):
        raise ValueError("Use relative paths with / inside this session")
    return s


def validate_blueprint(path):
    # Validate indirect paths as well as CLI paths before invoking the real compiler.
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    except yaml.MarkedYAMLError as exc:
        mark = exc.problem_mark
        where = f"line {mark.line+1}, column {mark.column+1}" if mark else "unknown line"
        raise ValueError(f"YAML at {where}: {exc.problem}") from exc
    seen = set()

    def visit(v, key=""):
        if isinstance(v, (dict, list)):
            if id(v) in seen:
                raise ValueError("Expand YAML aliases in the blueprint")
            seen.add(id(v))
            for k, child in (v.items() if isinstance(v, dict) else enumerate(v)):
                visit(child, str(k))
            # Reject repeated containers as well as recursive aliases.
        elif isinstance(v, str):
            if key in {"slug", "pageType"} and re.search(r"[\\/:]", v):
                raise ValueError("Invalid slide name")
            if (key in {"src", "image", "cutout", "cover_image", "logo_path", "image_path"}
                    or re.match(r"^(?:[A-Za-z]:|[/\\]{2}|file:|https?:)", v.strip(), re.I)
                    or ".." in v.replace("\\", "/").split("/")):
                relative(v.strip())
    visit(data)


class LocalTools:
    def __init__(self, root, work):
        self.root, self.work = root.resolve(), work.resolve()
        self.decks = {}
        self.compile_targets = set()
        self.entries = {}
        self.exports = {}
        self.export_ready_at = None
        self.export_sources = {}
        self.preview_pages = {}
        self.checked_pages = {}

    def path(self, name, write=False):
        rel = Path(relative(name))
        prefix = rel.parts[0] if rel.parts else ""
        if prefix.lower() == "assets":
            # Only expose the shipped theme catalogue, never the whole asset tree.
            if write or rel.as_posix() not in {"assets/themes", "assets/themes/themes.json",
                                              "assets/themes/themes_picker.png", "assets/themes/design_gallery.jpg"}:
                raise ValueError("Only assets/themes is readable. Use ppt example for brands, themes and layouts, ppt media for assets.")
            base = self.root / "assets" / "themes"
        elif prefix.lower() in {"references", "skill.md"}:
            if write:
                raise ValueError("Read only")
            base = self.root / prefix
        else:
            base = self.work
        p = ((self.root if base != self.work else self.work) / rel).resolve()
        if not p.is_relative_to(base) or (write and (not rel.parts or prefix.lower() == "inputs")):
            raise ValueError("Outside writable area")
        return p

    def image_path(self, name):
        """Allow reading only catalogued images, without exposing the asset tree."""
        rel = relative(name).removeprefix("assets/curated_media/")
        if rel.startswith(("covers_16x9/", "chapters_16x9/", "cutouts_png/", "insets_4x3/")):
            base = self.root / "assets/curated_media"
            src = (base / rel).resolve()
            manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
            if src.is_relative_to(base) and any(it.get("file") == rel for it in manifest[rel.split("/")[0]]):
                return src
            raise ValueError("Use a file returned by media")
        return self.path(name)

    def invoke(self, name, params, remaining):
        if name in {"read_image", "text2img-drawer"}:
            return {"available": False, "message": "未接入宿主视觉或生图工具。请按离线兜底继续，不要声称已读图。"}
        if name == "read_file":
            p = self.path(params["path"])
            if p.is_dir():
                return sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir())[:300]
            if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                raise ValueError("Use read_image for images")
            if p.suffix.lower() not in FILES or p.stat().st_size > 5_000_000:
                raise ValueError("Unsupported or large input. For PPTX use ppt audit --outline.")
            if p.suffix.lower() == ".xlsx":
                from openpyxl import load_workbook
                wb = load_workbook(p, read_only=True, data_only=True, keep_links=False)
                try:
                    text = json.dumps({s.title: list(s.values) for s in wb}, default=str, ensure_ascii=False)
                finally:
                    wb.close()
            else:
                text = p.read_text(encoding="utf-8-sig")
            start = max(0, int(params.get("offset", 0)))
            query = params.get("query")
            if query:
                hit = text.find(query, start)
                if hit < 0:
                    return {"content": "", "match": None, "length": len(text)}
                lo = max(0, hit - 300)
                return {"content": text[lo:hit+len(query)+300], "offset": lo,
                        "match": hit, "length": len(text)}
            return {"content": text[start:start+12000], "length": len(text)}
        if name == "write_file":
            p = self.path(params["path"], True)
            if p.suffix.lower() not in {".yaml", ".yml", ".md", ".json"}:
                raise ValueError("Write a blueprint or brief only")
            if any(p.is_relative_to(d) for d in self.decks.keys() | self.compile_targets):
                raise ValueError("Use patch to edit a deck")
            content = params["content"]
            if not isinstance(content, str):
                raise ValueError("Expected text content")
            if "old_text" in params:
                old = params["old_text"]
                if not isinstance(old, str) or not old or params.get("append"):
                    raise ValueError("Provide a nonempty old_text without append")
                original = p.read_text(encoding="utf-8")
                if old not in original or original.find(old) != original.rfind(old):
                    raise ValueError("old_text must match exactly once. Locate it with read_file query.")
                content = original.replace(old, content, 1)
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("a" if params.get("append") else "w", encoding="utf-8") as f:
                f.write(content)
            return {"written": params["path"], "bytes": p.stat().st_size}
        if name != "ppt":
            raise ValueError("Unknown tool")
        return self.ppt(params["args"], remaining)

    def ppt(self, args, remaining):
        if not isinstance(args, list) or not args or not all(isinstance(s, str) for s in args):
            raise ValueError("args must be a string array")
        cmd, *rest = args
        if cmd not in COMMANDS:
            raise ValueError("Unknown ppt command")
        if rest != ["--help"] and cmd == "check" and "--json" not in rest:
            rest.append("--json")
        paths, out, i = [], None, 0
        while i < len(rest):
            s = rest[i]
            i += 1
            if s in NO_VALUE:
                continue
            if s in VALUE | {"-o", "--output", "--source", "--reference", "--deck"}:
                if i >= len(rest):
                    raise ValueError(f"Missing value for {s}")
                val = rest[i]
                i += 1
                if val.startswith("-"):
                    raise ValueError("Missing option value")
                if s in {"-o", "--output"}:
                    if out is not None:
                        raise ValueError("Duplicate output path")
                    out = self.path(val, True)
                elif s == "--verify":
                    if cmd != "export":
                        raise ValueError("Use --verify with export")
                    self.path(val, True)
                elif s == "--deck":
                    if cmd != "audit" or self.path(val) not in self.decks:
                        raise ValueError("Use audit --deck with a session deck")
                elif s in {"--source", "--reference"}:
                    self.path(val)
                elif s == "--scale" and not 0.25 <= float(val) <= 3:
                    raise ValueError("Invalid scale")
                continue
            paths.append(self.path(s))
        deck = None
        if cmd == "patch" and len(rest) == 2 and rest[1] == "--help" and rest[0] in {
                "list", "el", "text", "theme", "delete", "rollback"}:
            rest = ["--help"]
        if "--help" in rest and rest != ["--help"]:
            raise ValueError("Use help separately")
        if "--help" not in rest:
            if cmd in {"compile", "convert", "screenshot", "export"} and out is None:
                raise ValueError("Specify -o output")
            if cmd in {"compile", "convert"}:
                if any(out != d and (out.is_relative_to(d) or d.is_relative_to(out)) for d in self.decks.keys() | self.compile_targets):
                    raise ValueError("Use independent deck directories")
                if out in self.decks and cmd == "convert":
                    raise ValueError("Use a fresh directory")
                # A failed compile can leave copied media behind. Only the session
                # that claimed a fresh output may retry there. The CLI still checks
                # locks and refuses to overwrite a patched deck without --force.
                retry = cmd == "compile" and out in self.compile_targets
                if out not in self.decks and out.exists() and not retry:
                    raise ValueError("Use a fresh output directory")
                if cmd == "compile":
                    if not paths:
                        raise ValueError("Specify the blueprint file")
                    validate_blueprint(paths[0])
                    self.compile_targets.add(out)
            if cmd in {"check", "screenshot", "export", "patch"}:
                if len(paths) < (2 if cmd == "patch" else 1):
                    raise ValueError(f"Specify a deck. See ppt {cmd} --help")
                deck = paths[1 if cmd == "patch" else 0]
                deck = self.entries.get(deck, deck)
                if deck not in self.decks:
                    raise ValueError("Use a session deck from compile or convert")
            if cmd == "export" and out.suffix.lower() != ".pptx":
                raise ValueError("Use .pptx output")
        env = {k: v for k, v in os.environ.items()
               if not re.search("KEY|SECRET|TOKEN|PASSWORD|CREDENTIAL|AUTH", k, re.I)}
        proc = subprocess.run([sys.executable, "-X", "utf8", str(self.root/"scripts/byd_ppt.py"), cmd, *rest],
                              cwd=self.work, env=env, capture_output=True, encoding="utf-8", errors="replace",
                              timeout=min(120, remaining))
        if rest == ["--help"]:
            return {"ok": proc.returncode == 0, "help": (proc.stdout or proc.stderr)[:4000]}
        try:
            result = json.loads(proc.stdout)
        except ValueError:
            return {"ok": False, "detail": (proc.stderr or proc.stdout)[-2400:]}
        if cmd == "screenshot":
            result["ok"] = proc.returncode == 0 and bool(result.get("pages")) and not result.get("external_urls_blocked")
        if cmd in {"check", "export"} and "dom" in result:
            if any(issue.get("fixed") for issue in result.get("issues", [])):
                self._invalidate(deck)
            if result.get("error_count") or result["dom"]["status"] != "complete":
                self.checked_pages[deck] = set()
            elif not ({"-p", "--page"} & set(rest)):
                self.checked_pages[deck] = set(result["dom"]["checked"])
            self._sync(deck)
        if (cmd == "compile" and proc.returncode == 0 and result.get("ok")
                and result.get("same_deck_as_last_export") and not result.get("truncated_details")
                and out in self.decks and any(self.export_sources.get(p) == out and p.is_file()
                                              for p in self.exports)):
            return result  # Existing live export still corresponds to this exact deck.
        if cmd == "compile" and result.get("pptd"):
            self._invalidate(out)
            self.decks.pop(out, None)
        if proc.returncode == 0 and result.get("ok"):
            if cmd == "patch" and result.get("status") not in {"read_only", "unchanged"}:
                self._invalidate(deck, result.get("page") if rest[0] in {"text", "el"} else None)
            if cmd in {"compile", "convert"}:
                entry = (self.work / result["pptd"]).resolve()
                if entry.parent == out:
                    self.entries[entry] = out
                self.decks[out] = dict(checked=False, preview=False, clean=not (
                    result.get("missing_media") or result.get("truncated_details")))
            if cmd in {"screenshot", "export"}:
                preview = result if cmd == "screenshot" else result.get("preview", {})
                if preview.get("pages") and not preview.get("external_urls_blocked"):
                    pages = self.preview_pages.setdefault(deck, set())
                    pages.update(preview["rendered_pages"])
                    pages.update(preview["reused_pages"])
                self._sync(deck)
            if cmd == "export" and out.is_file():
                self.export_ready_at = time.monotonic()
                self.export_sources[out] = deck
                self.exports[out] = dict(self.decks[deck], images=not result.get("skipped_images"))
                result["verification"] = dict(self.exports[out])
        return result

    def _invalidate(self, deck, page=None):
        for path, source in self.export_sources.items():
            if source == deck:
                self.exports.pop(path, None)
        self.checked_pages[deck] = set()
        if page is None:
            self.preview_pages[deck] = set()
        else:
            self.preview_pages.setdefault(deck, set()).discard(page)
        if deck in self.decks:
            self._sync(deck)

    def _sync(self, deck):
        checked = self.checked_pages.get(deck, set())
        state = self.decks[deck]
        state.update(checked=bool(checked), preview=bool(checked) and checked <= self.preview_pages.get(deck, set()))
        for path, source in self.export_sources.items():
            if source == deck and path in self.exports:
                self.exports[path].update(state)
