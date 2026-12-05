"""Run an isolated engine in CI. Preserve smoke results even if full is skipped."""
import argparse,json,platform,shutil,subprocess,sys
from pathlib import Path
from benchmark04 import ROOT,ENGINES,dump

def run_stage(engine,stage,out):
    before=set((ROOT/'resultados').glob('*'))
    args=[sys.executable,'benchmark04.py','--engines',engine,'--threads','2','--min-free-gib','10','--engine-minutes','180']
    args+=['--smoke'] if stage=='smoke' else ['--no-install']
    code=subprocess.call(args,cwd=ROOT)
    new=set((ROOT/'resultados').glob('*'))-before
    if len(new)==1:
        shutil.copytree(new.pop(),out/stage)
    return code

def main():
    p=argparse.ArgumentParser();p.add_argument('engine',choices=ENGINES);p.add_argument('--full',action='store_true');a=p.parse_args()
    out=ROOT/'cloud-output';out.mkdir(exist_ok=True)
    state={'engine':a.engine,'platform':platform.platform(),'python':platform.python_version(),'full_requested':a.full,'smoke_exit':None,'full_exit':None}
    try:
        state['smoke_exit']=run_stage(a.engine,'smoke',out)
        if state['smoke_exit']==0 and a.full:
            state['full_exit']=run_stage(a.engine,'full',out)
    finally:dump(out/'status.json',state)
    return 0 if state['smoke_exit']==0 and (not a.full or state['full_exit']==0) else 2
if __name__=='__main__':raise SystemExit(main())
