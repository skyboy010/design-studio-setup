"""Create new planar DWGs via a dedicated AutoCAD Core Console, never attach to the desktop."""
import sys, subprocess, json, re, math, shutil, collections
from pathlib import Path
base=Path(__file__).resolve().parents[3]
def build(data):
    if set(data)!={'units','entities'} or data['units']!='mm' or not isinstance(data['entities'],list) or not 1<=len(data['entities'])<=2000:
        raise ValueError('Use millimetres and 1..2000 entities')
    out=[];layers={};svg=[];bounds=[]
    def pt(x,y):return f'{x:.6f} {y:.6f}'
    for i,row in enumerate(data['entities']):
        if not isinstance(row,list) or len(row)<2:raise ValueError(f'Bad row {i}')
        layer,kind,*a=row
        if not isinstance(layer,str) or not re.fullmatch('[A-Z][A-Z0-9_-]{0,30}',layer) or kind not in ('line','circle','rect'):
            raise ValueError('Use uppercase layer IDs; line, rect, circle only')
        if len(a)!=(3 if kind=='circle' else 4) or any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>1e7 for v in a):
            raise ValueError('Coordinates must be numbers in mm, within 10 km')
        name='DS_'+layer
        if name not in layers:
            col=[7,4,30,3,5,6][len(layers)%6];layers[name]=['#203845','#107E80','#C35A26','#65833D','#3862A4','#90597F'][len(layers)%6]
            out.append(f'(entmake \'((0 . "LAYER")(100 . "AcDbSymbolTableRecord")(100 . "AcDbLayerTableRecord")(2 . "{name}")(70 . 0)(62 . {col})(6 . "Continuous")))')
        x,y=a[:2]; color=layers[name];layerTag=f'(8 . "{name}")'
        if kind=='circle':
            r=a[2]
            if r<.001:raise ValueError('Invalid radius')
            spec=f'(0 . "CIRCLE"){layerTag}(10 {pt(x,y)} 0.0)(40 . {r:.6f})'
            svg.append(f'<circle stroke="{color}" cx="{x}" cy="{y}" r="{r}"/>');bounds.extend([(x-r,y-r),(x+r,y+r)])
        else:
            u,v=a[2:];bounds.extend([(x,y),(u,v)])
            if math.hypot(x-u,y-v)<.001:raise ValueError('Zero length')
            if kind=='line':
                spec=f'(0 . "LINE"){layerTag}(10 {pt(x,y)} 0.0)(11 {pt(u,v)} 0.0)'
                svg.append(f'<line stroke="{color}" x1="{x}" y1="{y}" x2="{u}" y2="{v}"/>')
            else:
                if u-x<.001 or v-y<.001:raise ValueError('Rectangle needs minimum then maximum point')
                spec=f'(0 . "LWPOLYLINE")(100 . "AcDbEntity"){layerTag}(100 . "AcDbPolyline")(90 . 4)(70 . 1)'+''.join(f'(10 {pt(X,Y)})' for X,Y in [(x,y),(u,y),(u,v),(x,v)])
                svg.append(f'<rect stroke="{color}" x="{x}" y="{y}" width="{u-x}" height="{v-y}"/>')
        out.append(f'(if (entmake \'({spec})) (princ (strcat "\\nDS-ID:" (cdr (assoc 5 (entget (entlast)))))) (princ "FAILED"))')
    xs,ys=zip(*bounds);w=max(xs)-min(xs);h=max(ys)-min(ys);pad=max(w,h)*.06
    image=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{min(xs)-pad} {-max(ys)-pad} {w+2*pad} {h+2*pad}"><rect x="{min(xs)-pad}" y="{-max(ys)-pad}" width="100%" height="100%" fill="white"/><g transform="scale(1,-1)" stroke-width="{pad/18}" fill="none">'+''.join(svg)+'</g></svg>'
    return out,image
