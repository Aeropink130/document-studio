"""Export research extraction JSON to an XLSX and/or static HTML review.
All extracted values are literal text, not formulas or guessed numeric types.
"""
import argparse, html, json, math
from pathlib import Path

MAX_CELL=32767

def check(data):
    if not isinstance(data,dict) or not isinstance(data.get('tables'),list) or not isinstance(data.get('warnings'),list):
        raise ValueError('Invalid extraction result')
    if any(not isinstance(w,str) for w in data['warnings']):raise ValueError('Invalid warning')
    for t in data['tables']:
        if not isinstance(t.get('page'),int) or t['page']<1 or not isinstance(t.get('method'),str):raise ValueError('Invalid page or method')
        rows=t.get('rows');ev=t.get('evidence')
        if not rows or len(rows)>1048576 or not ev or len(rows)!=len(ev):raise ValueError('Invalid table dimensions')
        n=len(rows[0]);
        if not 0<n<=16384:raise ValueError('Invalid column count')
        for row,meta in zip(rows,ev):
            if len(row)!=n or len(meta)!=n:raise ValueError('Nonrectangular table')
            for v,m in zip(row,meta):
                if not isinstance(v,str) or len(v.encode('utf-16-le'))//2>MAX_CELL:raise ValueError('Cell exceeds Excel text limits or is not a string')
                if m is not None:
                    b=m.get('bbox');c=m.get('ocr_min_word_confidence')
                    if not isinstance(b,list) or len(b)!=4 or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in b):raise ValueError('Invalid evidence')
                    if c is not None and (not isinstance(c,(int,float)) or not math.isfinite(c)):raise ValueError('Invalid confidence')
        if any(not isinstance(f,str) for f in t.get('flags',[])):raise ValueError('Invalid flag')

def write_new(path,writer):
    path=Path(path)
    # Exclusive creation: never replace a previous export, including via symlink.
    with path.open('xb') as handle:
        try:writer(handle)
        except BaseException:
            handle.close();path.unlink(missing_ok=True);raise

def xlsx(data,path):
    import xlsxwriter
    check(data)
    def build(handle):
        with xlsxwriter.Workbook(handle, {'strings_to_formulas':False,'strings_to_urls':False,'strings_to_numbers':False,'in_memory':True}) as wb:
            header=wb.add_format({'bold':True,'bg_color':'#3E2861','font_color':'white','text_wrap':True,'valign':'top'})
            body=wb.add_format({'num_format':'@','text_wrap':True,'valign':'top'})
            caution=wb.add_format({'num_format':'@','bg_color':'#FFF2D2','text_wrap':True,'valign':'top'})
            overview=wb.add_worksheet('Review');overview.set_column('A:A',24);overview.set_column('B:B',100,body)
            overview.write_string(0,0,'DOCUMENT STUDIO / RESEARCH',header);overview.write_string(1,0,'Review required');overview.write_string(1,1,'All values are text. Check every table against the original; blanks may be missing recognition. Do not use as verified financial data.',body)
            overview.write_string(2,0,'Tables');overview.write_number(2,1,len(data['tables']))
            line=4
            for w in data['warnings']:
                overview.write_string(line,0,'Page warning');overview.write_string(line,1,w[:MAX_CELL],caution);line+=1
            evidence=wb.add_worksheet('Evidence');evidence.freeze_panes(1,0);evidence.set_column('A:E',12);evidence.set_column('F:G',35);evidence.set_column('H:H',24)
            fields=['Table','Page','Row','Column','OCR confidence','Source box (PDF points)','Extracted text','Review flags'];evidence.write_row(0,0,fields,header);e=1
            for k,t in enumerate(data['tables'],1):
                sheet=wb.add_worksheet(f'Table {k:04d}');sheet.freeze_panes(1,0)
                sheet.set_column(0,len(t['rows'][0])-1,25,body)
                overview.write_string(line,0,f'Table {k:04d}');overview.write_string(line,1,f"Page {t['page']} | {t['method']} | "+', '.join(t.get('flags',[]) or ['review required']),body);line+=1
                for i,(row,meta) in enumerate(zip(t['rows'],t['evidence'])):
                    for j,(v,m) in enumerate(zip(row,meta)):
                        conf=m.get('ocr_min_word_confidence') if m else None
                        flags=(['missing evidence'] if m is None else [])+(['low OCR score'] if conf is not None and conf<80 else [])+t.get('flags',[])
                        if sheet.write_string(i,j,v,header if i==0 else caution if flags else body)!=0:raise ValueError('Cell write failed')
                        if e>=1048576:raise ValueError('Evidence sheet exceeds Excel row limit')
                        for col,val in enumerate((k,t['page'],i+1,j+1)):evidence.write_number(e,col,val)
                        if conf is not None:evidence.write_number(e,4,conf)
                        if m:evidence.write_string(e,5,', '.join(f'{a:.2f}' for a in m['bbox']))
                        evidence.write_string(e,6,v,body);evidence.write_string(e,7,', '.join(flags) or 'review required');e+=1
            if e>1:evidence.autofilter(0,0,e-1,7)
    write_new(path,build)

