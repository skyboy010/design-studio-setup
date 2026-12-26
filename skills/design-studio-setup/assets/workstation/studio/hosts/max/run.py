"""Run a reviewed .ms job in a fresh local 3ds Max 2024 instance. No socket or startup installation."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import winreg

WORK = Path(__file__).resolve().parents[3] / "work" / "max"
TIMEOUT = 240

# Use the installed desktop host: this PC's 3dsmaxbatch.exe returns false on saveMaxFile().
ADAPTER = r'''
(
    local env = dotNetClass "System.Environment"
    local proc = (dotNetClass "System.Diagnostics.Process").GetCurrentProcess()
    local d = env.GetEnvironmentVariable "STUDIO_MAX_DIR"
    local token = env.GetEnvironmentVariable "STUDIO_MAX_JOB"
    if d != undefined and token == "@JOB@" do (
        local ownerFile = d + "/_owner.txt"
        local fd = openFile ownerFile mode:"rt"
        local owner = readLine fd
        close fd
        if owner == (proc.Id as string) do (
            local state = d + "/_return.txt"
            if maxFileName != "" or objects.count != 0 then (
                local logF = createFile state encoding:#utf8
                format "Refusing nonempty startup scene; instance left open.\n" to:logF
                close logF
            ) else (
                global STUDIO_DIR = d
                local problem = undefined
                try (fileIn (d + "/input.ms") quiet:true) catch (problem = getCurrentException())
                local logF = createFile state encoding:#utf8
                if problem == undefined then (format "DONE @JOB@\n" to:logF) else (format "ERROR: %\n" problem to:logF)
                close logF
                -- Let Max finish starting before requesting a clean exit.
                global StudioEndTimer = dotNetObject "System.Windows.Forms.Timer"
                global StudioEndCode = if problem == undefined then 0 else 1
                fn finishStudioJob timer arg = (
                    timer.Stop()
                    timer.Dispose()
                    quitMAX #noPrompt quiet:true exitCode:StudioEndCode
                )
                dotNet.addEventHandler StudioEndTimer "Tick" finishStudioJob
                StudioEndTimer.interval = 4000
                StudioEndTimer.Start()
            )
        )
    )
)
'''


def executable():
    app_file=Path(__file__).resolve().parents[2]/'apps.json'
    exe=Path(json.loads(app_file.read_text(encoding="utf-8-sig"))['max'])
    if not exe.is_absolute() or exe.name.lower()!='3dsmax.exe' or not exe.is_file():raise ValueError("Invalid 3dsmax.exe")
    return exe.resolve(strict=True)


def run(folder):
    job = folder.resolve(strict=True)
    if job.parent != WORK.resolve(strict=True):
        raise ValueError("Use a fresh directory directly below work/max")
    source = job / "input.ms"
    if not source.is_file() or source.resolve(strict=True) != source or source.is_symlink():
        raise ValueError("Missing local input.ms")
    source.read_text(encoding="utf-8-sig")
    exe = executable()
    launcher, status, owner, output = [job / n for n in ("_run.ms", "_return.txt", "_owner.txt", "_console.log")]
    if any(os.path.lexists(f) for f in (launcher, status, owner, output)):
        raise ValueError("This job has already been run; use a fresh directory")
    token = secrets.token_hex(16)
    with launcher.open("x", encoding="utf-8-sig") as out:
        out.write(ADAPTER.replace("@JOB@", token))
    cmd = [str(exe), "-silent", "-U", "MAXScript", str(launcher)]
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    with output.open("xb") as stream:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                                cwd=exe.parent, startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW,
                                env=dict(os.environ, STUDIO_MAX_DIR=job.as_posix(), STUDIO_MAX_JOB=token))
        with owner.open("x", encoding="ascii") as fd:
            fd.write(str(proc.pid) + "\n")
        deadline = time.monotonic() + TIMEOUT
        while proc.poll() is None:
            if status.exists() and status.read_bytes().decode("utf-8-sig", "replace").startswith("Refusing"):
                raise RuntimeError(f"Nonempty startup scene; left PID {proc.pid} open")
            if time.monotonic() > deadline:
                raise RuntimeError(f"3ds Max timed out after {TIMEOUT}s; inspect PID {proc.pid} before retry. Not force-closed.")
            time.sleep(0.5)
    message = status.read_text(encoding="utf-8-sig", errors="replace").strip() if status.is_file() else ""
    code = proc.returncode
    if message != "DONE " + token or code != 0:
        raise RuntimeError(f"3ds Max exit={code}: {message[:800] or 'no script completion marker; inspect Max.log'}")
    return {"ok": True, "host": "max", "files": sorted(f.name for f in job.iterdir()
            if f.is_file() and f != source and not f.name.startswith("_"))[:80]}


if __name__ == "__main__":
    start = time.monotonic()
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage: py -3.12 run.py <jobDir>")
        result = run(Path(sys.argv[1]))
    except Exception as exc:
        result = {"ok": False, "host": "max", "error": str(exc)[:1200]}
    print(json.dumps(dict(result, seconds=round(time.monotonic() - start, 1)), ensure_ascii=True))
    sys.exit(0 if result["ok"] else 1)
