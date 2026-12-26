"""Windows local workstation deployment. Scan is read-only. No networking or remote installers."""
import argparse, sys, os, json, hashlib, shutil, subprocess as sp, winreg, tomllib, re, ctypes
from pathlib import Path

if sys.version_info < (3, 12) or sys.maxsize <= 2**32:
    raise SystemExit("Use 64-bit Python 3.12 or later")

HERE = Path(__file__).resolve().parents[1]
ASSETS = HERE / 'assets' / 'workstation'
HOME = Path.home()
CD = Path(os.environ.get('CODEX_HOME') or HOME / '.codex')
EXE = {
    'blender': 'blender.exe',
    'max': '3dsmax.exe',
    'sketchup': 'SketchUp.exe',
    'ae': 'AfterFX.exe',
    'autocad': 'accoreconsole.exe',
    'autocad_template': 'acadiso.dwt',
}
IGNORE_PARTS = {'__pycache__', '.git'}
IGNORE_NAMES = {'.DS_Store', 'Thumbs.db'}


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def package():
    entries = json.loads((HERE / 'manifest.json').read_text('utf8'))
    actual = {
        f.relative_to(HERE).as_posix(): digest(f)
        for f in HERE.rglob('*')
        if f.is_file()
        and f != HERE / 'manifest.json'
        and not (IGNORE_PARTS & set(f.parts))
        and f.name not in IGNORE_NAMES
    }
    if entries != actual:
        raise ValueError('Package content changed. Use a clean extraction and review its source.')


def matches(path, h):
    return path.is_absolute() and path.is_file() and (
        path.name.lower() == EXE[h].lower() if h != 'autocad_template' else path.suffix.lower() == '.dwt'
    )


def fixed_program_dirs():
    """Collect Program Files / Program Files (x86) on fixed local drives only."""
    dirs = []
    seen = set()

    def push(p):
        if p and p.is_dir():
            key = str(p.resolve()).lower()
            if key not in seen:
                seen.add(key)
                dirs.append(p)

    for env_key in ('ProgramFiles', 'ProgramFiles(x86)'):
        val = os.environ.get(env_key)
        if val:
            push(Path(val))
    local_prog = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs'
    if os.environ.get('LOCALAPPDATA'):
        push(local_prog)

    try:
        get_drive_type = ctypes.windll.kernel32.GetDriveTypeW
        for code in range(ord('C'), ord('Z') + 1):
            root_str = f'{chr(code)}:\\'
            if get_drive_type(root_str) == 3:  # DRIVE_FIXED
                drive = Path(root_str)
                push(drive / 'Program Files')
                push(drive / 'Program Files (x86)')
    except Exception:
        pass
    return dirs


