import bpy, os, json
from pathlib import Path
dst=Path(os.environ['STUDIO_JOB'])
f=dst/'input.py'
exec(compile(f.read_bytes(),str(f),'exec'),dict(__file__=str(f),__name__='__main__',STUDIO_DIR=dst.as_posix()))
s=bpy.context.scene
(dst/'host.json').write_text(json.dumps(dict(ok=True,version=bpy.app.version_string,
    objects=len(s.objects),camera=s.camera.name if s.camera else None,frames=[s.frame_start,s.frame_end],
    native=bpy.data.filepath,engine=s.render.engine)),encoding='utf-8')
