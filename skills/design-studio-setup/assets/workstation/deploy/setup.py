"""Offline deployment only. No downloads, package installation, telemetry or preference changes."""
import os,sys,shutil,datetime as dt,hashlib,json,re,tomllib,uuid
from pathlib import Path
base=Path(__file__).resolve().parents[1]
home=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')
cfg=home/'config.toml'
skills=Path.home()/'.agents'/'skills'
store=home/'design-studio-backups'
target=base/'studio'/'studio.py'
section=('[mcp_servers.design_studio]\ncommand = '+json.dumps(Path(sys.executable).as_posix(),ensure_ascii=False)+
    '\nargs = ["-I", "-B", "-X", "utf8", '+json.dumps(target.as_posix(),ensure_ascii=False)+', "serve"]\n'
    'startup_timeout_sec = 20\ntool_timeout_sec = 1020\nenabled = true\n'
    'default_tools_approval_mode = "prompt"\n'
    '[mcp_servers.design_studio.tools.studio_status]\napproval_mode = "auto"\n'
    '[mcp_servers.design_studio.tools.inspect_script]\napproval_mode = "auto"\n'
    '[mcp_servers.design_studio.tools.job_result]\napproval_mode = "auto"\n')
def same_tree(a,b):
    def dig(root):return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
    return dig(a)==dig(b)
def main(action, extra=None):
    if action not in ('Check','Template','Install','Remove','Skills'):raise SystemExit('Check | Template | Install | Remove | Skills')
    if not target.is_file():raise SystemExit('Missing studio.py')
    if action=='Template':
        (base/'deploy'/'config.toml').write_text(section,encoding='utf-8',newline='\n')
        mcp_json={
            'mcpServers':{
                'design_studio':{
                    'command':Path(sys.executable).as_posix(),
                    'args':['-I','-B','-X','utf8',target.as_posix(),'serve'],
                }
            }
        }
        (base/'deploy'/'mcp-config.json').write_text(json.dumps(mcp_json,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
        return
    if action=='Skills':
        dest_root=Path(extra) if extra else skills
        if (not dest_root.is_absolute() or dest_root.is_symlink() or dest_root.is_junction() or dest_root.resolve()!=dest_root or str(dest_root).startswith('\\\\') or dest_root==Path(dest_root.anchor)):
            raise ValueError('Invalid skills directory: must be a regular absolute local directory')
        dest_root.mkdir(exist_ok=True,parents=True)
        for src in sorted((base/'Design-Skills').glob('studio-*')):
            if not (src/'SKILL.md').is_file():continue
            dest=dest_root/src.name
            if dest.exists():
                if not same_tree(src,dest):raise SystemExit('Different skill, not overwritten: '+str(dest))
                print('Already present:',dest);continue
            shutil.copytree(src,dest); print('Installed:',dest)
        return
    if cfg.is_symlink():raise ValueError('Refusing to replace a symlink')
    old=cfg.read_bytes() if cfg.exists() else b''
    before=tomllib.loads(old.decode('utf-8-sig'))
    actual=before.get('mcp_servers',{}).get('design_studio')
    wanted=tomllib.loads(section)['mcp_servers']['design_studio']
    if action=='Check':
        print('config:',cfg,'state:', 'matches' if actual==wanted else 'other' if actual is not None else 'not installed')
        for h,path in json.loads((base/'studio'/'apps.json').read_text('utf8')).items():
            print(h, 'found' if Path(path).is_file() else 'MISSING',path)
        return
    if actual is not None and actual!=wanted:raise ValueError('Different existing settings; merge manually, no changes')
    if (action=='Install')==(actual is not None):print('No change');return
    if action=='Install':
        prefix=b'' if not old or old.endswith(b'\n') else b'\n'
        new=old+prefix+section.encode()
        before.setdefault('mcp_servers',{})['design_studio']=wanted
    else:
        if old.count(section.encode())!=1:raise ValueError('Config reformatted; remove only design_studio manually')
        new=old.replace(section.encode(),b'',1)
        del before['mcp_servers']['design_studio']
        if not before['mcp_servers'] and 'mcp_servers' not in tomllib.loads(new.decode('utf-8-sig')):del before['mcp_servers']
    if tomllib.loads(new.decode('utf-8-sig'))!=before:raise ValueError('Unrelated settings would change')
    store.mkdir(parents=True,exist_ok=True)
    backup=store/('config-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S-')+uuid.uuid4().hex[:6]+'.toml.bak')
    if cfg.exists():
        with backup.open('xb') as f:f.write(old)
        print('Private backup:',backup)
    tmp=cfg.with_name('config.'+uuid.uuid4().hex+'.tmp')
    with tmp.open('xb') as f:f.write(new)
    if (cfg.read_bytes() if cfg.exists() else b'')!=old:raise RuntimeError('Configuration changed concurrently; aborted')
    os.replace(tmp,cfg)
    print(action, 'design_studio:',cfg)
if __name__=='__main__': main(sys.argv[1] if len(sys.argv)>1 else 'Check', sys.argv[2] if len(sys.argv)>2 else None)
