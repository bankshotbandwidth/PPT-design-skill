"""Test-only adapter for single-agent V5 trials. Does not modify the DeerFlow graph."""
import argparse
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import tempfile

import run_1017 as base
import run_deerflow as harness
from local_ppt_tools import FILES

ROOT = Path(__file__).resolve().parents[2]
FILES.add(".js")
base.COMMANDS.add("v5")
harness.TOOLS["write_file"]["description"] = "写本次任务所需的 .json、单页 .js 或 .md。可用 append 追加，或以 old_text 唯一匹配替换一段。"
harness.TOOLS["ppt"]["description"] = ('本机离线 PPT 工具。args 为字符串数组，如 ["v5","doctor"]、'
    '["v5","build","deck.json","-o","汇报.pptx","--verify","shots"]。支持 media、example、audit。'
    '使用会话相对路径，按 SKILL.md 交付。')


class Trial(base.LocalTools):
    scenario = "phase1"

    def invoke(self, name, params, remaining):
        if name == "write_file" and params["path"].endswith(".js"):
            out = self.path(params["path"], True)
            if out.parent != self.work or not re.fullmatch(r"[A-Za-z0-9_-]{1,60}\.js",out.name):
                raise ValueError("Write one slide-XX.js file at the session root")
            data = params["content"]
            if "old_text" in params or params.get("append"):
                old = out.read_text(encoding="utf8")
                if params.get("append"):
                    data = old + data
                elif not params["old_text"] or old.count(params["old_text"])!=1:
                    raise ValueError("Match old_text exactly once")
                else:
                    data = old.replace(params["old_text"],data)
            if len(data.encode())>100000:
                raise ValueError("Slide exceeds size limit")
            out.write_text(data,encoding="utf8")
            return {"written": out.name, "bytes":out.stat().st_size}
        return super().invoke(name, params, remaining)

    def ppt(self,args,remaining):
        if not isinstance(args,list) or not args or not all(isinstance(a,str) for a in args):
            raise ValueError("Pass a string array")
        if args[0]!="v5":
            if args[0] not in {"media","example","audit","probe-media"}:
                raise ValueError("Only V5 export is allowed in this trial")
            return super().ppt(args,remaining)
        if args!=["v5","doctor"]:
            if (len(args)!=7 or args[1]!="build" or args[3]!="-o" or args[5]!="--verify"
                or self.path(args[2]).parent!=self.work or self.path(args[4],True).parent!=self.work
                or self.path(args[6],True).parent!=self.work or args[6] in {"inputs","references","assets"}):
                raise ValueError("Expected v5 build deck.json -o 汇报.pptx --verify shots in session root")
        env={k:os.environ[k] for k in ("LANG","PATH","NODE_PATH","TMPDIR","HOME","FONTCONFIG_FILE") if k in os.environ}
        proc=subprocess.run([sys.executable, str(self.root/"scripts/byd_ppt.py"),*args],cwd=self.work,
                            env=env,capture_output=True,text=True,timeout=min(remaining,115))
        result=json.loads(proc.stdout)
        if not proc.returncode and result.get("pptx"):
            out=self.path(result["pptx"])
            from pptx import Presentation
            slides=Presentation(out).slides
            self.exports[out]=dict(opened=bool(slides),pages=len(slides)==3,
                preview=len(result["preview"])==len(slides),native_chart=any(s.has_chart for s in slides[2].shapes) if len(slides)==3 else False,
                gradient=any(e.get("side") and e.get("page")==result["pages"][0]["id"] for e in result["effects"]),
                digest=hashlib.sha256(out.read_bytes()).hexdigest()==result["output_digest"])
            if self.scenario!="phase1":
                from zipfile import ZipFile
                from lxml import etree as ET
                gradient = []
                with ZipFile(out) as archive:
                    for i in (1,2):
                        root = ET.fromstring(archive.read(f"ppt/slides/slide{i}.xml"))
                        gradient.append(root.find(".//{*}gradFill") is not None and
                                        root.find(".//{*}pic") is not None and root.find(".//{*}t") is not None)
                backgrounds = [e for e in result["effects"] if e.get("side")]
                self.exports[out].update(cover_and_section=all(gradient),
                    different_backdrops=len({e["asset"] for e in backgrounds[:2]})==2,
                    clear=len(backgrounds)>=2 and all(e.get("basis")=="reviewed" and
                        not e["subjectHits"] and not e["beyondMask"] for e in backgrounds[:2])
                        and not result["warnings"])
            self.export_ready_at=time.monotonic()
            shutil.copyfile(out,self.work.parent/f"export-{time.monotonic_ns()}.pptx")
        with (self.work.parent/"v5-tools.jsonl").open("a",encoding="utf8") as stream:
            stream.write(json.dumps({"action":args[1],"result":result},ensure_ascii=False)+"\n")
        return result


def run(client,local,turns,files,opts,report):
    report.update(method="v5-"+local.scenario,subagent_enabled=False,
        prompt_sha=hashlib.sha256(turns[0].encode()).hexdigest(),
        input_sha=hashlib.sha256((local.work/files[0]).read_bytes()).hexdigest())
    (local.work.parent/'trial-request.txt').write_text(turns[0],encoding="utf8")
    return harness.run_agent(client,local,turns,files,opts,report)


if __name__=="__main__":
    logging.disable(logging.CRITICAL)
    cases = ROOT/"tests/eval/cases"
    study = json.loads((cases/"v5-composition.json").read_text(encoding="utf8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=["phase1",*study["cases"]],default="phase1")
    Trial.scenario = parser.parse_args().scenario
    if Trial.scenario=="phase1":
        case = json.loads((cases/"v5-phase1.json").read_text(encoding="utf8"))
    else:
        case = dict(request=study["request"], **study["cases"][Trial.scenario])
    endpoint=base.default_base()
    if not base.bailian(endpoint) or base.TARGET!="deepseek-v4.1-flash-1017":
        raise SystemExit("Use the approved Bailian endpoint and the pinned model")
    (ROOT/"workspace").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"workspace") as folder:
        source = Path(folder)/(case.get("title","经营复盘")+".md")
        source.write_bytes(case["source"].encode("utf8"))
        raise SystemExit(base.main(["--input",str(source),"--prompt",case["request"],
                        "--skill-root",str(ROOT),"--max-rounds","45","--seconds","900"],
                        driver=run,local_factory=Trial))
