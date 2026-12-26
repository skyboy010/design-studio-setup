"""Blender background adapter. Never attaches to a GUI or loads a startup .blend."""
from pathlib import Path
import sys, json, subprocess, os
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[2]
def main():
    job=Path(sys.argv[1]).resolve(strict=True)
    if job.parent!=(BASE/'work'/'blender').resolve(): raise ValueError('unexpected job path')
    script=job/'input.py'
    if not script.is_file() or script.is_symlink(): raise ValueError('missing input.py')
    exe=json.loads((HERE.parents[1]/'apps.json').read_text('utf-8-sig'))['blender']
    env=dict(os.environ,STUDIO_JOB=job.as_posix(),PYTHONUTF8='1')
    args=[exe,'--background','--factory-startup','--disable-autoexec','--python-exit-code','23',
          '--python',str(HERE/'entry.py')]
    with (job/'blender.log').open('xb') as out:
        p=subprocess.run(args,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,
                         timeout=900,creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode or not (job/'host.json').is_file():
        raise RuntimeError('Blender failed (%s). See blender.log'%p.returncode)
    print((job/'host.json').read_text('utf-8'))
if __name__=='__main__':
    try: main()
    except Exception as e: print(json.dumps({'ok':False,'error':str(e)}));sys.exit(1)
