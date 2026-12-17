"""Local, per-run file and PPT tools for the 1017 evaluator. No shell or model client."""
from __future__ import annotations

import json
import os
from pathlib import Path, PureWindowsPath
import re
import subprocess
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
    tool("read_file", "读取会话文件或 references 下的资料。支持目录、文本、CSV、XLSX。offset 为字符偏移。PPTX 请用 ppt audit 或 convert。",
         ["path"], path="string", offset="integer"),
    tool("write_file", "在会话中写蓝图 YAML、JSON 或 brief.md。append=true 可以分段追加。覆盖时传完整内容。",
         ["path", "content"], path="string", content="string", append="boolean"),
    tool("ppt", '运行本地 ppt 命令。args 只传子命令和各参数，如 ["compile","brief.yaml","-o","deck"]。'
         '所有路径相对会话目录。compile/convert/screenshot/export 须给 -o，check 使用 --json。'
         '可用 example,media,probe-media,style-dna,compile,convert,check,screenshot,patch,export,audit。',
         ["args"], args="array"),
    tool("read_image", "按需查看本地截图或素材，优先联系表，最多两次；不可用时离线兜底。", ["path"], path="string", question="string"),
    tool("text2img-drawer", "请求宿主生图。若不可用，使用本地素材或原生排版。", ["prompt"], prompt="string"),
]
FILES = {".txt", ".md", ".csv", ".json", ".yaml", ".yml", ".page", ".pptd", ".xlsx"}
NO_VALUE = {"--force", "--content-only", "--full", "--outline", "--json", "--no-sheet",
            "--refresh", "--update-sheet", "--brand-logo", "--no-brand-logo", "--keep-custom-fonts",
            "--recommend-deck", "--help"}
VALUE = {"--query", "--tone", "--top", "--category", "--scenario", "--level", "-p", "--page",
         "--pairs", "--limit", "--id", "--text", "--bounds", "--font-size", "--fit", "--fit-pos",
         "--fill", "--theme", "--brand", "--rev", "--scale"}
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
    data = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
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
        self.exports = {}
        self.export_sources = {}

    def path(self, name, write=False):
        rel = Path(relative(name))
        prefix = rel.parts[0] if rel.parts else ""
        if prefix.lower() in {"references", "skill.md"}:
            if write:
                raise ValueError("Read only")
            base = self.root / prefix
        else:
            base = self.work
        p = ((self.root if base != self.work else self.work) / rel).resolve()
        if not p.is_relative_to(base) or (write and (not rel.parts or prefix.lower() == "inputs")):
            raise ValueError("Outside writable area")
        return p

    def invoke(self, name, params, remaining):
        if name in {"read_image", "text2img-drawer"}:
            return {"available": False, "message": "未接入宿主视觉或生图工具。请按离线兜底继续，不要声称已读图。"}
        if name == "read_file":
            p = self.path(params["path"])
            if p.is_dir():
                return sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir())[:300]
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
            return {"content": text[start:start+12000], "length": len(text)}
        if name == "write_file":
            p = self.path(params["path"], True)
            if p.suffix.lower() not in {".yaml", ".yml", ".md", ".json"}:
                raise ValueError("Write a blueprint or brief only")
            if any(p.is_relative_to(d) for d in self.decks):
                raise ValueError("Use patch to edit a deck")
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("a" if params.get("append") else "w", encoding="utf-8") as f:
                f.write(params["content"])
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
            if s in VALUE | {"-o", "--output", "--source", "--reference"}:
                val = rest[i]
                i += 1
                if val.startswith("-"):
                    raise ValueError("Missing option value")
                if s in {"-o", "--output"}:
                    if out is not None:
                        raise ValueError("Duplicate output path")
                    out = self.path(val, True)
                elif s in {"--source", "--reference"}:
                    self.path(val)
                elif s == "--scale" and not 0.25 <= float(val) <= 3:
                    raise ValueError("Invalid scale")
                continue
            paths.append(self.path(s))
        deck = None
        if "--help" in rest and rest != ["--help"]:
            raise ValueError("Use help separately")
        if "--help" not in rest:
            if cmd in {"compile", "convert", "screenshot", "export"} and out is None:
                raise ValueError("Specify -o output")
            if cmd in {"compile", "convert"}:
                if any(out != d and (out.is_relative_to(d) or d.is_relative_to(out)) for d in self.decks):
                    raise ValueError("Use independent deck directories")
                if out in self.decks and cmd == "convert":
                    raise ValueError("Use a fresh directory")
                if out not in self.decks and out.exists():
                    raise ValueError("Use a fresh output directory")
                if cmd == "compile":
                    validate_blueprint(paths[0])
            if cmd in {"check", "screenshot", "export", "patch"}:
                deck = paths[1 if cmd == "patch" else 0]
                if deck.name == "deck.pptd":
                    deck = deck.parent
                if deck not in self.decks:
                    raise ValueError("Use a session deck from compile or convert")
                if cmd in {"patch", "check"}:
                    self.decks[deck]["checked"] = False
                if cmd in {"patch", "screenshot"}:
                    self.decks[deck]["preview"] = False
            if cmd == "export" and out.suffix.lower() != ".pptx":
                raise ValueError("Use .pptx output")
        env = {k: v for k, v in os.environ.items()
               if not re.search("KEY|SECRET|TOKEN|PASSWORD|CREDENTIAL|AUTH", k, re.I)}
        proc = subprocess.run([sys.executable, "-X", "utf8", str(self.root/"scripts/byd_ppt.py"), cmd, *rest],
                              cwd=self.work, env=env, capture_output=True, encoding="utf-8", errors="replace",
                              timeout=min(120, remaining))
        try:
            result = json.loads(proc.stdout)
        except ValueError:
            return {"ok": False, "detail": (proc.stderr or proc.stdout)[-2400:]}
        if cmd == "screenshot":
            result["ok"] = proc.returncode == 0 and bool(result.get("pages")) and not result.get("external_urls_blocked")
        if proc.returncode == 0 and result.get("ok"):
            if cmd in {"patch", "compile"}:
                changed = deck if cmd == "patch" else out
                for path, source in self.export_sources.items():
                    if source == changed:
                        self.exports.pop(path, None)
            if cmd in {"compile", "convert"}:
                self.decks[out] = dict(checked=False, preview=False, clean=not (
                    result.get("missing_media") or result.get("truncated_details")))
            elif cmd == "check" and not ({"-p", "--page"} & set(rest)):
                self.decks[deck]["checked"] = (not result.get("error_count")
                                                and result.get("dom", {}).get("status") == "complete")
            elif cmd == "screenshot":
                self.decks[deck]["preview"] = bool(result.get("pages"))
            elif cmd == "export" and out.is_file():
                self.export_sources[out] = deck
                self.exports[out] = dict(self.decks[deck], images=not result.get("skipped_images"))
        return result