def detect(overrides):
    cand = {h: [] for h in EXE}

    def add(k, path):
        if path and matches(Path(path), k):
            item = str(Path(path).resolve())
            if item not in cand[k]:
                cand[k].append(item)

    def reg(hive, key, value):
        try:
            with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                return winreg.QueryValueEx(k, value)[0]
        except OSError:
            return ''

    def enum_subkeys(hive, key):
        names = []
        try:
            with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    names.append(winreg.EnumKey(k, i))
        except OSError:
            pass
        return names

    lm = winreg.HKEY_LOCAL_MACHINE
    for hive in (lm, winreg.HKEY_CURRENT_USER):
        for k, exe in EXE.items():
            if k == 'autocad_template':
                continue
            val = reg(hive, r'SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths' + '\\' + exe, '')
            if val:
                add(k, val.strip('"'))
        uninstall = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'
        try:
            with winreg.OpenKey(hive, uninstall) as u:
                for i in range(winreg.QueryInfoKey(u)[0]):
                    path = uninstall + '\\' + winreg.EnumKey(u, i)
                    name = str(reg(hive, path, 'DisplayName'))
                    if not re.match(r'^(Blender|Autodesk (3ds Max|AutoCAD)|SketchUp|Adobe After Effects)', name, re.I):
                        continue
                    loc = reg(hive, path, 'InstallLocation')
                    if not loc:
                        continue
                    folder = Path(loc.strip('"'))
                    for k, exe in EXE.items():
                        if k == 'autocad_template':
                            continue
                        add(k, folder / exe)
                    add('ae', folder / 'Support Files' / 'AfterFX.exe')
        except OSError:
            pass

    # All-version registry discovery for 3ds Max, After Effects, and AutoCAD
    for sub in sorted(enum_subkeys(lm, r'SOFTWARE\Autodesk\3dsMax'), reverse=True):
        v = reg(lm, rf'SOFTWARE\Autodesk\3dsMax\{sub}', 'InstallDir')
        if v:
            add('max', Path(str(v).strip('"')) / EXE['max'])
    for sub in sorted(enum_subkeys(lm, r'SOFTWARE\Adobe\After Effects'), reverse=True):
        v = reg(lm, rf'SOFTWARE\Adobe\After Effects\{sub}', 'InstallPath')
        if v:
            add('ae', Path(str(v).strip('"')) / EXE['ae'])
    for ver in sorted(enum_subkeys(lm, r'SOFTWARE\Autodesk\AutoCAD'), reverse=True):
        ver_key = rf'SOFTWARE\Autodesk\AutoCAD\{ver}'
        for prod in sorted(enum_subkeys(lm, ver_key), reverse=True):
            v = reg(lm, rf'{ver_key}\{prod}', 'AcadLocation')
            if v:
                add('autocad', Path(str(v).strip('"')) / EXE['autocad'])

    # Multi-drive fixed-disk directory discovery
    dirs = fixed_program_dirs()
    masks = {
        'blender': 'Blender Foundation/Blender */blender.exe',
        'max': 'Autodesk/3ds Max */3dsmax.exe',
        'sketchup': 'SketchUp/SketchUp */SketchUp.exe',
        'ae': 'Adobe/Adobe After Effects */Support Files/AfterFX.exe',
        'autocad': 'Autodesk/AutoCAD */accoreconsole.exe',
    }
    for d in dirs:
        for k, m in masks.items():
            for f in sorted(d.glob(m), reverse=True):
                add(k, f)

    # AutoCAD metric template: prefer %LOCALAPPDATA%, fallback to Program Files UserDataCache
    local_appdata = os.environ.get('LOCALAPPDATA', '')
    if local_appdata:
        for f in sorted((Path(local_appdata) / 'Autodesk').glob('AutoCAD */R*/*/Template/acadiso.dwt'), reverse=True):
            add('autocad_template', f)
    for d in dirs:
        for f in sorted(d.glob('Autodesk/AutoCAD */UserDataCache/Template/acadiso.dwt'), reverse=True):
            add('autocad_template', f)

    prefer = {
        'max': '3ds max 2024',
        'sketchup': 'sketchup 2024',
        'autocad': 'autocad 2022',
        'ae': 'after effects 2024',
        'autocad_template': 'autocad 2022',
    }
    chosen = {}
    for k, items in cand.items():
        good = [x for x in items if prefer.get(k, '').lower() in x.lower()]
        if k == 'autocad_template' and local_appdata:
            local_good = [x for x in good if x.lower().startswith(str(Path(local_appdata).resolve()).lower())]
            if len(local_good) == 1:
                chosen[k] = local_good[0]
                continue
        chosen[k] = good[0] if len(good) == 1 else items[0] if len(items) == 1 else ''
    for item in overrides:
        k, sep, v = item.partition('=')
        if k not in EXE or not sep or (v and not matches(Path(v), k)):
            raise ValueError('Invalid --set key or absolute path: ' + k)
        chosen[k] = str(Path(v).resolve()) if v else ''
    return chosen, cand


def python(path, *args):
    sp.run([sys.executable, '-I', '-B', '-X', 'utf8', str(path), *args], check=True)


def safe_root(root):
    if (
        not root.is_absolute()
        or root.is_symlink()
        or root.is_junction()
        or root.resolve() != root
        or str(root).startswith('\\\\')
        or root == Path(root.anchor)
        or root.is_relative_to(HERE)
        or HERE.is_relative_to(root)
    ):
        raise ValueError('Select a new, regular local directory outside the skill')


def safe_skills_dir(skills_dir):
    if (
        not skills_dir.is_absolute()
        or skills_dir.is_symlink()
        or skills_dir.is_junction()
        or skills_dir.resolve() != skills_dir
        or str(skills_dir).startswith('\\\\')
        or skills_dir == Path(skills_dir.anchor)
    ):
        raise ValueError('Invalid --skills-dir: must be a regular absolute local directory')


