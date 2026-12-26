"""Bake a reviewed mm JSON manifest into a stand-alone Blender task. Does not start a host."""
from pathlib import Path
import importlib.util, sys, hashlib, re, json
here=Path(__file__).resolve().parent
folder=here.parent/'library'/'scripts'
if len(sys.argv)!=2 or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,69}\.json',sys.argv[1]):
    raise SystemExit('Usage: py -3.12 -I -B -X utf8 prepare_pair.py booth_v001.json')
path=folder/sys.argv[1]
if path.resolve()!=path or path.is_reserved():raise ValueError('Use a plain file in library/scripts')
spec=importlib.util.spec_from_file_location('su_native',here/'hosts'/'sketchup'/'native.py')
native=importlib.util.module_from_spec(spec);spec.loader.exec_module(native)
data=path.read_bytes()
items=native.read_manifest(path)
if path.read_bytes()!=data:raise ValueError('Input modified during validation')
digest=hashlib.sha256(data).hexdigest()
out=folder/(path.stem+'_pair.py')
with out.open('x',encoding='utf-8') as f:
    f.write('# Frozen paired model; source: '+path.name+'\nSOURCE_SHA256='+repr(digest)+'\nBOXES='+repr(items)+'\n')
    f.write((here/'hosts'/'blender'/'paired_model.py').read_text('utf-8'))
print(json.dumps({'task':out.name,'source_sha256':digest,'boxes':len(items)}))