def run(job):
    if job.parent!=(base/'work'/'autocad').resolve() or (job/'plan.dwg').exists():raise ValueError('Expected a new work/autocad job')
    cfg=json.loads((base/'studio'/'apps.json').read_text('utf-8-sig'))
    exe=Path(cfg['autocad']); template=Path(cfg['autocad_template'])
    if not exe.is_absolute() or exe.name.lower()!='accoreconsole.exe' or not exe.is_file():raise ValueError('Select installed accoreconsole.exe')
    if not template.is_absolute() or template.suffix.lower()!='.dwt' or not template.is_file():raise ValueError('Select a trusted blank metric DWT')
    source=job/'input.json'
    if source.resolve()!=source:raise ValueError('Redirected input')
    data=json.loads(source.read_text('utf-8-sig'))
    lines,svg=build(data)
    drawing=job/'plan.dwg'
    with template.open('rb') as src,drawing.open('xb') as dst:shutil.copyfileobj(src,dst)
    def execute(label,commands):
        script=job/(label+'.scr')
        with script.open('x',encoding='ascii') as f:f.write('\n'.join(commands)+'\n')
        r=subprocess.run([str(exe),'/i',str(drawing),'/s',str(script)],cwd=job,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=150,creationflags=subprocess.CREATE_NO_WINDOW)
        raw=r.stdout
        enc='utf-16-le' if (raw.startswith(b'\xff\xfe') or b'\x00' in raw[:200]) else 'utf-8-sig'
        log=raw.decode(enc,'replace').replace('\r','')
        (job/(label+'.log')).write_text(log,encoding='utf-8')
        if r.returncode:raise RuntimeError(f'{label}: AutoCAD exit {r.returncode}')
        return log
    log=execute('draw',['_.UCS','_World','_.INSUNITS','4',*lines,'_.ZOOM','_E','_.QSAVE','_.QUIT','_Y'])
    handles=re.findall(r'^DS-ID:([a-fA-F0-9]+)',log,re.M)
    if not drawing.read_bytes().startswith(b'AC10') or len(set(handles))!=len(data['entities']) or len(handles)!=len(data['entities']):
        raise RuntimeError('Missing handle or native drawing. Check draw.log')
    checks=[r'(progn (princ (strcat "\nDS-UNITS:" (itoa (getvar "INSUNITS")))) (princ))']
    for hd,row in zip(handles,data['entities']):
        layer,kind,*a=row;typ={'circle':'CIRCLE','line':'LINE','rect':'LWPOLYLINE'}[kind]
        expr=[f'(= (cdr (assoc 0 ent)) "{typ}")',f'(= (cdr (assoc 8 ent)) "DS_{layer}")']
        x,y=a[:2]
        if kind=='rect':
            u,v=a[2:]
            pts=' '.join(f'({xx:.6f} {yy:.6f})' for xx,yy in [(x,y),(u,y),(u,v),(x,v)])
            expr+=['(= (logand (cdr (assoc 70 ent)) 1) 1)',f"""(equal (mapcar 'cdr (vl-remove-if-not '(lambda (z) (= (car z) 10)) ent)) '({pts}) 0.00001)"""]
        else:
            expr.append(f"(equal (cdr (assoc 10 ent)) '({x:.6f} {y:.6f} 0.0) 0.00001)")
            if kind=='line':expr.append(f"(equal (cdr (assoc 11 ent)) '({a[2]:.6f} {a[3]:.6f} 0.0) 0.00001)")
            else:expr.append(f'(equal (cdr (assoc 40 ent)) {a[2]:.6f} 0.00001)')
        checks.append(f'(progn (setq ent (entget (handent "{hd}"))) (if (and {" ".join(expr)}) (princ "\\nDS-OK:{hd}")) (princ))')
    log=execute('reopen',[*checks,'_.QUIT','_Y'])
    if re.findall(r'^DS-OK:([a-fA-F0-9]+)',log,re.M)!=handles or not re.search(r'^DS-UNITS:4\b',log,re.M):
        raise RuntimeError('DWG verification failed; see reopen.log')
    (job/'preview.svg').write_text(svg,encoding='utf8')
    return dict(ok=True,host='autocad',reloaded=True,units='mm',verified_entities=len(handles),layers=sorted(set(x[0] for x in data['entities'])),file=drawing.name)
if __name__=='__main__':
    try: print(json.dumps(run(Path(sys.argv[1]).resolve(strict=True))))
    except Exception as e:print(json.dumps(dict(ok=False,error=str(e))));sys.exit(1)