def review_html(data,path):
    check(data);esc=lambda x:html.escape(str(x),quote=True)
    blocks=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><title>Aeropink Document Studio | Review</title><style>body{background:#141218;color:#eeeaf4;font:16px system-ui,sans-serif;max-width:1100px;margin:36px auto;padding:0 20px}header,section{background:#201b29;border:1px solid #40354e;border-radius:12px;padding:24px;margin-bottom:20px}small{color:#b8aacb}h1,h2{margin:0 0 14px}h1{color:#c4b5fd}.warning{color:#ffd58d}.scroll{overflow:auto}table{border-collapse:collapse;width:100%}td,th{padding:12px;border:1px solid #50445e;text-align:left;vertical-align:top;white-space:pre-wrap;overflow-wrap:anywhere}th{background:#3e2861}.flag{background:#4a341e}.cellmeta{display:block;font-size:11px;margin-top:6px;color:#b9aacb}</style><header><small>AEROPINK / DOCUMENT STUDIO 0.3 · RESEARCH</small><h1>Extraction review</h1><p class="warning">Review required. All values are unverified text. Empty cells may be missing recognition; OCR scores are not probabilities of correctness. Source boxes use PDF points from the top-left.</p></header>']
    if data['warnings']:blocks.append('<section><h2>Page warnings</h2><ul>'+''.join('<li>'+esc(w)+'</li>' for w in data['warnings'])+'</ul></section>')
    for k,t in enumerate(data['tables'],1):
        blocks.append(f'<section><h2>Table {k} · Page {t["page"]}</h2><small>{esc(t["method"])} · {esc(", ".join(t.get("flags",[])) or "Review required")}</small><div class="scroll"><table>')
        for i,(row,meta) in enumerate(zip(t['rows'],t['evidence'])):
            blocks.append('<tr>')
            for v,m in zip(row,meta):
                conf=m.get('ocr_min_word_confidence') if m else None;tag='th' if i==0 else 'td';flag=m is None or (conf is not None and conf<80)
                label='No source evidence' if m is None else 'Box: '+', '.join(f'{a:.1f}' for a in m['bbox'])+(' | OCR: '+f'{conf:.1f}' if conf is not None else '')
                blocks.append(f'<{tag}'+(' class="flag"' if flag else '')+'>'+esc(v)+'<small class="cellmeta">'+esc(label)+f'</small></{tag}>')
            blocks.append('</tr>')
        blocks.append('</table></div></section>')
    if not data['tables']:blocks.append('<section>No supported table detected. Check the original document.</section>')
    blocks.append('</html>');write_new(path,lambda h:h.write(''.join(blocks).encode('utf8')))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('json',type=Path);p.add_argument('--xlsx',type=Path);p.add_argument('--html',type=Path);a=p.parse_args()
    outputs=[x for x in (a.xlsx,a.html) if x is not None]
    if not outputs or len({a.json.resolve(),*(x.resolve() for x in outputs)})!=len(outputs)+1 or any(x.exists() for x in outputs):p.error('Choose distinct, new output paths')
    data=json.loads(a.json.read_text(encoding='utf8'));check(data)
    if a.xlsx:xlsx(data,a.xlsx)
    if a.html:review_html(data,a.html)
if __name__=='__main__':main()
