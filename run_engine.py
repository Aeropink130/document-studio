"""Run the prototype on a manifest, retaining failures and per-case runtimes."""
import argparse,json,time,platform,subprocess
from pathlib import Path
from collections import defaultdict
from benchmark import measure
from importlib.metadata import version
ROOT=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest',type=Path,default=ROOT/'manifest.json');p.add_argument('--out',type=Path,required=True);p.add_argument('--engine',choices=['v02','v03'],default='v03');a=p.parse_args()
    if a.engine=='v02':from engine_v02 import extract
    else:from engine import extract
    if a.out.exists():p.error('Output already exists')
    cases=json.loads(a.manifest.read_text(encoding='utf8'))['cases'];results=[];groups=defaultdict(list)
    for case in cases:
        start=time.perf_counter();status='ok';error=None
        try:data=extract(ROOT/case['file']);actual=[t['rows'] for t in data['tables']]
        except Exception as e:data={};actual=[];status='error';error=f'{type(e).__name__}: {e}'
        row={'id':case['id'],'medium':case['medium'],'layout':case['layout'],'status':status,'error':error,'seconds':round(time.perf_counter()-start,3),**measure(case['tables'],actual),'prediction':actual,'details':data}
        results.append(row)
        for k in ('all',case['medium'],case['medium']+'/'+case['layout']):groups[k].append(row)
        print(row['id'],row['cell_accuracy'],row['seconds'],error or '',flush=True)
    summary={}
    for name,rs in groups.items():
        n=sum(r['compared_cells'] for r in rs);good=sum(r['correct_cells'] for r in rs)
        summary[name]={'cases':len(rs),'errors':sum(r['status']=='error' for r in rs),'exact_documents':sum(r['exact_document'] and r['status']=='ok' for r in rs),'correct_cells':good,'compared_cells':n,'cell_accuracy':round(good/n,4) if n else None,'seconds':round(sum(r['seconds'] for r in rs),3)}
    with a.out.open('x',encoding='utf8') as f:json.dump({'engine':'geometry + Tesseract '+a.engine,'platform':platform.platform(),'python':platform.python_version(),'packages':{k:version(k) for k in ['pdfplumber','pypdfium2','pytesseract','opencv-python-headless','Pillow']},'tesseract':subprocess.check_output(['tesseract','--version'],text=True).splitlines()[0],'summary':summary,'results':results},f,indent=2,ensure_ascii=False);f.write('\n')
    print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
