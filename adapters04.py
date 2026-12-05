"""Adapters: raw predictions only. No ground truth is read here."""
from html.parser import HTMLParser
from pathlib import Path

MAX_CELLS = 100_000

class TableHTML(HTMLParser):
    """Preserve header rows and empty cells; merged cells anchor top-left."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows=[]; self.row=None; self.cell=None; self.span=(1,1); self.depth=0
    def handle_starttag(self, tag, attrs):
        if tag=='table':
            self.depth+=1
            if self.depth>1: raise ValueError('Nested HTML tables unsupported')
        elif tag=='tr':
            if self.row is not None: raise ValueError('Unclosed row')
            self.row=[]
        elif tag in ('td','th'):
            if self.row is None or self.cell is not None: raise ValueError('Invalid HTML cell')
            a=dict(attrs); self.span=tuple(int(a.get(k,1)) for k in ('rowspan','colspan'))
            if any(s<1 or s>100 for s in self.span): raise ValueError('Invalid span')
            self.cell=[]
        elif tag=='br' and self.cell is not None: self.cell.append('\n')
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ('td','th') and self.cell is not None:
            self.row.append((''.join(self.cell).strip(),*self.span)); self.cell=None
        elif tag=='tr' and self.row is not None:
            if self.cell is not None:raise ValueError('Unclosed HTML cell')
            self.rows.append(self.row);self.row=None
        elif tag=='table':self.depth-=1

def html_grid(html):
    p=TableHTML();p.feed(html);p.close()
    if not p.rows or p.cell is not None or p.row is not None:raise ValueError('Missing or malformed table rows')
    occupied={}; width=height=0
    for r,row in enumerate(p.rows):
        c=0
        for text,rs,cs in row:
            while (r,c) in occupied:c+=1
            for rr in range(r,r+rs):
                for cc in range(c,c+cs):
                    if (rr,cc) in occupied:raise ValueError('Overlapping HTML spans')
                    occupied[rr,cc]=text if (rr,cc)==(r,c) else ''
            width=max(width,c+cs);height=max(height,r+rs);c+=cs
            if width*height>MAX_CELLS:raise ValueError('Table too large')
    if not width:raise ValueError('Empty table')
    return [[occupied.get((r,c),'') for c in range(width)] for r in range(height)]

def docling_grid(data):
    nr,nc=data.num_rows,data.num_cols
    if nr<1 or nc<1 or nr*nc>MAX_CELLS:raise ValueError('Invalid Docling table dimensions')
    rows=[['']*nc for _ in range(nr)];seen=set()
    for cell in data.table_cells:
        r,c=cell.start_row_offset_idx,cell.start_col_offset_idx
        re,ce=cell.end_row_offset_idx,cell.end_col_offset_idx
        if not (0<=r<re<=nr and 0<=c<ce<=nc):raise ValueError('Invalid Docling cell offsets')
        for rr in range(r,re):
            for cc in range(c,ce):
                if (rr,cc) in seen:raise ValueError('Overlapping Docling cells')
                seen.add((rr,cc))
        rows[r][c]=cell.text
    return rows

def paddle_tables(value):
    """Read PP-StructureV3 JSON without using expected data or silently dropping tables."""
    if not isinstance(value,dict):raise ValueError('Invalid Paddle JSON result')
    payload=value.get('res',value)
    if not isinstance(payload,dict):raise ValueError('Invalid Paddle payload')
    settings=payload.get('model_settings',{})
    if not isinstance(settings,dict) or settings.get('use_table_recognition') is False:
        raise ValueError('Paddle table recognition disabled or malformed settings')
    if 'table_res_list' in payload:
        tables=payload['table_res_list']
        if not isinstance(tables,list):raise ValueError('Invalid Paddle table list')
        return [html_grid(t['pred_html']) for t in tables]
    # Some result serializers omit the list when no table is detected. Only
    # accept that case when the documented layout/parsing results support it.
    blocks=payload.get('parsing_res_list')
    layout=payload.get('layout_det_res')
    boxes=layout.get('boxes') if isinstance(layout,dict) else None
    if (not isinstance(blocks,list) or not isinstance(boxes,list)
        or any(not isinstance(b,dict) or not isinstance(b.get('block_label'),str) for b in blocks)
        or any(not isinstance(b,dict) or not isinstance(b.get('label'),str) for b in boxes)):
        raise ValueError('Paddle result missing table_res_list and valid layout evidence')
    # If layout parsing carries recognized HTML, preserve it. A table layout
    # without corresponding parsed HTML is an explicit failure, not no-table.
    parsed=[b for b in blocks if b['block_label'].lower()=='table']
    detected=[b for b in boxes if b['label'].lower()=='table']
    if parsed:
        if detected and len(detected)!=len(parsed):raise ValueError('Paddle table layout/parse count mismatch')
        return [html_grid(b['block_content']) for b in parsed]
    if detected:raise ValueError('Paddle detected tables but omitted recognized table data')
    return []

def initialize(name,threads):
    if name=='core':
        import pytesseract,shutil,os
        from engine import extract
        path=shutil.which('tesseract')
        if not path and os.name=='nt':
            for base in (os.environ.get('ProgramFiles',''),os.environ.get('LOCALAPPDATA','')):
                for suffix in ('Tesseract-OCR/tesseract.exe','Programs/Tesseract-OCR/tesseract.exe'):
                    candidate=Path(base)/suffix
                    if candidate.is_file():path=str(candidate);break
                if path:break
        if not path:raise RuntimeError('Tesseract 5 no encontrado. Instala eng y spa; consulta README.')
        pytesseract.pytesseract.tesseract_cmd=path
        langs=pytesseract.get_languages(config='')
        if not {'eng','spa'}<=set(langs):raise RuntimeError('Tesseract requiere eng y spa')
        return lambda file:[t['rows'] for t in extract(file,lang='eng+spa')['tables']],{'tesseract':str(pytesseract.get_tesseract_version()),'languages':['eng','spa'],'core_revision':'0.5-experimental-1'}
    if name=='paddle':
        from paddleocr import PPStructureV3
        opts=dict(device='cpu',cpu_threads=threads,use_doc_orientation_classify=False,use_doc_unwarping=False,use_textline_orientation=False,use_table_recognition=True,use_seal_recognition=False,use_formula_recognition=False,text_recognition_model_name='latin_PP-OCRv5_mobile_rec')
        pipeline=PPStructureV3(**opts)
        def predict(file):
            tables=[];pages=0
            for res in pipeline.predict(input=str(file)):
                pages+=1
                value=res.json
                tables.extend(paddle_tables(value))
            if not pages:raise ValueError('Paddle returned no page results')
            return tables
        return predict,opts
    if name=='docling':
        from docling.document_converter import DocumentConverter,PdfFormatOption
        from docling.datamodel.base_models import InputFormat,ConversionStatus
        from docling.datamodel.pipeline_options import PdfPipelineOptions,EasyOcrOptions,TableFormerMode
        from docling.datamodel.accelerator_options import AcceleratorOptions,AcceleratorDevice
        opts=PdfPipelineOptions(do_ocr=True,do_table_structure=True,enable_remote_services=False)
        opts.accelerator_options=AcceleratorOptions(num_threads=threads,device=AcceleratorDevice.CPU)
        opts.ocr_options=EasyOcrOptions(lang=['en','es'],use_gpu=False)
        opts.table_structure_options.mode=TableFormerMode.ACCURATE
        converter=DocumentConverter(format_options={InputFormat.PDF:PdfFormatOption(pipeline_options=opts)})
        def predict(file):
            result=converter.convert(file,raises_on_error=True)
            if result.status!=ConversionStatus.SUCCESS:raise RuntimeError(f'Docling status: {result.status}')
            return [docling_grid(t.data) for t in result.document.tables]
        return predict,{'device':'cpu','threads':threads,'ocr':'EasyOCR en/es','table_mode':'accurate','remote_services':False}
    raise ValueError(name)