def render_skills(root):
    for s in (root / 'Design-Skills').glob('studio-*/SKILL.md.in'):
        text = s.read_text('utf8').replace('@@ROOT@@', str(root))
        with s.with_suffix('').open('x', encoding='utf8') as f:
            f.write(text)
        s.unlink()
    f = root / 'AGENTS.md.in'
    (root / 'AGENTS.md').write_text(f.read_text('utf8').replace('@@ROOT@@', str(root)), encoding='utf8')
    f.unlink()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', nargs='?', choices=['scan', 'install', 'check', 'test', 'remove'], default='scan')
    parser.add_argument('--root', type=Path, default=Path(os.environ['LOCALAPPDATA']) / 'DesignStudio')
    parser.add_argument('--set', action='append', default=[], metavar='host=absolute-path')
    parser.add_argument('--skills', action='store_true', help='Also install the six user skills (never overwrite).')
    parser.add_argument('--skills-dir', type=Path, default=HOME / '.agents' / 'skills', help='Target directory for --skills.')
    parser.add_argument('--no-codex', action='store_true', help='Skip Codex config.toml changes; generate templates and verify standalone.')
    parser.add_argument('--target', choices=['blender', 'max', 'sketchup', 'ae', 'autocad', 'vray', 'corona'])
    args = parser.parse_args()
    root = args.root
    safe_root(root)
    if args.skills:
        safe_skills_dir(args.skills_dir)
    if args.action in ('scan', 'install'):
        package()
        apps, choices = detect(args.set)
        print(
            json.dumps(
                dict(
                    runtime=sys.executable,
                    root=str(root),
                    config=None if args.no_codex else str(CD / 'config.toml'),
                    skills_dir=str(args.skills_dir) if args.skills else None,
                    selected=apps,
                    candidates=choices,
                ),
                ensure_ascii=False,
                indent=2,
            )
        )
        if args.action == 'scan':
            return
        if not any(apps[k] and (k != 'autocad' or apps['autocad_template']) for k in ('blender', 'max', 'sketchup', 'ae', 'autocad')):
            raise ValueError('No usable application. Specify --set with a trusted installed application path.')
        if root.exists():
            raise ValueError('Installation directory already exists. Check it; no files overwritten.')
        if not args.no_codex:
            cfg = CD / 'config.toml'
            if cfg.exists() and 'design_studio' in tomllib.loads(cfg.read_text('utf-8-sig')).get('mcp_servers', {}):
                raise ValueError('design_studio is already configured. Do not replace an existing server.')
        if args.skills:
            for f in (ASSETS / 'Design-Skills').glob('studio-*'):
                if (args.skills_dir / f.name).exists():
                    raise ValueError('Skill already exists: ' + f.name + '; retry without --skills or review it first')
        shutil.copytree(ASSETS, root)
        for d in ('work', 'library/assets', 'library/scripts', 'library/handoff', 'reports'):
            (root / d).mkdir(parents=True, exist_ok=True)
        (root / 'studio' / 'apps.json').write_text(json.dumps(apps, ensure_ascii=False, indent=2), encoding='utf8')
        render_skills(root)
        python(root / 'deploy' / 'setup.py', 'Template')
        if not args.no_codex:
            python(root / 'deploy' / 'setup.py', 'Install')
        if args.skills:
            python(root / 'deploy' / 'setup.py', 'Skills', str(args.skills_dir))
        if args.no_codex:
            print('Installed (standalone, Codex config untouched). See deploy/mcp-config.json and deploy/config.toml. Host smoke tests are separate.')
        else:
            print('Installed. Restart the Codex conversation. Host smoke tests are separate.')
        return
    if not (root / 'deploy' / 'setup.py').is_file():
        raise ValueError('No studio at this root')
    # Do not invoke altered runtime code from an unexpected install.
    expected = json.loads((HERE / 'manifest.json').read_text('utf8'))
    for rel, sha in expected.items():
        if not rel.startswith('assets/workstation/'):
            continue
        path = root / rel.removeprefix('assets/workstation/')
        if path.suffix.lower() in ('.py', '.ps1', '.rb', '.jsx', '.ms') and (
            not path.is_file() or path.resolve() != path or digest(path) != sha
        ):
            raise ValueError('Runtime changed; inspect before continuing: ' + str(path))
    if args.action == 'remove':
        python(root / 'deploy' / 'setup.py', 'Remove')
        print('Kept user projects and any installed skills. See references/usage.md.')
        return
    if args.action == 'test' and not args.target:
        raise ValueError('Select one --target; a test starts the real application')
    python(root / 'deploy' / 'setup.py', 'Check')
    verify_args = []
    if args.no_codex:
        verify_args.append('--standalone')
    if args.action == 'test':
        verify_args.append(args.target)
    python(root / 'studio' / 'tests' / 'verify_mcp.py', *verify_args)


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
