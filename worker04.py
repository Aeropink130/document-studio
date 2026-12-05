"""One long-lived process per engine. Journal flushed after every document."""
import argparse,json,time,traceback,importlib.metadata as md,threading
from pathlib import Path
from adapters04 import initialize

def validate(tables):
    if not isinstance(tables,list) or any(not isinstance(t,list) or any(not isinstance(r,list) or any(not isinstance(c,(str,type(None))) for c in r) for r in t) for t in tables):raise ValueError('Invalid prediction shape')
    if sum(len(r) for t in tables for r in t)>100000:raise ValueError('Prediction too large')

def main():
    p=argparse.ArgumentParser();p.add_argument('engine');p.add_argument('inputs',type=Path);p.add_argument('journal',type=Path);p.add_argument('--threads',type=int,default=2);a=p.parse_args()
    cases=json.loads(a.inputs.read_text(encoding='utf8'))
    peak=[None]; stop=threading.Event()
    def sample():
        try:
            import psutil
            proc=psutil.Process()
            while not stop.is_set():
                rss=0
                for child in [proc]+proc.children(recursive=True):
                    try:rss+=child.memory_info().rss
                    except psutil.Error:pass
                peak[0]=max(peak[0] or 0,rss)
                stop.wait(.2)
        except Exception:pass
    threading.Thread(target=sample,daemon=True).start()
    with a.journal.open('x',encoding='utf8') as f:
        def emit(row):
            f.write(json.dumps({**row,'peak_sampled_rss_bytes':peak[0]},ensure_ascii=False,allow_nan=False)+'\n');f.flush()
        start=time.perf_counter()
        try:
            extract,config=initialize(a.engine,a.threads)
            emit({'event':'init','seconds':time.perf_counter()-start,'config':config,'versions':{d.metadata['Name']:d.version for d in md.distributions() if d.metadata['Name']}})
        except Exception as e:
            emit({'event':'init_error','error':f'{type(e).__name__}: {e}'[:2000]});traceback.print_exc();return 2
        for i,case in enumerate(cases,1):
            print(f'[{a.engine}] {i}/{len(cases)} {case["id"]}',flush=True)
            emit({'event':'start','id':case['id']});t=time.perf_counter()
            try:
                prediction=extract(Path(case['file']));validate(prediction)
                row={'status':'ok','prediction':prediction}
            except Exception as e:
                traceback.print_exc();row={'status':'error','prediction':[],'error':f'{type(e).__name__}: {e}'[:2000]}
            emit({'event':'case','id':case['id'],'seconds':time.perf_counter()-t,**row})
    return 0
if __name__=='__main__':raise SystemExit(main())
