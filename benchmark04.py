"""Local CPU-only comparison of 100 synthetic PDF fixtures. Python 3.11 x64."""
import argparse,csv,datetime,hashlib,html,json,os,platform,shutil,statistics,struct,subprocess,sys,time,zipfile
from pathlib import Path
from benchmark import measure
ROOT=Path(__file__).resolve().parent
ENGINES=('core','paddle','docling')
LABELS={'core':'Core 0.5 experimental / Tesseract','paddle':'PaddleOCR PP-StructureV3 (textline orientation off)','docling':'Docling / EasyOCR'}
MANIFESTS=('manifest.json','challenge-manifest.json','extended-manifest.json')

def cases_load():
    cases=[];seen=set()
    for manifest in MANIFESTS:
        for c in json.loads((ROOT/manifest).read_text(encoding='utf8'))['cases']:
            path=(ROOT/c['file']).resolve()
            if not path.is_relative_to(ROOT) or not path.is_file() or c['id'] in seen:raise ValueError('Invalid corpus')
            seen.add(c['id']);cases.append({**c,'set':manifest,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    if len(cases)!=100:raise ValueError('Expected 100 fixtures')
    return cases

def dump(path,data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')

def journal_read(path):
    if not path.exists():return []
    rows=[]
    for line in path.read_bytes().splitlines(keepends=True):
        if not line.endswith(b'\n'):break
        rows.append(json.loads(line))
    return rows

def kill(proc):
    if proc.poll() is not None:return
    if os.name=='nt':subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
    else:
        import signal
        try:os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError:pass
    try:proc.wait(timeout=10)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()

def logged(cmd,log,env,timeout,journal=None,case_timeout=600):
    start=time.monotonic();last_event=start;n=0;active=False
    with log.open('a',encoding='utf8') as f:
        f.write('\nCOMMAND '+repr([str(x) for x in cmd])+'\n');f.flush()
        proc=subprocess.Popen([str(x) for x in cmd],cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT,start_new_session=os.name!='nt')
        try:
            while proc.poll() is None:
                if journal:
                    events=journal_read(journal)
                    for event in events[n:]:
                        last_event=time.monotonic()
                        if event['event']=='start':
                            active=True;print('  Procesando '+event['id'],flush=True)
                        elif event['event']=='case':active=False
                        elif event['event']=='init':print('  Motor inicializado.',flush=True)
                    n=len(events)
                if time.monotonic()-start>timeout or (active and time.monotonic()-last_event>case_timeout):
                    kill(proc);return 'timeout'
                time.sleep(.5)
            return 'ok' if proc.returncode==0 else f'exit_{proc.returncode}'
        finally:kill(proc)

def environment(engine,threads):
    env=os.environ.copy();cache=ROOT/'.cache04';cache.mkdir(exist_ok=True)
    for k in ('PYTHONPATH','PYTHONHOME','PIP_TARGET','PIP_PREFIX','PIP_USER'):env.pop(k,None)
    env.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8',PYTHONNOUSERSITE='1',PIP_DISABLE_PIP_VERSION_CHECK='1',PIP_NO_CACHE_DIR='1',OMP_NUM_THREADS=str(threads),OMP_THREAD_LIMIT=str(threads),MKL_NUM_THREADS=str(threads),OPENBLAS_NUM_THREADS=str(threads),CUDA_VISIBLE_DEVICES='',HF_HOME=str(cache/'huggingface'),EASYOCR_MODULE_PATH=str(cache/'easyocr'),PADDLE_PDX_CACHE_HOME=str(cache/'paddlex'),HF_HUB_DISABLE_TELEMETRY='1',DO_NOT_TRACK='1')
    return env

def run_engine(engine,cases,out,a):
    folder=out/engine;folder.mkdir();journal=folder/'journal.jsonl';log=folder/'worker.log';install_log=folder/'install.log';env=environment(engine,a.threads)
    venv=ROOT/('.venv04-'+engine);py=venv/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    if a.current_core and engine=='core':py=Path(sys.executable)
    start=time.monotonic();install_seconds=0;status='not_started';failure=None
    try:
        if not a.no_install and not (a.current_core and engine=='core'):
            print(f'[{engine}] Preparando dependencias (consulta {install_log.relative_to(ROOT)}).',flush=True)
            it=time.monotonic()
            if not py.exists():
                r=logged([sys.executable,'-m','venv',venv],install_log,env,300)
                if r!='ok':raise RuntimeError('venv: '+r)
            pip=[py,'-m','pip','install','--timeout','60','--retries','2']
            steps=[]
            if engine=='paddle':steps.append(pip+['paddlepaddle==3.2.0','--index-url','https://www.paddlepaddle.org.cn/packages/stable/cpu/'])
            if engine=='docling':steps.append(pip+['torch==2.8.0','torchvision==0.23.0','--index-url','https://download.pytorch.org/whl/cpu'])
            constraints=['-c',ROOT/'constraints-docling.txt'] if engine=='docling' else []
            steps.extend([pip+['--index-url','https://pypi.org/simple',*constraints,'-r',ROOT/f'requirements-{engine}.txt','psutil==7.2.2'],[py,'-m','pip','check']])
            for cmd in steps:
                r=logged(cmd,install_log,env,1800)
                if r!='ok':raise RuntimeError('Instalación/verificación: '+r)
            install_seconds=time.monotonic()-it
        if not py.exists():raise RuntimeError('Entorno no instalado. Ejecuta sin --no-install.')
        dump(folder/'inputs.json',[{'id':c['id'],'file':str(ROOT/c['file'])} for c in cases])
        print(f'[{engine}] Extracción CPU; la primera ejecución puede descargar modelos.',flush=True)
        status=logged([py,ROOT/'worker04.py',engine,folder/'inputs.json',journal,'--threads',a.threads],log,env,a.engine_minutes*60,journal,a.case_seconds)
    except Exception as exc:status='setup_error';failure=f'{type(exc).__name__}: {exc}';print(f'[{engine}] {failure}',flush=True)
    events=journal_read(journal);init=next((e for e in events if e['event']=='init'),None);init_error=next((e for e in events if e['event']=='init_error'),None)
    rows={e['id']:e for e in events if e['event']=='case'};started={e['id'] for e in events if e['event']=='start'};results=[]
    for c in cases:
        row=rows.get(c['id']);attempted=c['id'] in started
        s=row['status'] if row else ('interrupted' if attempted else 'not_run');prediction=row['prediction'] if row else []
        score=measure(c['tables'],prediction);score['exact_document']=s=='ok' and score['exact_document']
        results.append({k:c[k] for k in ('id','medium','layout','set','sha256') }|{'status':s,'seconds':row['seconds'] if row else None,'error':row.get('error') if row else None,'prediction':prediction,'expected':c['tables'],**score})
    peaks=[e['peak_sampled_rss_bytes'] for e in events if e.get('peak_sampled_rss_bytes') is not None]
    return {'engine':engine,'status':status,'failure':failure or (init_error or {}).get('error'),'initialized':init is not None,'initialization_seconds':(init or {}).get('seconds'),'config':(init or {}).get('config'),'versions':(init or {}).get('versions',{}),'install_seconds':install_seconds,'wall_seconds':time.monotonic()-start,'peak_sampled_rss_mib':max(peaks)/1048576 if peaks else None,'results':results}

def aggregate(rows,initialized):
    ok=[r for r in rows if r['status']=='ok'];times=[r['seconds'] for r in ok];den=sum(r['compared_cells'] for r in rows);good=sum(r['correct_cells'] for r in rows)
    no_table=[r for r in ok if not r['expected_tables']];ok_den=sum(r['compared_cells'] for r in ok)
    return {'total':len(rows),'ok':len(ok),'errors':sum(r['status']=='error' for r in rows),'interrupted':sum(r['status']=='interrupted' for r in rows),'not_run':sum(r['status']=='not_run' for r in rows),'cell_accuracy_all':good/den if initialized and den else None,'cell_accuracy_ok':sum(r['correct_cells'] for r in ok)/ok_den if ok_den else None,'correct_cells':good,'compared_cells':den,'exact_documents':sum(r['exact_document'] for r in rows),'false_positive_no_table':sum(r['detected_tables']>0 for r in no_table),'no_table_ok':len(no_table),'extraction_seconds_ok':sum(times) if times else None,'first_success_seconds':times[0] if times else None,'median_seconds_ok':statistics.median(times) if times else None}

def report(out,data):
    dump(out/'comparacion.json',data)
    with (out/'casos.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['engine','id','medium','layout','status','seconds','correct_cells','compared_cells','exact_document','expected_tables','detected_tables'])
        for e in data['engines']:
            for r in e['results']:w.writerow([e['engine']]+[r[k] for k in ('id','medium','layout','status','seconds','correct_cells','compared_cells','exact_document','expected_tables','detected_tables')])
    esc=lambda s:html.escape(str(s));pct=lambda n:'—' if n is None else f'{100*n:.2f}%';num=lambda n:'—' if n is None else f'{n:.2f}'
    def tr(xs):return '<tr>'+''.join('<td>'+esc(x)+'</td>' for x in xs)+'</tr>'
    rows='';groups='';details='';errors=''
    for e in data['engines']:
        s=e['summary']['all'];name=LABELS[e['engine']]
        rows+=tr([name,e['status'],f"{s['ok']}/{s['total']}",s['errors'],s['interrupted']+s['not_run'],pct(s['cell_accuracy_all']),pct(s['cell_accuracy_ok']),f"{s['exact_documents']}/{s['total']}",f"{s['false_positive_no_table']}/{s['no_table_ok']}",num(s['extraction_seconds_ok']),num(s['median_seconds_ok']),num(e['initialization_seconds']),num(s['first_success_seconds']),num(e['peak_sampled_rss_mib'])])
        for group,g in e['summary'].items():groups+=tr([name,group,f"{g['ok']}/{g['total']}",pct(g['cell_accuracy_all']),f"{g['exact_documents']}/{g['total']}"])
        if e['failure']:errors+=f'<p><strong>{esc(name)}</strong>: {esc(e["failure"])}</p>'
        for r in e['results']:
            details+=tr([name,r['id'],r['status'],f"{r['correct_cells']}/{r['compared_cells']}",num(r['seconds']),r['error'] or ''])
    page='''<!doctype html><html lang="es"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Document Studio 0.5 experimental | Comparación</title><style>body{font:15px system-ui;color:#24212a;background:#f8f7fa;margin:32px}main{max-width:1400px;margin:auto}h1{font-size:32px}h2{margin-top:32px}small{color:#625d70}section{overflow:auto;background:white;padding:16px;border:1px solid #e4ddec;border-radius:12px}table{border-collapse:collapse;width:100%}td,th{padding:9px 12px;text-align:left;border-bottom:1px solid #eee;vertical-align:top}th{background:#ede7f7}p{max-width:95ch}code{overflow-wrap:anywhere}</style><main><small>AEROPINK / DOCUMENT STUDIO RESEARCH LAB</small><h1>Comparación de motores · 0.5 experimental</h1>'''
    page+=f'<p>{esc(data["mode"])} · {data["case_count"]} documentos sintéticos · {data["threads"]} hilos configurados · {esc(data["platform"])}</p><p>CPU. Los errores y no ejecutados penalizan la precisión global si el motor se inicializó; motor no inicializado = sin puntuación. Precisión OK considera solo documentos procesados y no debe compararse sin cobertura. Celdas por posición, NFC y espacios normalizados; exactos sin normalización. RAM: máximo RSS muestreado del proceso y sus hijos, no pico exacto; puede contar memoria compartida. Primera inferencia puede incluir carga de modelos. No es una prueba comercial ni de documentos reales.</p><h2>Resumen</h2><section><table><thead><tr>'
    page+=''.join('<th>'+esc(x)+'</th>' for x in ['Motor','Estado','OK','Errores','Sin completar','Precisión global','Precisión OK','Exactos','Falsos positivos / sin tabla OK','Segundos OK','Mediana s','Inicialización s','Primera extracción OK s','RAM MiB'])+'</tr></thead><tbody>'+rows+'</tbody></table></section>'+errors
    page+='<h2>Por conjunto / medio</h2><section><table><thead><tr><th>Motor</th><th>Grupo</th><th>OK</th><th>Precisión global</th><th>Exactos</th></tr></thead><tbody>'+groups+'</tbody></table></section><h2>Detalle por documento</h2><section><table><thead><tr><th>Motor</th><th>ID</th><th>Estado</th><th>Celdas</th><th>Segundos</th><th>Error</th></tr></thead><tbody>'+details+'</tbody></table></section><p>Consulta comparacion.json para predicciones, referencia, configuración y versiones. Los logs locales pueden contener rutas personales. No se subió este reporte a ningún servicio por el script.</p></main></html>'
    (out/'reporte.html').write_text(page,encoding='utf8')
    # Share only reports, not installation/worker logs or inputs with absolute paths.
    with zipfile.ZipFile(out/'RESULTADOS-PARA-COMPARTIR.zip','w',zipfile.ZIP_DEFLATED) as z:
        for filename in ('comparacion.json','casos.csv','reporte.html'):z.write(out/filename,filename)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--engines',nargs='+',choices=ENGINES,default=list(ENGINES));p.add_argument('--smoke',action='store_true');p.add_argument('--no-install',action='store_true');p.add_argument('--threads',type=int,default=2,choices=[1,2,4]);p.add_argument('--engine-minutes',type=int,default=180);p.add_argument('--case-seconds',type=int,default=900);p.add_argument('--min-free-gib',type=float,default=15,help='Minimum free space for model installation, not a guarantee');p.add_argument('--current-core',action='store_true',help='Development only: use current Python for Core');a=p.parse_args()
    if a.engine_minutes<1 or a.case_seconds<1 or a.min_free_gib<1:p.error('Timeouts and minimum space must be positive')
    if len(set(a.engines))!=len(a.engines):p.error('Duplicate engine')
    if not a.current_core and (sys.version_info[:2]!=(3,11) or struct.calcsize('P')!=8):p.error('Use Python 3.11 x64')
    free=shutil.disk_usage(ROOT).free/1024**3
    if not a.no_install and any(e!='core' for e in a.engines) and free<a.min_free_gib:p.error(f'Only {free:.1f} GiB free. Free at least {a.min_free_gib:g} GiB before model installation (estimate, not guarantee).')
    cases=cases_load()
    if a.smoke:
        ids={'01_invoice_es_grid_digital','01_invoice_es_grid_scan','wide5_digital','wide5_scan','prose_digital','01_right_digital','09_rotated_scan','04_multipage_scan'};cases=[c for c in cases if c['id'] in ids]
        if len(cases)!=len(ids):raise RuntimeError('Smoke corpus mismatch')
    out=ROOT/'resultados'/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f');out.mkdir(parents=True,exist_ok=False)
    data={'schema_version':'0.4.1','platform':platform.platform(),'python':platform.python_version(),'logical_cpu_count':os.cpu_count(),'threads':a.threads,'mode':'smoke' if a.smoke else 'full','case_count':len(cases),'free_disk_gib_at_start':round(free,2),'corpus_sha256':hashlib.sha256(json.dumps([(c['id'],c['sha256'],c['tables']) for c in cases],ensure_ascii=False).encode()).hexdigest(),'engines':[]}
    print(f'Carpeta de resultados: {out}',flush=True)
    for engine in a.engines:
        e=run_engine(engine,cases,out,a);rs=e['results'];e['summary']={'all':aggregate(rs,e['initialized'])}
        for key in ('medium','set','layout'):
            for val in sorted({r[key] for r in rs}):e['summary'][key+'/'+val]=aggregate([r for r in rs if r[key]==val],e['initialized'])
        data['engines'].append(e);report(out,data)
    print(f'REPORTE: {out / "reporte.html"}\nCOMPARTIR: {out / "RESULTADOS-PARA-COMPARTIR.zip"}',flush=True)
    return 0 if all(e['summary']['all']['ok']==len(cases) and e['status']=='ok' for e in data['engines']) else 2
if __name__=='__main__':raise SystemExit(main())
