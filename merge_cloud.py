"""Combine only matching corpus/mode reports; never hide failed/missing jobs."""
import json,sys,html,zipfile
from pathlib import Path
from benchmark04 import ENGINES,report,dump

def main():
    source,out=map(Path,sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
    status=[]
    for osname,stage in [('ubuntu-24.04','smoke'),('ubuntu-24.04','full'),('windows-2025','smoke')]:
        available=[]
        for e in ENGINES:
            root=source/f'{osname}-{e}';p=root/stage/'comparacion.json';state=root/'status.json'
            record={'os':osname,'mode':stage,'engine':e,'report_available':p.is_file(),'status':json.loads(state.read_text(encoding='utf8')) if state.is_file() else None}
            status.append(record)
            if p.is_file():
                d=json.loads(p.read_text(encoding='utf8'))
                if d['mode']!=stage or len(d['engines'])!=1 or d['engines'][0]['engine']!=e:raise ValueError('Unexpected artifact report')
                available.append(d)
        if not available:continue
        d=available[0].copy();keys=('schema_version','case_count','mode','corpus_sha256','threads')
        if any(any(other[k]!=d[k] for k in keys) for other in available):raise ValueError('Reports do not describe same corpus and mode')
        d['engines']=[]
        for other in available:
            engine=other['engines'][0].copy();engine['runner_platform']=other['platform'];engine['runner_python']=other['python'];d['engines'].append(engine)
        d['platform']=osname+' / independent hosted runners; timing not same physical machine'
        d['missing_engines']=[e for e in ENGINES if e not in [x['engine'] for x in d['engines']]]
        folder=out/f'{osname}-{stage}';folder.mkdir(exist_ok=True);report(folder,d)
    dump(out/'status.json',status)
    esc=lambda x:html.escape(str(x));rows=[]
    for r in status:
        state=r['status'] or {};exitcode=state.get('smoke_exit' if r['mode']=='smoke' else 'full_exit');rows.append('<tr>'+''.join('<td>'+esc(x)+'</td>' for x in (r['os'],r['mode'],r['engine'],'yes' if r['report_available'] else 'no',exitcode if exitcode is not None else 'not run / no status'))+'</tr>')
    (out/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>Document Studio CI results</title><h1>Document Studio Research Lab 0.4.1</h1><p>Independent GitHub-hosted runners. Exit 0 means all selected documents processed without exception, not 100% accuracy. Missing reports are not successes.</p><table border="1"><tr><th>Runner</th><th>Mode</th><th>Engine</th><th>Report</th><th>Exit</th></tr>'+''.join(rows)+'</table>'+''.join(f'<p><a href="{p.name}/reporte.html">{p.name}</a></p>' for p in sorted(out.iterdir()) if p.is_dir() and (p/'reporte.html').is_file()),encoding='utf8')
    with zipfile.ZipFile(out/'RESULTADOS-CI.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.rglob('*')):
            if p.is_file() and p.suffix!='.zip':z.write(p,p.relative_to(out))
if __name__=='__main__':main()
