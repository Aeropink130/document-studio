"""Experimental local table extraction; no fixture metadata used by the engine."""
from dataclasses import dataclass
from statistics import median
from pathlib import Path
import argparse,json

@dataclass
class Word:
    text: str
    x: float
    y: float
    right: float
    bottom: float
    confidence: float|None = None

def infer(words):
    if not words:return []
    h=median(w.bottom-w.y for w in words)
    if h<=0:return []
    rows=[]
    for w in sorted(words,key=lambda w:((w.y+w.bottom)/2,w.x)):
        cy=(w.y+w.bottom)/2
        if rows and abs(cy-rows[-1][0])<=h*.55:rows[-1][1].append(w)
        else:rows.append((cy,[w]))
    separated=[]
    for y,ws in rows:
        segments=[]
        for w in sorted(ws,key=lambda w:w.x):
            if segments and w.x-segments[-1][-1].right<=h*1.15:segments[-1].append(w)
            else:segments.append([w])
        separated.append((y,segments))
    candidates=[]
    for start,(y,segments) in enumerate(separated):
        if len(segments)<2:continue
        anchors=[s[0].x for s in segments]
        if min(b-a for a,b in zip(anchors,anchors[1:]))<h*2:continue
        data=[];evidence=[];prev=None
        for ry,ss in separated[start:]:
            if prev is not None and ry-prev>h*5:break
            cells=['']*len(anchors);meta=[None]*len(anchors);used=set();ok=True
            for seg in ss:
                idx=min(range(len(anchors)),key=lambda i:abs(seg[0].x-anchors[i]))
                if abs(seg[0].x-anchors[idx])>h*.85 or idx in used:ok=False;break
                used.add(idx);cells[idx]=' '.join(w.text for w in seg)
                conf=[w.confidence for w in seg if w.confidence is not None]
                meta[idx]={'bbox':[min(w.x for w in seg),min(w.y for w in seg),max(w.right for w in seg),max(w.bottom for w in seg)],'ocr_min_word_confidence':min(conf) if conf else None}
            if not ok or len(used)<2:break
            data.append(cells);evidence.append(meta);prev=ry
        if len(data)>=3 and sum(bool(c) for row in data for c in row)>=len(data)*len(anchors)*.65:candidates.append((start,start+len(data),data,evidence,len(data)*len(anchors)))
    accepted=[]
    for c in sorted(candidates,key=lambda c:(-c[-1],c[0])):
        if not any(c[0]<a[1] and a[0]<c[1] for a in accepted):accepted.append(c)
    return [{'rows':c[2],'evidence':c[3],'method':'aligned_words','review_required':True} for c in sorted(accepted,key=lambda c:c[0])]

def ocr_words(page,lang):
    import cv2,numpy as np,pytesseract
    from PIL import Image
    width,height=page.get_size();scale=min(3.,4000/max(width,height),(12_000_000/(width*height))**.5)
    bitmap=page.render(scale=scale)
    try:gray=np.array(bitmap.to_pil().convert('L'))
    finally:bitmap.close()
    inv=cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)[1]
    k=max(50,int(scale*35))
    horizontal=cv2.morphologyEx(inv,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(k,1)))
    vertical=cv2.morphologyEx(inv,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(1,k)))
    clean=gray.copy();clean[cv2.dilate(cv2.bitwise_or(horizontal,vertical),np.ones((3,3),np.uint8))>0]=255
    d=pytesseract.image_to_data(Image.fromarray(clean),lang=lang,config='--psm 6',output_type=pytesseract.Output.DICT,timeout=35)
    words=[]
    for i,t in enumerate(d['text']):
        if not t.strip():continue
        x,y,w,h=(float(d[k][i])/scale for k in ('left','top','width','height'))
        words.append(Word(t,x,y,x+w,y+h,float(d['conf'][i])))
    return words

def extract(path,lang='eng+spa',max_pages=20):
    import pdfplumber,pypdfium2 as pdfium
    if Path(path).stat().st_size>100*1024**2:raise ValueError('Research limit: 100 MiB')
    result=[];warnings=[]
    with pdfplumber.open(path) as doc:
        if len(doc.pages)>max_pages:raise ValueError('Research page limit exceeded')
        for idx,p in enumerate(doc.pages):
            raw=p.extract_words()
            if raw:
                found=[]
                for tab in p.find_tables():
                    rows=tab.extract()
                    if len(rows)<3 or min(map(len,rows))<2:continue
                    found.append({'rows':[[v if v is not None else '' for v in r] for r in rows], 'evidence':[[{'bbox':list(b),'ocr_min_word_confidence':None} if b else None for b in row.cells] for row in tab.rows], 'method':'pdf_grid','review_required':True})
                if not found:found=infer([Word(w['text'],w['x0'],w['top'],w['x1'],w['bottom']) for w in raw])
            else:
                pdf=pdfium.PdfDocument(str(path))
                try:
                    page=pdf[idx]
                    try:found=infer(ocr_words(page,lang))
                    finally:page.close()
                finally:pdf.close()
                for t in found:t['method']='ocr_aligned_words'
            if not found:warnings.append(f'Page {idx+1}: no supported table detected; review original.')
            for t in found:result.append({'page':idx+1,**t})
    return {'tables':result,'warnings':warnings,'experimental':True,'review_required':True}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pdf',type=Path);p.add_argument('--lang',default='eng+spa',choices=['eng','spa','eng+spa']);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if a.pdf.resolve()==a.out.resolve() or a.out.exists():p.error('Output must be a new file')
    data=extract(a.pdf,a.lang)
    with a.out.open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,indent=2);f.write('\n')
