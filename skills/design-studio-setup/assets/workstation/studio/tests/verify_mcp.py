"""Offline MCP wire test; only uses design_studio, no other configured servers."""
import subprocess as sp, json, tomllib, sys, os, hashlib
from pathlib import Path
base=Path(__file__).resolve().parents[2]
raw_args=list(sys.argv[1:])
standalone='--standalone' in raw_args
targets=[a for a in raw_args if a!='--standalone']
if standalone:
    cfg=base/'deploy'/'config.toml'
else:
    cfg=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')/'config.toml'
args=tomllib.loads(cfg.read_text('utf-8-sig'))['mcp_servers']['design_studio']
assert Path(args['args'][-2]).resolve()==base/'studio'/'studio.py'
assert Path(args['command']).resolve()==Path(sys.executable).resolve()
assert args['args'][:4]==['-I','-B','-X','utf8'] and args['args'][-1]=='serve'
def check():
    proc=sp.Popen([args['command']]+args['args'],stdin=sp.PIPE,stdout=sp.PIPE)
    n=0
    def req(method,params=None,notify=False):
        nonlocal n
        n+=1
        data=dict(jsonrpc='2.0',method=method,params=params or {})
        if not notify:data['id']=n
        proc.stdin.write((json.dumps(data)+'\n').encode());proc.stdin.flush()
        if notify:return
        r=json.loads(proc.stdout.readline())
        assert r.get('id')==n and 'result' in r,r
        return r['result']
    def call(tool,want=True,**kw):
        r=req('tools/call',dict(name=tool,arguments=kw));v=json.loads(r['content'][0]['text'])
        assert r['isError'] is (not want),v
        return v
    try:
        hi=req('initialize',dict(protocolVersion='2025-06-18',capabilities={},clientInfo={'name':'local-verifier','version':'1'}))
        req('notifications/initialized',notify=True); req('ping')
        names=[t['name'] for t in req('tools/list')['tools']]
        assert len(names)==6 and 'run_batch' in names
        state=call('studio_status')
        assert all(state['hosts'][h]['installed'] for h in targets if h not in ('corona','vray'))
        call('run_batch',False,host='blender',name='example',sha256='0'*64)
        call('inspect_script',False,host='blender',name='../example.py')
        print('Handshake:',hi,'Tools:',names,'Invalid path and mismatched digest: rejected')
        for h in targets:
            if h in ('vray','corona'):
                rec=call('render_check',renderer=h)
                assert rec['native'] and rec==call('job_result',host='max',job=rec['job'])
                print(json.dumps(rec,ensure_ascii=False),flush=True)
                continue
            item=call('inspect_script',host=h,name='example')
            assert item['sha256']==hashlib.sha256(Path(item['path']).read_bytes()).hexdigest()
            rec=call('run_batch',host=h,name='example',sha256=item['sha256'])
            assert rec['native'] and rec==call('job_result',host=h,job=rec['job'])
            print(json.dumps(rec,ensure_ascii=False),flush=True)
    finally:
        proc.stdin.close()
        proc.wait(timeout=8)
if __name__=='__main__':check()
