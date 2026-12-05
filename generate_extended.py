"""68 new synthetic documents for post-change evaluation, not external benchmark."""
from pathlib import Path
from io import BytesIO
import json
import pypdfium2 as pdfium
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from PIL import ImageFilter
ROOT=Path(__file__).resolve().parent

def draw_table(c,rows,xs,top,kind):
    dy=24
    if kind=='grid':
        for x in xs+[570]: c.line(x-4,top+12,x-4,top+12-len(rows)*dy)
        for i in range(len(rows)+1):c.line(xs[0]-4,top+12-i*dy,566,top+12-i*dy)
    for i,row in enumerate(rows):
        c.setFont('Helvetica-Bold' if i==0 else 'Helvetica',10)
        for j,t in enumerate(row):
            if kind=='right' and j>0:c.drawRightString(xs[j],top-i*dy,t)
            elif kind=='wrap' and i==1 and j==1:
                a,b=t.split(' ',1);c.drawString(xs[j],top-i*dy,a);c.drawString(xs[j],top-i*dy-11,b)
            else:c.drawString(xs[j],top-i*dy,t)

def main():
    folder=ROOT/'extended';folder.mkdir(exist_ok=True);cases=[]
    layouts=['right','short','multi','multipage','mixed','wrap','dense','prose','rotated','blur','merged','sparse','negative','grid','borderless','narrow','mixed_layer']
    for i in range(34):
        layout=layouts[i%len(layouts)];es=i%2==0;stem=f'{i+1:02}_{layout}';pdf=folder/(stem+'_digital.pdf');c=Canvas(str(pdf),pagesize=(612,792),invariant=1);expected=[]
        rows=[['Clave','Descripción','Total'] if es else ['Code','Description','Total']]+[[f'{i+1:02}{j:03}',('Papel reciclado' if es else 'Office supplies') if j==1 else ('Revisión' if es else 'Service'),f'{(-1 if j%2==0 else 1)*(i*19+j*3.25):.2f}'] for j in range(1,4+i%3)]
        if layout=='short':rows=rows[:2]
        if layout=='sparse':rows[2][1]=''
        if layout=='negative':rows[1][2]='-1.234,50' if es else '-1,234.50'
        if layout=='merged':rows[0]=['Code and description','','Total']
        if layout=='rotated': c.setPageRotation(90)
        c.setFont('Helvetica-Bold',14);c.drawString(38,750,'SYNTHETIC VALIDATION DOCUMENT')
        if layout=='prose':
            c.setFont('Helvetica',10)
            # Two aligned fields are intentionally NOT a table.
            for k,t in enumerate(['Sender','Recipient']):c.drawString(50,665-k*25,t);c.drawString(330,665-k*25,['Example Inc.','Test Company'][k])
        else:
            xs=[48,94,260] if layout=='dense' else [48,195,485] if layout=='right' else [48,160,455]
            if layout=='narrow':rows=[[r[0],r[-1]] for r in rows];xs=[75,430]
            draw_table(c,rows,xs,665,layout if layout in ('grid','right','wrap') else 'grid' if layout=='mixed' else 'left');expected.append(rows)
            if layout in ('multi','mixed','multipage'):
                if layout=='multipage':c.showPage()
                second=[['ID','Quantity'],['00001','12'],['00002','-3']];draw_table(c,second,[65,390],350 if layout!='multipage' else 660,'left');expected.append(second)
        c.showPage();c.save();base={'id':stem+'_digital','file':pdf.relative_to(ROOT).as_posix(),'medium':'digital','layout':layout,'tables':expected};cases.append(base)
        scan=folder/(stem+'_scan.pdf');out=Canvas(str(scan),pagesize=(612,792),invariant=1);doc=pdfium.PdfDocument(str(pdf))
        try:
            for page in doc:
                bitmap=page.render(scale=2);im=bitmap.to_pil().convert('RGB');bitmap.close();page.close()
                if layout=='blur':im=im.filter(ImageFilter.GaussianBlur(1.2))
                buf=BytesIO();im.save(buf,format='JPEG',quality=70 if layout=='blur' else 87);buf.seek(0)
                out.drawImage(ImageReader(buf),0,0,612,792)
                if layout=='mixed_layer':out.setFont('Helvetica',8);out.drawString(20,20,'Digital footer on scanned page')
                out.showPage()
        finally:doc.close()
        out.save();cases.append({**base,'id':stem+'_scan','file':scan.relative_to(ROOT).as_posix(),'medium':'scan'})
    (ROOT/'extended-manifest.json').write_text(json.dumps({'version':1,'cases':cases},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':main()
