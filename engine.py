"""Experimental local table extraction; no fixture metadata used by the engine."""
from dataclasses import dataclass
from statistics import median
from pathlib import Path
import argparse,json
from math import isfinite

@dataclass
class Word:
    text: str
    x: float
    y: float
    right: float
    bottom: float
    confidence: float|None = None

def is_correspondence_block(rows):
    """Distinguish a two-role, unruled address block from a data table.

    Only suppress explicit complementary correspondence roles, not arbitrary
    short text tables or grids. Never change the source text.
    """
    if len(rows)!=2 or any(len(row)!=2 for row in rows):return False
    senders={'sender','remitente','expedidor','consignor','shipper','expéditeur'}
    recipients={'recipient','destinatario','consignee','addressee','destinataire'}
    labels=[' '.join(row[0].casefold().strip().rstrip(':').split()) for row in rows]
    return ((labels[0] in senders and labels[1] in recipients) or
            (labels[0] in recipients and labels[1] in senders))

def infer(words):
    if not words:return []
    if len(words)>20000:raise ValueError("Research word limit exceeded")
    if any(not all(isfinite(v) for v in (w.x,w.y,w.right,w.bottom)) or w.right<w.x or w.bottom<w.y for w in words):raise ValueError("Invalid word geometry")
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
    def map_row(segments,anchors):
        cells=['']*len(anchors);meta=[None]*len(anchors);used=set()
        for seg in segments:
            options=sorted((min(abs(seg[0].x-l),abs(seg[-1].right-r)),i)
                           for i,(l,r) in enumerate(anchors)
                           if not used or i>max(used))
            if not options or options[0][0]>h*.85:return None
            if len(options)>1 and options[1][0]-options[0][0]<h*.25:return None
            idx=options[0][1]
            used.add(idx);cells[idx]=' '.join(w.text for w in seg)
            conf=[w.confidence for w in seg if w.confidence is not None]
            meta[idx]={'bbox':[min(w.x for w in seg),min(w.y for w in seg),
                               max(w.right for w in seg),max(w.bottom for w in seg)],
                       'ocr_min_word_confidence':min(conf) if conf else None}
        return cells,meta,used

    def merge_evidence(first,second):
        a,b=first['bbox'],second['bbox']
        conf=[v for v in (first['ocr_min_word_confidence'],
                          second['ocr_min_word_confidence']) if v is not None]
        return {'bbox':[min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3])],
                'ocr_min_word_confidence':min(conf) if conf else None}

    def numeric_evidence(value):
        # A weak structural cue, never a correction or numeric coercion.
        return any(c.isdecimal() for c in value)

    candidates=[]
    for start,(y,segments) in enumerate(separated):
        if len(segments)<2:continue
        anchors=[(s[0].x,s[-1].right) for s in segments]
        if min(b[0]-a[0] for a,b in zip(anchors,anchors[1:]))<h*2:continue
        data=[];evidence=[];prev=None;stop=start;flags=[];last_was_continuation=False
        for line_idx in range(start,len(separated)):
            ry,ss=separated[line_idx]
            if prev is not None and ry-prev>h*5:break
            mapped=map_row(ss,anchors)
            if mapped is None:break
            cells,meta,used=mapped
            if len(used)<2:
                # A single inner-column fragment may continue the previous logical
                # row. Require a close baseline and a following aligned body row.
                if (len(anchors)<3 or len(used)!=1 or not data or
                    last_was_continuation or prev is None or ry-prev>h*1.8 or
                    line_idx+1>=len(separated)):break
                col=next(iter(used));last=len(anchors)-1
                next_y,next_segments=separated[line_idx+1]
                after=map_row(next_segments,anchors)
                if (col in (0,last) or not all(data[-1][i] for i in (0,col,last)) or
                    after is None or not {0,last}<=after[2] or
                    not (0<next_y-ry<=h*5) or
                    not any(numeric_evidence(data[-1][i]) and
                            numeric_evidence(after[0][i]) for i in (0,last)) or
                    numeric_evidence(cells[col])):break
                data[-1][col]+=' '+cells[col]
                evidence[-1][col]=merge_evidence(evidence[-1][col],meta[col])
                if 'multiline_cell_candidate' not in flags:flags.append('multiline_cell_candidate')
                prev=ry;stop=line_idx+1;last_was_continuation=True
                continue
            data.append(cells);evidence.append(meta);prev=ry;stop=line_idx+1
            last_was_continuation=False

        # Infer missing internal header cells from an immediately preceding
        # aligned text line, only with a stable multi-row numeric/text body.
        # This preserves the anchor cell; it does not invent a colspan.
        first_line=start
        if start>0 and len(anchors)>=3 and len(data)>=3:
            hy,hs=separated[start-1]
            header=map_row(hs,anchors)
            last=len(anchors)-1
            if (header is not None and 0<y-hy<=h*4 and
                len(header[2])==len(anchors)-1 and {0,last}<=header[2] and
                all(not numeric_evidence(v) for v in header[0]) and
                all(all(row) for row in data[:3]) and
                all(numeric_evidence(row[0]) and numeric_evidence(row[last])
                    for row in data[:3])):
                data.insert(0,header[0]);evidence.insert(0,header[1])
                first_line=start-1;flags.append('partial_header_candidate')

        short_ok=(len(data)==2 and all(all(row) for row in data) and min(b[0]-a[1] for a,b in zip(anchors,anchors[1:]))>=h*4)
        if short_ok and is_correspondence_block(data):continue
        if (len(data)>=3 or short_ok) and sum(bool(c) for row in data for c in row)>=len(data)*len(anchors)*.65:
            if short_ok:flags.append('short_table_candidate')
            candidates.append((first_line,stop,data,evidence,len(data)*len(anchors),flags))
    accepted=[]
    for c in sorted(candidates,key=lambda c:(-c[4],c[0])):
        if not any(c[0]<a[1] and a[0]<c[1] for a in accepted):accepted.append(c)
    return [{'rows':c[2],'evidence':c[3],'method':'aligned_words','review_required':True,'flags':c[5]} for c in sorted(accepted,key=lambda c:c[0])]

