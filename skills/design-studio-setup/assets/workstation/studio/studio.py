"""Design Studio: stdio MCP and CLI sharing the same five native adapters. Python 3.12, no packages."""
from pathlib import Path
import datetime as dt, hashlib, sys, json, time, secrets, re, subprocess, os, msvcrt, contextlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
SCRIPTS=ROOT/'library'/'scripts'
WORK=ROOT/'work'
EXT={'blender':['.py'],'max':['.ms'],'sketchup':['.json','.rb'],'ae':['.jsx'],'autocad':['.json']}
NATIVE={'blender':'.blend','max':'.max','sketchup':'.skp','ae':'.aep','autocad':'.dwg'}
HOSTS=HERE/'hosts'
def compact(obj):return json.dumps(obj,ensure_ascii=False,separators=(',',':'))
def apps():return json.loads((HERE/'apps.json').read_text(encoding='utf-8-sig'))
def safe(path):
    if not path.is_relative_to(ROOT) or path.resolve()!=path or path.is_symlink() or path.is_junction():
        raise ValueError('Unexpected link or path: '+str(path))
    return path
def valid_host(host):
    if not isinstance(host,str) or host not in EXT:raise ValueError('Expected blender, max, sketchup, ae or autocad')
def source(host,name):
    valid_host(host)
    if name=='example':path=HOSTS/host/('example'+EXT[host][0])
    else:
        if not isinstance(name,str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}\.[a-z]{2,4}',name) or Path(name).suffix not in EXT[host] or Path(name).is_reserved():
            raise ValueError('Use a plain ASCII file name with a compatible extension under library/scripts')
        path=SCRIPTS/name
    if not safe(path).is_file() or not 0<path.stat().st_size<=2097152:raise ValueError('Missing or invalid script (limit 2 MiB): '+str(path))
    data=path.read_bytes()
    if b'\x00' in data or not data.decode('utf-8-sig').strip():raise ValueError('Use UTF-8 text')
    return path,data,hashlib.sha256(data).hexdigest()
def studio_status():
    a=apps()
    return dict(mode='native-batch',scripts=str(SCRIPTS),work=str(WORK),
        hosts={h:dict(executable=a.get(h,''),installed=Path(a.get(h) or '').is_file() and (h!='autocad' or Path(a.get('autocad_template') or '').is_file()),extensions=ext,
          adapter=(HOSTS/h/'run.py').is_file(),example=(HOSTS/h/('example'+ext[0])).is_file())
          for h,ext in EXT.items()},note='File checks only, not proof of execution. No sockets. Scripts run with user permissions.')
def inspect_script(host,name):
    path,data,digest=source(host,name)
    return dict(host=host,path=str(path),bytes=len(data),sha256=digest,lines=len(data.splitlines()),
        note='Read this exact local file and confirm the job is authorized. A digest is not a sandbox.')
@contextlib.contextmanager
def lock(host):
    path=safe(WORK/('.'+host+'.lock'))
    with path.open('a+b') as f:
        f.seek(0)
        try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise RuntimeError('This host already has an active job')
        try:yield
        finally:
            f.seek(0); msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def artifact_list(job):
    return [{'name':f.name,'bytes':f.stat().st_size} for f in sorted(job.iterdir()) if
        f.is_file() and not f.name.startswith(('_','input.')) and f.suffix.lower() in
        ('.png','.jpg','.jpeg','.tif','.exr','.mov','.mp4','.blend','.max','.skp','.dwg','.aep','.fbx','.obj','.glb','.abc','.usd','.usda','.wav','.svg')
        and f.resolve()==f and f.stat().st_size>0][:100]
def run_batch(host,name,sha256):
    path,data,actual=source(host,name)
    if actual!=sha256:raise ValueError('Digest mismatch: inspect the new revision before running')
    if not studio_status()['hosts'][host]['installed']:raise ValueError('Application or template not configured: '+host)
    runner=safe(HOSTS/host/'run.py')
    if not runner.is_file():raise FileNotFoundError('Adapter not found')
    with lock(host):
        ident=dt.datetime.now().strftime('%Y%m%d-%H%M%S-')+secrets.token_hex(4)
        folder=safe(WORK/host);folder.mkdir(exist_ok=True)
        job=safe(folder/ident);job.mkdir()
        with (job/('input'+path.suffix)).open('xb') as f:f.write(data)
        rec=dict(host=host,job=ident,directory=str(job),source=path.name,sha256=actual,ok=False)
        start=time.monotonic()
        try:
            with (job/'runner.log').open('xb') as err:
                proc=subprocess.run([sys.executable,'-I','-B','-X','utf8',str(runner),str(job)],
                    cwd=runner.parent,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=err,
                    timeout=960,creationflags=subprocess.CREATE_NO_WINDOW)
            raw=proc.stdout.decode('utf-8','replace').strip()
            (job/'runner-output.txt').write_text(raw,encoding='utf-8')
            detail=json.loads(raw.splitlines()[-1])
            rec['ok']=proc.returncode==0 and detail.get('ok') is True
            rec['detail']=detail if len(compact(detail))<=2600 else {'see':'runner-output.txt'}
            if not rec['ok']:rec['error']=str(detail.get('error','Check runner.log'))[:1200]
        except Exception as e:
            rec['error']=str(e)[:1200]+'; inspect runner.log and the host before retrying'
        rec['seconds']=round(time.monotonic()-start,2)
        rec['artifacts']=artifact_list(job)
        rec['native']=[f['name'] for f in rec['artifacts'] if f['name'].lower().endswith(NATIVE[host]) and f['bytes']>128]
        if host=='max' and name in ('vray_check.ms','corona_check.ms') and rec['ok']:
            proof=job/'renderer.txt'
            preview=job/'preview.png'
            log=proof.read_text('utf-8-sig') if proof.is_file() else ''
            rendered=[v for v in log.splitlines() if v.startswith('Rendered: ')]
            header=preview.open('rb').read(24) if preview.is_file() else b''
            expected='corona' if name.startswith('corona') else 'ray'
            if (not rendered or expected not in rendered[-1].lower() or 'Reloaded:' not in log or
                header[:8]!=b'\x89PNG\r\n\x1a\n' or int.from_bytes(header[16:20],'big')!=320 or int.from_bytes(header[20:24],'big')!=200):
                rec.update(ok=False,error='No confirmed native render or incorrect preview size')
            else:rec['renderer']=rendered[-1]
        if not rec['native']:
            rec['ok']=False
            rec.setdefault('error','No native project at job root. Inspect host and job logs; do not resubmit blindly.')
        with (job/'receipt.json').open('x',encoding='utf-8') as f:json.dump(rec,f,ensure_ascii=False,indent=2)
        return rec
