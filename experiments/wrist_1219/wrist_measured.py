"""Supervised simulated demonstrations to initialize a wrist-first SAC candidate."""
from wrist_v3 import *
from wrist_demos import BASE as PAIRS, FaceTraining
from edl_advanced import env as engine
def generate_measured(e,case,roll=1.40,camera=None):
    a=np.load(PAIRS/"episodes"/(str(case["seed"])+".npz"))
    x=a["camera"]
    labels=a["applied"]
    lo,hi=e.bounds[:,0],e.bounds[:,1]
    q=lo+(x[:,:6]+1)*(hi-lo)/2
    e.reset(seed=case["seed"],options=case["options"])
    states=[]
    def simulate(cmd):
        if camera is not None:
            states.append((camera.render(e),e.data.qpos[e.qadr].copy(),e.previous_action.copy(),
                           e.data.time,np.clip(cmd,-.964,.964)))

        _,_,d,tr,info=e.step(np.clip(cmd,-.964,.964))
        return d or tr
    for i in range(16):
        u=np.array([*np.clip((np.array([.225,0.,.015])-e.data.site_xpos[e.eef])/np.array([.008,.008,.006])/max(1,13-i),-.65,.65), -e.data.qpos[e.qadr[3]]/.1/max(1,13-i),(roll-e.data.qpos[e.qadr[4]])/.098,.94])
        if simulate(u):return 'failed'
    for i,y in enumerate(labels[:40]):
        u=y.copy()
        if i<24:
            r=e.data.qpos[e.qadr[4]]
            target=max(roll,q[min(i+1,len(q)-1),4])
            u[4]=(target-r)/.098
            if i<10:u[5]=.94
        done=simulate(u)
        s=e._state()
        if s["both_jaws_loaded"] and not s["floor_contact"]:return states if camera is not None else "lift"
        if done:break
    return 'miss'

from edl_advanced.setdown_sensor import TopCamera, YawTracker

def collect(out,total):
    cfg=json.loads((BASE/"run_config.json").read_text())
    cases=[c for c in json.loads((PAIRS/"cases.json").read_text()) if not c["check"] and (PAIRS/"episodes"/(str(c['seed'])+'.npz')).exists()]
    np.random.default_rng(73658).shuffle(cases)
    with FaceTraining(config=cfg["config"],reward_variant="improved") as e:
        cam=TopCamera(e,cfg["camera"])
        try:
            n=0
            for k,case in enumerate(cases[:total]):
                start=np.array([-5.449219,-58.183594,87.802734,1.40625,1.230469,47.109375])
                engine.INITIAL=np.deg2rad(start)
                states=generate_measured(e,case,1.46,cam)
                if not isinstance(states,list):continue
                detections=cam.detect([s[0] for s in states])
                tracker=YawTracker()
                x=[];y=[]
                for (_,q,prev,t,cmd),det in zip(states,detections,strict=True):
                    obs,_=cam.observe(tracker,det,q,prev,t)
                    if obs is not None:x.append(obs);y.append(cmd)
                if len(x)>=len(states)*.9:
                    np.savez(out/f"demo_m{case['seed']}.npz",x=x,y=y)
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
