"""Strict positional table benchmark, no network calls or OCR in the baseline."""
import argparse, json, platform, time, unicodedata
from pathlib import Path
from collections import defaultdict
from importlib.metadata import version
from itertools import zip_longest

ROOT=Path(__file__).resolve().parent
MISSING=object()

def normalize(value):
    if value is MISSING: return MISSING
    if value is None: return ''
    if not isinstance(value,str): raise ValueError('Cells must be strings or null, not coerced numbers')
    return ' '.join(unicodedata.normalize('NFC',value).split())

def measure(expected,actual):
    correct=total=0
    for et,at in zip_longest(expected,actual,fillvalue=[]):
        for er,ar in zip_longest(et,at,fillvalue=[]):
            for e,a in zip_longest(er,ar,fillvalue=MISSING):
                total+=1; correct+=normalize(e)==normalize(a)
    return {'correct_cells':correct,'compared_cells':total,'cell_accuracy':correct/total if total else None,
            'exact_document':expected==actual,'expected_tables':len(expected),'detected_tables':len(actual)}

def baseline(case):
    import pdfplumber
    with pdfplumber.open(ROOT/case['file']) as doc:
        return [table for page in doc.pages for table in page.extract_tables()]

def main():
    p=argparse.ArgumentParser(); p.add_argument('--predictions',type=Path,help='JSON mapping case ID to list of tables, each list of rows of string cells; missing cases are unattempted'); p.add_argument('--out',type=Path,required=True); args=p.parse_args()
    cases=json.loads((ROOT/'manifest.json').read_text(encoding='utf8'))['cases']
    predictions=json.loads(args.predictions.read_text(encoding='utf8')) if args.predictions else None
    if predictions is not None and (not isinstance(predictions,dict) or set(predictions)-{c['id'] for c in cases}): raise ValueError('Invalid prediction IDs')
    results=[]; groups=defaultdict(list)
    for case in cases:
        t=time.perf_counter(); error=None; status='ok'
        try:
            if predictions is not None and case['id'] not in predictions:
                status='unattempted'; actual=[]
            else: actual=baseline(case) if predictions is None else predictions[case['id']]
            if not isinstance(actual,list) or any(not isinstance(tab,list) or any(not isinstance(row,list) or any(not isinstance(cell,(str,type(None))) for cell in row) for row in tab) for tab in actual): raise ValueError('Invalid table shape or cell type')
        except Exception as e: actual=[]; status='error'; error=f'{type(e).__name__}: {e}'
        score=measure(case['tables'],actual)
        row={'id':case['id'],'medium':case['medium'],'layout':case['layout'],'lang':case['lang'],'status':status,'error':error,'seconds':round(time.perf_counter()-t,4) if predictions is None else None,**score,'prediction':actual}
        results.append(row)
        for g in ('all',case['medium'],case['medium']+'/'+case['layout']): groups[g].append(row)
    summary={}
    for name,rs in groups.items():
        n=sum(r['compared_cells'] for r in rs); good=sum(r['correct_cells'] for r in rs)
        summary[name]={'cases':len(rs),'attempted':sum(r['status']!='unattempted' for r in rs),'errors':sum(r['status']=='error' for r in rs),'exact_documents':sum(r['exact_document'] and r['status']=='ok' for r in rs),'correct_cells':good,'compared_cells':n,'cell_accuracy':round(good/n,4) if n else None}
    result={'engine':'external predictions' if predictions is not None else 'pdfplumber '+version('pdfplumber')+' default line-based extraction (no OCR)','platform':platform.platform(),'python':platform.python_version(),'summary':summary,'results':results}
    with args.out.open('x',encoding='utf8') as f: json.dump(result,f,indent=2,ensure_ascii=False); f.write('\n')
    print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
