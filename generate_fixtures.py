"""Generate synthetic one-page table PDFs and paired image-only scans."""
import json
from pathlib import Path
from io import BytesIO
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
import pypdfium2 as pdfium
from PIL import ImageFilter

ROOT=Path(__file__).resolve().parent
W,H=612,792

def make():
    fixtures=ROOT/'fixtures'; fixtures.mkdir(exist_ok=True)
    manifest=[]
    for i in range(12):
        es=i%2==0
        layout=['grid','borderless','horizontal'][i//4]
        kind=['invoice','statement','inventory'][i%3]
        headers=['Código','Concepto','Cantidad','Importe'] if es else ['Code','Description','Quantity','Amount']
        words=['Servicio','Material','Revisión','Envío','Licencia','Soporte'] if es else ['Service','Materials','Review','Shipping','License','Support']
        rows=[headers]
        for j in range(3+i%4):
            amount=(i+1)*17.35+j*3.25
            number=f'{amount:,.2f}' if not es else f'{amount:,.2f}'.replace(',','_').replace('.',',').replace('_','.')
            rows.append([f'{i+1:02}{j+1:03}', words[j],str(j+1), ('-' if j==2 else '')+number])
        if i%4==3: rows[2][1]=''
        stem=f'{i+1:02}_{kind}_{"es" if es else "en"}_{layout}'
        path=fixtures/(stem+'_digital.pdf')
        c=Canvas(str(path),pagesize=(W,H),invariant=1)
        c.setTitle('Synthetic benchmark: '+stem)
        c.setFont('Helvetica-Bold',17); c.drawString(54,738,'DOCUMENTO FICTICIO' if es else 'SYNTHETIC DOCUMENT')
        c.setFont('Helvetica',11); c.drawString(54,711,f'{kind.upper()} / TEST-{i+1:03}'); c.drawString(54,693,'Datos de prueba, no reales.' if es else 'Test data, not real records.')
        xs=[54,144,350,435,558]; top=650; dy=29
        c.setFillColorRGB(.91,.92,.94); c.rect(xs[0],top-dy,xs[-1]-xs[0],dy,fill=1,stroke=0); c.setFillColorRGB(0,0,0)
        for r,row in enumerate(rows):
            c.setFont('Helvetica-Bold' if r==0 else 'Helvetica',11)
            y=top-r*dy-18
            for k,value in enumerate(row): c.drawString(xs[k]+6,y,value)
        c.setStrokeColorRGB(.28,.32,.39); c.setLineWidth(.6)
        if layout!='borderless':
            for r in range(len(rows)+1): c.line(xs[0],top-r*dy,xs[-1],top-r*dy)
        if layout=='grid':
            for x in xs: c.line(x,top,x,top-len(rows)*dy)
        c.setFont('Helvetica',9); c.drawString(54,top-len(rows)*dy-28,'Fin de datos de prueba.' if es else 'End of test data.')
        c.showPage(); c.save()
        entry={'id':stem+'_digital','file':str(path.relative_to(ROOT)).replace('\\','/'),'kind':kind,'lang':'es' if es else 'en','layout':layout,'medium':'digital','tables':[rows]}
        manifest.append(entry)
        doc=pdfium.PdfDocument(str(path)); page=doc[0]; bitmap=page.render(scale=(150 if i%3==0 else 200)/72); im=bitmap.to_pil().convert('RGB'); bitmap.close(); page.close(); doc.close()
        if i%3==0: im=im.filter(ImageFilter.GaussianBlur(.65))
        buf=BytesIO(); im.save(buf,format='JPEG',quality=68 if i%3==0 else 90); buf.seek(0)
        scan=fixtures/(stem+'_scan.pdf'); c=Canvas(str(scan),pagesize=(W,H),invariant=1); c.drawImage(ImageReader(buf),0,0,W,H); c.showPage(); c.save()
        manifest.append({**entry,'id':stem+'_scan','file':str(scan.relative_to(ROOT)).replace('\\','/'),'medium':'scan','dpi':150 if i%3==0 else 200})
    (ROOT/'manifest.json').write_text(json.dumps({'version':1,'cases':manifest},ensure_ascii=False,indent=2)+'\n',encoding='utf8')

if __name__=='__main__': make()
