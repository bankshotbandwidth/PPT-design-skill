"""V5 phase one: an opt-in local macOS adapter. Fail closed on all other hosts."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ENGINE = Path(__file__).with_name("compile.cjs")
PPTXGEN = "873d182a8e2e1c0b5e522ef146117936b96b9b2024667bd4c1de59e2b031d27a"
DEPENDENCIES = ("pptxgenjs", "jszip", "readable-stream", "process-nextick-args",
                "isarray", "safe-buffer", "core-util-is", "inherits", "util-deprecate",
                "setimmediate", "pako", "string_decoder", "immediate", "lie")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def dependencies():
    if sys.platform != "darwin" or not Path("/usr/bin/sandbox-exec").is_file():
        raise ValueError("V5_DISABLED: no approved host sandbox adapter. Use V4.10.")
    executable, modules = shutil.which("node"), os.environ.get("NODE_PATH", "")
    if not executable or not Path(modules).is_absolute() or os.pathsep in modules:
        raise ValueError("V5_DISABLED: supply a single trusted offline NODE_PATH")
    runtime, base = Path(executable).resolve(strict=True), Path(modules).resolve(strict=True)
    dist = base / "pptxgenjs/dist/pptxgen.cjs.js"
    if dist.resolve() != dist or not dist.is_file() or digest(dist) != PPTXGEN:
        raise ValueError("V5_DISABLED: unverified offline PptxGenJS build")
    return runtime, base


def execute(folder):
    """Only the job snapshot and registered runtime libraries are visible to Node."""
    import resource
    node, packages = dependencies()
    runner = folder / "compile.cjs"
    shutil.copyfile(ENGINE, runner)
    output = folder / "out"
    output.mkdir()
    quote = lambda p: json.dumps(str(p), ensure_ascii=False)
    allow = " ".join(f"(subpath {quote(packages / n)})" for n in DEPENDENCIES)
    policy = f"""(version 1)
    (deny default) (import "system.sb")
    (allow file-map-executable sysctl-read file-read-metadata process-info-pidinfo)
    (allow process-exec (literal {quote(node)}))
    (allow file-read* (literal {quote(node)}) (subpath {quote(folder)}) {allow}
      (subpath "/usr/lib") (subpath "/System/Library") (subpath "/usr/share")
      (literal "/dev/urandom") (literal "/dev/null") (literal "/dev/random"))
    (allow file-write* (subpath {quote(output)}) (literal "/dev/null"))"""
    flags = [str(node), "--permission", "--no-addons", "--disable-proto=throw",
             f"--allow-fs-read={folder}", f"--allow-fs-read={packages}",
             f"--allow-fs-write={output}", "--max-old-space-size=320", str(runner)]

    def limits():
        resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024**2, 32 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CPU, (15, 18))

    result = subprocess.run(["/usr/bin/sandbox-exec", "-p", policy, *flags], cwd=folder,
                            env={"NODE_PATH": str(packages), "LANG": "en_US.UTF-8"},
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=25,
                            preexec_fn=limits)
    if result.returncode:
        message = result.stderr.decode("utf8", "replace").replace(str(folder), ".")
        raise ValueError("V5 isolated build stopped: " + (message[:650] or str(result.returncode)))
    files = list(output.iterdir())
    if (len(files) != 2 or {f.name for f in files} != {"base.pptx", "effects.json"} or
            any(f.is_symlink() or not f.is_file() or f.stat().st_nlink != 1 for f in files)
            or (output / "effects.json").stat().st_size > 100000):
        raise ValueError("Unexpected sandbox output")
    return output
