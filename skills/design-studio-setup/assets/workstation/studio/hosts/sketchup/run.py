"""Build a restricted JSON model offline, or run an approved Ruby job in SketchUp."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parents[1] / "apps.json"
TIMEOUT = 115


def run(folder):
    exe = Path(json.loads(CONFIG.read_text(encoding="utf-8-sig"))["sketchup"])
    if not exe.is_absolute() or exe.name.lower() != "sketchup.exe" or not exe.is_file():
        raise FileNotFoundError(f"Missing absolute SketchUp.exe in {CONFIG}")
    exe = exe.resolve(strict=True)
    job = Path(folder).resolve(strict=True)
    manifest = job / "input.json"
    source = job / "input.rb"
    if manifest.exists():
        if source.exists() or manifest.resolve() != manifest or not manifest.is_file():
            raise ValueError("Provide exactly one regular input.json or input.rb")
        spec = importlib.util.spec_from_file_location("studio_sketchup_native", HERE / "native.py")
        native = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(native)
        return native.build(job, exe.parent / "SketchUpAPI.dll")
    if not job.is_dir() or not source.is_file() or source.resolve() != source:
        raise ValueError("Expected a regular input.rb in an existing job directory")
    if any(f.name != "input.rb" and f.suffix.lower() in (".skp", ".skb", ".png", ".rb") for f in job.iterdir()):
        raise FileExistsError("Use an unused job folder; existing model/script/preview detected")
    template = next((p for lang in ("zh-CN", "en-US") if (p := exe.parent /
        "resources" / lang / "Templates" / "Temp01b - Simple.skp").is_file()), None)
    if not template:
        res_dir = exe.parent / "resources"
        for pat in ("*/Templates/Temp01b - Simple.skp", "*/Templates/*Simple*.skp", "*/Templates/*.skp"):
            matches = sorted(res_dir.glob(pat))
            if matches:
                template = matches[0]
                break
    if not template:
        raise FileNotFoundError("Missing SketchUp template under resources/*/Templates/*.skp")
    token = uuid.uuid4().hex
    seed = job / ("_seed-" + token + ".skp")
    boot = job / "_startup.rb"
    receipt = job / "_receipt.json"
    if receipt.exists():
        raise FileExistsError(receipt)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    with seed.open("xb") as dst, template.open("rb") as src:
        shutil.copyfileobj(src, dst)
    # Only the unique seed copy in this folder may be modified by the job.
    with boot.open("x", encoding="utf-8", newline="\n") as out:
        out.write((HERE / "startup.rb").read_text(encoding="utf-8")
                  .replace("__SEED__", seed.name)
                  .replace("__DIGEST__", digest)
                  .replace("__DEADLINE__", str(int(time.time()) + TIMEOUT - 2)))
    proc = subprocess.Popen([str(exe), str(seed), "-RubyStartup", str(boot)],
                            cwd=str(exe.parent), stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.monotonic() + TIMEOUT
    while time.monotonic() < end:
        if receipt.is_file():
            result = json.loads(receipt.read_text(encoding="utf-8"))
            if result.get("pid") != proc.pid or result.get("seed") != seed.name:
                raise RuntimeError("Unexpected SketchUp job identity")
            result["outputs"] = [f.name for f in job.iterdir() if f.is_file()
                                 and not f.name.startswith("_") and f != source]
            return result
        if proc.poll() is not None:
            raise RuntimeError(f"SketchUp exited ({proc.returncode}) without a job receipt")
        time.sleep(0.35)
    return {"ok": False, "pid": proc.pid, "error": "SketchUp timeout: check license, startup dialogs and _receipt.json. Do not resubmit into this folder."}


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("Usage: py -3.12 run.py <jobDir>")
        result = run(sys.argv[1])
    except Exception as exc:
        result = {"ok": False, "error": str(exc)}
    print(json.dumps(result, ensure_ascii=True), flush=True)
    sys.exit(0 if result.get("ok") else 1)