def ocr_words(page,lang,rotation=0):
    import cv2,numpy as np,pytesseract
    from PIL import Image
    width,height=page.get_size();scale=min(3.,4000/max(width,height),(12_000_000/(width*height))**.5)
    bitmap=page.render(scale=scale)
    try:gray=np.array(bitmap.to_pil().convert('L'))
    finally:bitmap.close()
    if rotation:
        gray=np.ascontiguousarray(np.rot90(gray,rotation//90))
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

def restore_rotation(tables,rotation,width,height):
    """Map normalized table evidence back to original page coordinates."""
    for table in tables:
        for row in table['evidence']:
            for cell in row:
                if cell is None:continue
                x,y,r,b=cell['bbox']
                cell['bbox']=([width-b,x,width-y,r] if rotation==90 else [y,height-r,b,height-x])
        table.setdefault('flags',[]).append(f'orientation_corrected_{rotation}')
    return tables

def scan_tables(page,lang):
    words=ocr_words(page,lang)
    found=infer(words)
    # Tiny low-confidence tokens can indicate sideways text.
    if words and median(w.confidence for w in words)<80 and sum(len(w.text)<=2 for w in words)/len(words)>.65:
        alternatives=[]
        for angle in (90,270):
            candidate=ocr_words(page,lang,angle)
            tables=infer(candidate)
            if candidate and tables:
                conf=median(w.confidence for w in candidate)
                if conf>=median(w.confidence for w in words)+12 and sum(len(w.text)>2 for w in candidate)>=5:
                    alternatives.append((conf,angle,tables))
        if alternatives:
            _,angle,found=max(alternatives,key=lambda item:item[0])
            found=restore_rotation(found,angle,*page.get_size())
    for table in found:table['method']='ocr_aligned_words'
    return found

def has_large_image(page):
    return any(max(0,min(page.width,i['x1'])-max(0,i['x0']))*max(0,min(page.height,i['bottom'])-max(0,i['top']))>=page.width*page.height*.5 for i in page.images)


def extract(path,lang='eng+spa',max_pages=20):
    import pdfplumber,pypdfium2 as pdfium
    if Path(path).stat().st_size>100*1024**2:raise ValueError('Research limit: 100 MiB')
    result=[];warnings=[]
    with pdfplumber.open(path) as doc:
        if len(doc.pages)>max_pages:raise ValueError('Research page limit exceeded')
        for idx,p in enumerate(doc.pages):
            raw=p.extract_words()
            if raw:
                from core07 import suspicious, recover_grids
                found=[]; accepted_boxes=[]
                grids=p.find_tables()
                recovered={}
                damaged=any(suspicious(w['text']) for w in raw)
                if damaged:
                    try:
                        pdf=pdfium.PdfDocument(str(path))
                        try:
                            page=pdf[idx]
                            try:recovered=recover_grids(p,page,grids)
                            finally:page.close()
                        finally:pdf.close()
                    except Exception:
                        # Recovery is optional; preserve the baseline result and
                        # expose the failure rather than losing the page.
                        warnings.append(f'Page {idx+1}: PDFium recovery failed; review original.')
                for tab in grids:
                    if tuple(tab.bbox) in recovered:
                        table,box=recovered[tuple(tab.bbox)]
                        accepted_boxes.append(box)
                        found.append(table)
                        continue
                    rows=tab.extract()
                    if len(rows)<2 or min(map(len,rows))<2:continue
                    accepted_boxes.append(tab.bbox)
                    found.append({'rows':[[v if v is not None else '' for v in r] for r in rows], 'evidence':[[{'bbox':list(b),'ocr_min_word_confidence':None} if b else None for b in row.cells] for row in tab.rows], 'method':'pdf_grid','review_required':True})
                remaining=[w for w in raw if not any(b[0]<=((w['x0']+w['x1'])/2)<=b[2] and b[1]<=((w['top']+w['bottom'])/2)<=b[3] for b in accepted_boxes)]
                found.extend(infer([Word(w['text'],w['x0'],w['top'],w['x1'],w['bottom']) for w in remaining]))
                if damaged and (not recovered or any(suspicious(v) for t in found for row in t['rows'] for v in row)):
                    warnings.append(f'Page {idx+1}: unresolved digital text encoding; review original.')
                # Preserve digital text when page rotation leaves vertical word geometry.
                if not found and p.rotation==90 and all(w.get('direction')=='ttb' for w in raw):
                    normalized=[Word(w['text'],w['top'],p.width-w['x1'],w['bottom'],p.width-w['x0']) for w in raw]
                    found=restore_rotation(infer(normalized),90,p.width,p.height)
            else:found=[]
            if not raw or (not found and has_large_image(p)):
                pdf=pdfium.PdfDocument(str(path))
                try:
                    page=pdf[idx]
                    try:found=scan_tables(page,lang)
                    finally:page.close()
                finally:pdf.close()
                if raw:
                    for t in found:t.setdefault('flags',[]).append('mixed_layer_ocr_fallback')
            if not found:warnings.append(f'Page {idx+1}: no supported table detected; review original.')
            def position(t):
                boxes=[c['bbox'] for row in t['evidence'] for c in row if c is not None]
                return min((b[1],b[0]) for b in boxes) if boxes else (0,0)
            for t in sorted(found,key=position):result.append({'page':idx+1,**t})
    return {'tables':result,'warnings':warnings,'experimental':True,'review_required':True}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pdf',type=Path);p.add_argument('--lang',default='eng+spa',choices=['eng','spa','eng+spa','spa+eng']);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if a.pdf.resolve()==a.out.resolve() or a.out.exists():p.error('Output must be a new file')
    data=extract(a.pdf,a.lang)
    with a.out.open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,indent=2);f.write('\n')
