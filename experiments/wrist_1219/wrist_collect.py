"""Supervised simulated demonstrations to initialize a wrist-first SAC candidate."""
from wrist_v3 import *
from wrist_demos import generate, BASE as PAIRS, FaceTraining
from edl_advanced.setdown_sensor import TopCamera, YawTracker

def collect(out,total):
    cfg=json.loads((BASE/"run_config.json").read_text())
    cases=[c for c in json.loads((PAIRS/"cases.json").read_text()) if not c["check"] and (PAIRS/"episodes"/(str(c['seed'])+'.npz')).exists()]
    np.random.default_rng(4856).shuffle(cases)
    with FaceTraining(config=cfg["config"],reward_variant="improved") as e:
        cam=TopCamera(e,cfg["camera"])
        try:
            n=0
            for case in cases[:total]:
                states=generate(e,case,1.40,cam)
                if not isinstance(states,list):continue
                detections=cam.detect([s[0] for s in states])
                tracker=YawTracker()
                x=[];y=[]
                for (_,q,prev,t,cmd),det in zip(states,detections,strict=True):
                    obs,_=cam.observe(tracker,det,q,prev,t)
                    if obs is not None:x.append(obs);y.append(cmd)
                if len(x)>=len(states)*.9:
                    np.savez(out/f"demo_{case['seed']}.npz",x=x,y=y)
                    n+=1
                    if n%10==0:print("demo",n,flush=True)
        finally:cam.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--run-name",required=True)
    p.add_argument("--count",type=int,default=120)
    p.add_argument("--worker",action="store_true")
    p.add_argument("--dry-run",action="store_true")
    a=p.parse_args()
    if a.worker:
        out=ROOT/"runs"/a.run_name
        out.mkdir()
        collect(out,a.count)
    else:
        from scripts.run_experiment import run_logged
        sys.exit(run_logged(p,a,[sys.executable,"-u",str(Path(__file__).resolve()),"--worker",*sys.argv[1:]],dict(mode="wrist_demo",workers=1,device="cuda")))
