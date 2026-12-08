"""Conservative PDFium recovery for damaged digital label/value grids."""
from statistics import median
from unicodedata import category
import re


def suspicious(text):
    return any(category(c) == 'Co' or c == '\ufffd' for c in text)


def _char_boxes(tp, height):
    boxes=[]
    for i in range(tp.count_chars()):
        c=tp.get_text_range(i,1)
        if not c.strip():
            continue
        l,b,r,u=tp.get_charbox(i)
        if r>l and u>b:
            boxes.append((l,height-u,r,height-b))
    return boxes


def _lines(tp, height, bbox, boxes):
    x0, top, x1, bottom = bbox
    chars=[b for b in boxes if x0 <= (b[0]+b[2])/2 <= x1
           and top <= (b[1]+b[3])/2 <= bottom]
    if not chars:
        return []
    h = median(b-y for _,y,_,b in chars)
    groups = []
    for box in sorted(chars, key=lambda b: ((b[1]+b[3])/2,b[0])):
        cy=(box[1]+box[3])/2
        if groups and abs(cy-median((b[1]+b[3])/2 for b in groups[-1])) <= h*.65:
            groups[-1].append(box)
        else:
            groups.append([box])
    lines=[]
    for group in groups:
        parts=[]
        for box in sorted(group):
            if parts and box[0]-parts[-1][2] <= max(15,h*2.5):
                p=parts[-1];p[0]=min(p[0],box[0]);p[1]=min(p[1],box[1]);p[2]=max(p[2],box[2]);p[3]=max(p[3],box[3])
            else:
                parts.append(list(box))
        cells=[]
        for l,y,r,b in parts:
            text=tp.get_text_bounded(l-.15,height-b-.15,r+.15,height-y+.15).strip()
            if not text or suspicious(text) or '\n' in text or '\r' in text:
                return None
            cells.append((text,[l,y,r,b]))
        lines.append(cells)
    return lines


def _number(s):
    return bool(re.fullmatch(r'[+\-−]?\d+(?:[.,]\d+)*%?',s))


def _recover(tp,height,bbox,limit,step,boxes):
    x0,top,x1,bottom=bbox
    lines=_lines(tp,height,(x0,top,x1,min(limit,bottom+step)),boxes)
    if not lines or len(lines)<2 or len(lines[0]) not in (1,2):
        return None
    header=lines[0]
    if any(_number(v) for v,_ in header):
        return None
    rows=[]; evidence=[]; prev=None; anchors=None
    def append(cells):
        rows.append([v for v,_ in cells]+['']*(2-len(cells)))
        evidence.append([{'bbox':b,'ocr_min_word_confidence':None} for _,b in cells]+[None]*(2-len(cells)))
    append(header)
    for cells in lines[1:]:
        if len(cells)!=2 or not _number(cells[1][0]):
            break
        a,b=cells[0][1],cells[1][1];cy=(a[1]+a[3])/2
        if b[0]-a[2] < max(15,(x1-x0)*.12):
            break
        if anchors is not None and (abs(a[0]-anchors[0])>4 or abs(b[2]-anchors[1])>4):
            break
        if prev is not None and not (.65*step<=cy-prev<=1.35*step):
            break
        if cy>bottom and prev is not None and prev>bottom:
            break
        anchors=(a[0],b[2]);prev=cy;append(cells)
    if len(rows)<2:
        return None
    # Never accept if there is an unconsumed line inside the original region.
    for cells in lines[len(rows):]:
        if min(b[1] for _,b in cells)<bottom:
            return None
    # A single-row card is only accepted if the original grid is itself
    # approximately one row high; do not mistake arbitrary fragments for tables.
    if len(rows)==2 and bottom-top>step*1.5:
        return None
    end=max(b['bbox'][3] for b in evidence[-1] if b)
    table={'rows':rows,'evidence':evidence,'method':'pdfium_recovered_grid',
           'review_required':True,'flags':['digital_text_recovered','geometry_reconstructed']}
    return table,(x0,top,x1,max(bottom,end))


def _preserves_clean_values(old,new):
    # Never discard a clean old value during reconciliation. Merged old cells
    # can match the joined recovered row, but not a fabricated substitution.
    norm=lambda s:' '.join(s.split())
    values={norm(v) for row in new for v in row if v}
    values.update(norm(' '.join(row)) for row in new)
    return all(norm(v) in values for row in old for v in row
               if v and v.strip() and not suspicious(v))


def recover_grids(page,pdfpage,grids):
    """Candidate replacements keyed by original grid bbox; upright pages only."""
    if page.rotation or pdfpage.get_rotation() or not grids or len(grids)>100:
        return {}
    if abs(page.width-pdfpage.get_width())>.5 or abs(page.height-pdfpage.get_height())>.5:
        return {}
    tp=pdfpage.get_textpage()
    try:
        if tp.count_chars()>100000 or suspicious(tp.get_text_range()):
            return {}
        chars=_char_boxes(tp,page.height)
        boxes=[tuple(g.bbox) for g in grids];result={}
        for g,box in zip(grids,boxes):
            old=g.extract()
            if not old or any(len(row)>2 for row in old):
                continue
            if not (any(suspicious(v or '') for row in old for v in row)
                    or any(len(row)<2 or not row[-1] for row in old)):
                continue
            x0,top,x1,bottom=box
            heights=[r.bbox[3]-r.bbox[1] for r in g.rows if r.bbox[3]-r.bbox[1]>=10]
            if not heights:
                continue
            step=median(heights)
            if step>80:
                continue
            limit=min([page.height]+[b[1] for b in boxes if b[1]>=bottom-1 and min(x1,b[2])-max(x0,b[0])>0])
            rec=_recover(tp,page.height,box,limit,step,chars)
            if rec and _preserves_clean_values(old,rec[0]['rows']):
                result[box]=rec
        return result
    finally:
        tp.close()
