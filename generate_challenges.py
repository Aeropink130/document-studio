"""Small second synthetic challenge set, separate from tuning fixtures."""
from pathlib import Path
import json
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from io import BytesIO
import pypdfium2 as pdfium
ROOT=Path(__file__).resolve().parent

def main():
    folder=ROOT/'challenges';folder.mkdir(exist_ok=True);cases=[]
    specs=[('wide5',[['SKU','Nombre','Unidad','Cantidad','Total'],['0009','Papel blanco','Caja','2','20,00'],['0010','Carpeta azul','Pieza','6','-12,50'],['0011','Tinta negra','Pieza','1','105,30']],[40,120,280,370,470],'left'),('narrow2',[['Code','Value'],['0004','19.50'],['0005','-200.00'],['0006','0.00']],[75,320],'left'),('right3',[['Ref','Count','Net'],['001','5','12.10'],['002','100','-999.00'],['003','20','0.00']],[65,315,510],'right'),('short2',[['ID','Amount'],['003','1.25']],[85,340],'left'),('prose',[],[],'left')]
    for name,rows,xs,align in specs:
        file=folder/(name+'_digital.pdf');c=Canvas(str(file),pagesize=(612,792),invariant=1);c.setFont('Helvetica-Bold',14);c.drawString(40,748,'SYNTHETIC CHALLENGE')
        c.setFont('Helvetica',10)
        if rows:
            for i,row in enumerate(rows):
                for j,val in enumerate(row):
                    if align=='right' and j>0:c.drawRightString(xs[j],650-i*23,val)
                    else:c.drawString(xs[j],650-i*23,val)
        else:
            for i,line in enumerate(['This page has no tables.','Ordinary running text continues here.','There are no structured records on this page.']):c.drawString(50,690-i*19,line)
        c.showPage();c.save();base={'id':name+'_digital','file':str(file.relative_to(ROOT)),'medium':'digital','layout':name,'tables':[rows] if rows else []};cases.append(base)
        if name in ('wide5','narrow2','right3'):
            doc=pdfium.PdfDocument(str(file));p=doc[0];b=p.render(scale=2);im=b.to_pil().convert('RGB');b.close();p.close();doc.close();buf=BytesIO();im.save(buf,format='JPEG',quality=85);buf.seek(0);scan=folder/(name+'_scan.pdf');c=Canvas(str(scan),pagesize=(612,792),invariant=1);c.drawImage(ImageReader(buf),0,0,612,792);c.showPage();c.save();cases.append({**base,'id':name+'_scan','file':str(scan.relative_to(ROOT)),'medium':'scan'})
    (ROOT/'challenge-manifest.json').write_text(json.dumps({'version':1,'cases':cases},indent=2,ensure_ascii=False)+'\n',encoding='utf8')
if __name__=='__main__':main()