def job_result(host,job):
    valid_host(host)
    if not re.fullmatch(r'\d{8}-\d{6}-[0-9a-f]{8}',job):raise ValueError('Use the exact job ID')
    p=safe(WORK/host/job/'receipt.json')
    if not p.is_file() or p.stat().st_size>65536:raise ValueError('No completed receipt')
    return json.loads(p.read_text('utf-8'))
def run_example(host):
    return run_batch(host,'example',source(host,'example')[2])
RENDER_PRESETS={'vray': 'a59959be2c43ee79fe2ed55c43cfd96eb1282c8178dae553fc805ef65a3a017e', 'corona': '5b45e368b4ecac30a0c0c1c6fc25eb8441cd9f860e94a55317e141e23e633571'}
def render_check(renderer):
    if renderer not in RENDER_PRESETS:raise ValueError('Expected vray or corona')
    return run_batch('max',renderer+'_check.ms',RENDER_PRESETS[renderer])
TOOLS={}
def tool(fn,desc,read,**props):
    TOOLS[fn.__name__]=(fn,dict(name=fn.__name__,description=desc,
        inputSchema=dict(type='object',properties={k:dict(type='string',**v) for k,v in props.items()},
                         required=list(props),additionalProperties=False),
        annotations=dict(readOnlyHint=read,destructiveHint=not read,idempotentHint=read,openWorldHint=not read)))
H={'enum':list(EXT)}
N={'description':'File name only, in library/scripts (ASCII, no spaces), or example'}
tool(studio_status,'Check local design apps, scripts directory and adapters without launching any app.',True)
tool(inspect_script,'Get the path and digest of a local job. Read the file before running it.',True,host=H,name=N)
tool(run_example,'Launch an isolated native design example; creates a fresh project and may open a window.',False,host=H)
tool(run_batch,'Run a reviewed local design script as this user. Only for authorized jobs. Must save a native project in STUDIO_DIR. Not sandboxed.',False,host=H,name=N,sha256={'pattern':'^[a-f0-9]{64}$'})
tool(job_result,'Read a previous batch receipt by host and job ID; never launches an application.',True,host=H,job={})
tool(render_check,'Launch a new 3ds Max process, save/reopen a test scene and render a small local PNG with the selected installed renderer.',False,renderer={'enum':['vray','corona']})
def invoke(name,kwargs):
    if name not in TOOLS or not isinstance(kwargs,dict) or set(kwargs)!=set(TOOLS[name][1]['inputSchema']['required']) or not all(isinstance(v,str) for v in kwargs.values()):
        raise ValueError('Invalid tool name or arguments')
    return TOOLS[name][0](**kwargs)
def rpc(q):
    if not isinstance(q,dict) or q.get('jsonrpc')!='2.0' or not isinstance(q.get('method'),str):
        return dict(jsonrpc='2.0',id=None,error=dict(code=-32600,message='Invalid Request'))
    if 'id' not in q:return None
    r=dict(jsonrpc='2.0',id=q['id']); method=q['method']; p=q.get('params') or {}
    if not isinstance(p,dict):r['error']=dict(code=-32602,message='Expected object params')
    elif method=='initialize':
        v=p.get('protocolVersion')
        if v not in ('2024-11-05','2025-03-26','2025-06-18','2025-11-25'):v='2025-11-25'
        r['result']=dict(protocolVersion=v,capabilities={'tools':{'listChanged':False}},serverInfo={'name':'design_studio','version':'1.2.0'})
    elif method=='ping':r['result']={}
    elif method=='tools/list':r['result']={'tools':[t[1] for t in TOOLS.values()]}
    elif method=='tools/call':
        try: obj=invoke(p.get('name'),p.get('arguments',{}))
        except Exception as e:obj={'ok':False,'error':str(e)[:1000]}
        r['result']={'content':[{'type':'text','text':compact(obj)}],'isError':obj.get('ok') is False}
    else:r['error']=dict(code=-32601,message='Method not found')
    return r
def main():
    if len(sys.argv)>1 and sys.argv[1]!='serve':
        try:
            fn, *args=sys.argv[1:]
            keys=TOOLS[fn][1]['inputSchema']['required']
            obj=invoke(fn,dict(zip(keys,args,strict=True)))
        except Exception as e: obj={'ok':False,'error':str(e)}
        print(json.dumps(obj,indent=2,ensure_ascii=False))
        return int(obj.get('ok') is False)
    for line in sys.stdin.buffer:
        try:res=rpc(json.loads(line))
        except Exception: res=dict(jsonrpc='2.0',id=None,error=dict(code=-32700,message='Parse error'))
        if res is not None:
            sys.stdout.buffer.write((compact(res)+'\n').encode('utf-8'));sys.stdout.buffer.flush()
    return 0
if __name__=='__main__':sys.exit(main())
