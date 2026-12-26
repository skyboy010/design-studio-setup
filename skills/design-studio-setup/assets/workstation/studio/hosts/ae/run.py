"""Windows AE 2024 batch runner, standard library. Only use reviewed, trusted JSX."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import winreg
import tempfile


def executable():
    apps = Path(__file__).resolve().parents[2] / "apps.json"
    if apps.is_file():
        path = Path(json.loads(apps.read_text(encoding="utf-8-sig"))["ae"])
        if path.is_file() and path.name.lower() == "afterfx.exe":
            return path
        raise ValueError(f"Invalid AfterFX.exe in {apps}")
    base_key = r"SOFTWARE\Adobe\After Effects"
    candidates = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                sub = winreg.EnumKey(root, i)
                try:
                    ver = tuple(int(p) for p in sub.split(".") if p.isdigit())
                except ValueError:
                    ver = (0,)
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"{base_key}\{sub}", 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as reg:
                    try:
                        val = winreg.QueryValueEx(reg, "InstallPath")[0]
                    except OSError:
                        continue
                p = Path(str(val).strip('"')) / "AfterFX.exe"
                if p.is_file():
                    candidates.append((ver, p))
    except OSError:
        pass
    if candidates:
        candidates.sort(key=lambda item: item[0], reverse=True)
        return candidates[0][1]
    raise FileNotFoundError("After Effects not found in registry")


# Native save is the commit point. No network access, no preferences changes,
# no dependency on file-system IPC. An error log is optional, only when allowed.
WRAPPER = r"""
(function (STUDIO_DIR) {
    var projectFile = new File(STUDIO_DIR + "/project.aep");
    var started = false;
    var canReport = false;
    try {
        try {
            canReport = app.preferences.getPrefAsLong("Main Pref Section", "Pref_SCRIPTING_FILE_NETWORK_SECURITY") === 1;
        } catch (unused) {}
        var majorVer = parseInt(app.version, 10);
        if (!(majorVer >= 22)) throw new Error("Expected AE 2022+ (22.x+); got " + app.version);
        if (!app.project || app.project.file || app.project.numItems || app.project.dirty)
            throw new Error("Refusing to change an existing project. Start with a clean blank project.");
        if (projectFile.exists) throw new Error("Refusing to overwrite project.aep");
        app.beginUndoGroup("Studio / native batch");
        started = true;
        var STUDIO_VERIFY_ORBIT = false;
        (function () {
__REVIEWED_CODE__
        }());
        app.endUndoGroup();
        started = false;
        if (app.project.numItems < 1) throw new Error("No project items were created");
        if (app.project.file || projectFile.exists)
            throw new Error("Leave project saving to the runner; project.aep must not exist yet.");
        app.project.save(projectFile);
        if (typeof STUDIO_VERIFY_ORBIT !== "undefined" && STUDIO_VERIFY_ORBIT === true) {
            if (!app.project.file || app.project.file.fsName !== projectFile.fsName || app.project.dirty)
                throw new Error("Refusing to close a modified project.");
            app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES);
            app.open(projectFile);
            var main = app.project.item(1);
            if (!(main instanceof CompItem) || main.numLayers < 10 || main.frameRate !== 25 || main.duration !== 4)
                throw new Error("Reopened composition mismatch");
            main.saveFrameToPng(1.2, new File(STUDIO_DIR + "/reopened.png"));
            if (canReport) {
                var info=new File(STUDIO_DIR+"/composition.txt");
                if (!info.exists && info.open("w")){
                    info.writeln("AE "+app.version+" / "+main.name+" / "+main.numLayers+" layers / "+main.frameRate+" fps / "+main.duration+" s");
                    info.close();
                }
            }
        }
    } catch (err) {
        if (started) try { app.endUndoGroup(); } catch (unused) {}
        if (canReport) {
            var f = new File(STUDIO_DIR + "/ae_error.txt");
            f.encoding = "UTF-8";
            if (!f.exists && f.open("w")) {
                f.write("AE " + app.version + " line " + err.line + ": " + err.toString());
                f.close();
            }
        }
    }
})(__JOB_DIRECTORY__);
"""


def guard_idle():
    # -r can be routed to another instance. Never submit while one may be busy.
    command = str(Path(os.environ["SystemRoot"]) / "System32" / "tasklist.exe")
    listing = subprocess.run([command, "/FI", "IMAGENAME eq AfterFX.exe", "/FO", "CSV", "/NH"],
                             stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=10,
                             creationflags=subprocess.CREATE_NO_WINDOW)
    if b'"afterfx.exe"' in listing.stdout.lower():
        raise RuntimeError("AfterFX.exe is already running. Check the pending job or save and close it yourself. No new request sent.")

def run(job, verify_only=False):
    base = (Path(__file__).resolve().parents[3] / "work" / "ae").resolve()
    job = job.resolve(strict=True)
    if job.parent != base:
        raise ValueError(f"Use a dedicated job folder directly under {base}")
    source = job / "input.jsx"
    if not source.is_file() or source.is_symlink() or source.resolve().parent != job:
        raise ValueError("Missing or redirected input.jsx")
    wrapper = job / "studio_ae.jsx"
    project = job / "project.aep"
    error = job / "ae_error.txt"
    if verify_only:
        if not wrapper.is_file():
            raise ValueError("Not an existing studio AE job")
        return wait_output(job, 3, "previous")
    if any(path.exists() for path in [project, error, wrapper, job / "preview.png"]):
        raise FileExistsError("Repeated or occupied job directory; create a new job. Do not resubmit a pending job.")
    jsx = source.read_text(encoding="utf-8-sig")
    if not jsx.strip():
        raise ValueError("Empty input.jsx")
    body = WRAPPER.replace("__JOB_DIRECTORY__", json.dumps(job.as_posix())).replace("__REVIEWED_CODE__", jsx)
    guard_idle()
    exe = executable()
    timeout = max(30, min(3600, int(os.environ.get("STUDIO_AE_TIMEOUT", "180"))))
    with wrapper.open("x", encoding="utf-8-sig") as f:
        f.write(body)
    # The Windows console launcher and a short local JSX path avoid long/Unicode argument handling issues.
    launcher=exe.with_suffix(".com")
    if not launcher.is_file():launcher=exe
    stage=Path(tempfile.mkdtemp(prefix="studio-ae-"))/"job.jsx"
    stage.write_bytes(wrapper.read_bytes())
    with (job/"afterfx.log").open("xb") as log:
        proc=subprocess.Popen([str(launcher),"-r",str(stage)],cwd=exe.parent,
                              stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
        try:
            result=wait_output(job,timeout,proc.pid)
            if "STUDIO_VERIFY_ORBIT = true;" in jsx:
                limit=time.monotonic()+45
                proof=job/"reopened.png"
                while time.monotonic()<limit:
                    record=job/"composition.txt"
                    if record.is_file() and record.stat().st_size:
                        line=record.read_text("utf-8-sig", errors="replace").strip()
                        if "ORBIT" in line and "14 layers / 25 fps / 4 s" in line and (job/"preview.png").is_file():
                            result["reopened"]=line
                            break
                    if error.is_file():raise RuntimeError(error.read_text(encoding="utf-8-sig",errors="replace")[:600])
                    if proof.is_file() and proof.stat().st_size>128 and proof.read_bytes()[:8]==b"\x89PNG\r\n\x1a\n":
                        result["reopened"]=str(proof)
                        break
                    time.sleep(0.5)
                else:raise RuntimeError("AEP saved but composition reload was not confirmed")
            return result
        finally:
            if project.exists() or error.exists() or proc.poll() is not None:
                try:stage.unlink();stage.parent.rmdir()
                except OSError:pass



def wait_output(job, timeout, pid):
    project = job / "project.aep"
    error = job / "ae_error.txt"
    deadline = time.monotonic() + timeout
    previous = None
    while time.monotonic() < deadline:
        if error.is_file() and not error.is_symlink() and error.stat().st_size > 0:
            raise RuntimeError(error.read_text(encoding="utf-8-sig", errors="replace")[:1600])
        if project.is_file() and not project.is_symlink():
            stamp = (project.stat().st_size, project.stat().st_mtime_ns)
            if stamp == previous and stamp[0] > 128:
                try:
                    with project.open("rb") as f:
                        header = f.read(12)
                except PermissionError:
                    time.sleep(0.5)
                    continue
                if header[:4] != b"RIFX" or header[8:12] != b"Egg!":
                    raise ValueError("Invalid AE project header")
                result = {"ok": True, "host": "ae", "project": str(project), "bytes": stamp[0]}
                preview = job / "preview.png"
                if preview.is_file() and not preview.is_symlink() and preview.stat().st_size > 64:
                    with preview.open("rb") as f:
                        if f.read(8) == b"\x89PNG\r\n\x1a\n":
                            result["preview"] = str(preview)
                return result
            previous = stamp
        time.sleep(0.75)
    raise TimeoutError(f"No confirmed native project after {timeout}s (launch PID {pid}). "
                       "Inspect AE dialogs, the project and permissions before retrying; execution may still be pending.")


if __name__ == "__main__":
    try:
        verify = len(sys.argv) == 3 and sys.argv[1] == "--verify"
        if len(sys.argv) != 2 and not verify:
            raise ValueError("Usage: py -3.12 run.py [--verify] <jobDir>")
        print(json.dumps(run(Path(sys.argv[-1]), verify)))
    except Exception as exc:
        print(json.dumps({"ok": False, "host": "ae", "error": str(exc)}))
        sys.exit(1)
