"""Run the 15 public/synthetic DeerFlow scenarios. Each task gets its own process."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import getpass
import json
import logging
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import run_1017 as base
import run_deerflow

CASES = ("J", "E3", "E2", "E5", "L", "E4", "E7", "E10", "E8", "E9", "E1", "T", "W", "X", "Y")
# Additional layout probes do not change the denominator of the frozen 15 cases.
LAYOUT_CASES = {
    "A": "用文档和图片制作一次技术分享，选2号主题。目录七项中英双语，按概览、采集、处理、服务、界面、案例、总结组织；"
         "其中一页左边列四条设计原则，右边展示采集、传输、处理、服务、展示五层。保留所有图片，必要时拆页。直接生成。",
    "B": "按参考 PPT 的视觉风格和两份文档制作项目汇报。附件图片作为独立的技术示意附录，保留全部原图，"
         "图内有标题的不要重复。含一页带副标题的分组总览和一页架构大图，细节需要看清。直接生成。",
}
# E6 continues E3. T is a separate control with an actual picture to edit.
CORE = ("E10", "E2", "E3", "E1", "E4", "E7", "E9", "E8", "T", "E5")
PROMPTS = json.loads(Path(__file__).with_name("deerflow_prompts.json").read_text(encoding="utf-8"))


def arguments(label):
    if label in LAYOUT_CASES:
        source, = base.CASES.glob("E2_*")
        reference, = base.CASES.glob("E7_*")
        files = ([source / "source_doc.md"] if label == "A" else
                 [*sorted(reference.glob("doc*.md")), *sorted(reference.glob("*.pptx"))])
        files.extend(sorted((source / "images").glob("*.png")))
        return ["--prompt", LAYOUT_CASES[label], *[part for f in files for part in ("--input", str(f))]]
    if label in PROMPTS:
        args = ["--prompt", PROMPTS[label]]
        if label == "T":
            image, = base.CASES.glob("E2_*/images/01_arch_overview.png")
            args.extend(["--input", str(image)])
        return args
    return ["--case", "E5" if label == "W" else label] + (["--then-e6"] if label == "E3" else [])


def followups(label, core=False):
    if core and label == "E1":
        return ["选 2 号主题，按已有材料制作。"]
    if label == "T":
        return ["只把第 3 页主标题改为“按需查询缩小上下文占用”，其他页不要动。", *base.fixture("E6")[0][1:]]
    if label == "W" or (core and label == "E5"):
        return ["选 4 号主题，未提供的明细可以留空，按已给事实直接制作。"]
    return []


class SnapshotTools(base.LocalTools):
    """Preserve each successful export locally, even if the next edit overwrites it."""
    sequence = 0

    def invoke(self, name, params, remaining):
        value = super().invoke(name, params, remaining)
        if (name == "ppt" and params["args"][:1] == ["export"]
                and value.get("ok") and value.get("pptx")):
            path = (self.work / value["pptx"]).resolve()
            if path in self.exports:
                self.sequence += 1
                shutil.copyfile(path, self.work.parent / f"export-{self.sequence}.pptx")
        return value


def usage_metrics(report):
    """Count repeated resolved items within a session, independent of CLI batching."""
    summaries = [c for c in report.get("calls", []) if c.get("summary")]
    examples = [t for t in report["tools"] if t.get("command") == "example"]
    metrics = dict(summaries=len(summaries),
                   summary_seconds=round(sum(c["seconds"] for c in summaries), 3),
                   example_calls=len(examples), example_chars=sum(t.get("response_chars", 0) for t in examples))
    for key in ("prompt_tokens", "completion_tokens"):
        metrics[key] = report.get(key)
        metrics["summary_" + key] = sum(c[key] for c in summaries) if all(c.get(key) is not None for c in summaries) else None
    for key, field in (("theme", "theme_number"), ("field", "field_ids"), ("sample", "example_ids")):
        items = [item for t in examples if field in t for item in
                 (t[field] if isinstance(t[field], list) else [t[field]])]
        metrics[key + "_items"] = len(items)
        metrics[key + "_repeats"] = len(items) - len(set(items))
    return metrics


def worker(label, summary_tokens=0, core=False):
    logging.disable(logging.CRITICAL)

    def driver(client, local, turns, files, options, report):
        report["scenario"] = label
        if label == "T":
            options.then_e6 = report["then_e6"] = True
        return run_deerflow.run_agent(client, local, turns + followups(label, core), files, options, report)

    return base.main(arguments(label) + ["--max-rounds", "65", "--seconds", "480", "--summary-tokens", str(summary_tokens)],
                     driver=driver, local_factory=SnapshotTools)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true", help="List scenarios offline")
    mode.add_argument("--run", nargs="+", choices=(*CASES, *LAYOUT_CASES, "all", "core"), help="Live requests to configured model")
    mode.add_argument("--worker", choices=(*CASES, *LAYOUT_CASES), help=argparse.SUPPRESS)
    parser.add_argument("--core-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--jobs", type=int, default=1, choices=range(1, 6))
    parser.add_argument("--summary-tokens", type=int, default=0, help="Native DeerFlow trigger, 0 disables")
    args = parser.parse_args()
    if args.summary_tokens < 0:
        parser.error("summary-tokens cannot be negative")
    if args.list:
        print(" ".join(CASES))
        return 0
    if args.worker:
        return worker(args.worker, args.summary_tokens, args.core_worker)
    core = args.run == ["core"]
    labels = CORE if core else CASES if args.run == ["all"] else args.run
    if {"all", "core"}.intersection(labels) or len(labels) != len(set(labels)):
        parser.error("Use --run core, --run all or a list of distinct scenario IDs")
    url = base.default_base()
    key_name = base.endpoint(url)
    key = os.getenv(key_name)
    if not key and sys.stdin.isatty():
        key = getpass.getpass(key_name + ": ")
    if not key:
        raise base.Stop("MISSING_" + key_name)
    home = base.ROOT / "workspace" / "ds1017"
    home.mkdir(parents=True, exist_ok=True)
    batch = Path(tempfile.mkdtemp(prefix="suite-", dir=home))
    print("Suite:", batch, flush=True)

    def run(label):
        log = batch / (label + ".log")
        with log.open("wb") as out:
            result = subprocess.run([sys.executable, "-X", "utf8", __file__, "--worker", label,
                                     "--summary-tokens", str(args.summary_tokens), *(["--core-worker"] if core else [])],
                                    env={**os.environ, key_name: key, "DS1017_BASE_URL": url},
                                    stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
        run_path = next((Path(line[5:]) for line in log.read_text(encoding="utf-8", errors="replace").splitlines()
                         if line.startswith("Run: ")), None)
        entry = {"scenario": label, "exit": result.returncode, "status": "NO_REPORT"}
        if run_path and run_path.parent == home and (run_path/"report.json").is_file():
            report = json.loads((run_path/"report.json").read_text(encoding="utf-8"))
            entry.update(usage_metrics(report))
            entry.update(run=run_path.name, status=report["status"], requests=report.get("attempts"),
                         first_checked_export_s=report.get("first_checked_export_s"))
        print(label, entry["status"], flush=True)
        return entry

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        entries = list(pool.map(run, labels))
    (batch/"index.json").write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return max(abs(e["exit"]) or int(e["status"] == "NO_REPORT") for e in entries)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except base.Stop as exc:
        raise SystemExit(str(exc)) from None
