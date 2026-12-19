"""Offline wrist-first demonstration feasibility; never applied at policy inference."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import json, numpy as np
from edl_advanced.face_practice import FaceTraining
from edl_advanced.env import load_config
BASE=Path("runs/fixed_final_pairs")
def generate(e,case,roll=1.40,camera=None):
    a=np.load(BASE/"episodes"/(str(case["seed"])+".npz"))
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
        u=np.array([0.,0.,0.,0.,(roll-e.data.qpos[e.qadr[4]])/.098,.94])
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
if __name__=="__main__":
    from collections import Counter
    cases=[c for c in json.loads((BASE/"cases.json").read_text()) if not c["check"] and (BASE/"episodes"/(str(c['seed'])+'.npz')).exists()]
    with FaceTraining(config=load_config(),reward_variant="improved") as e:
        for roll in [1.48,1.40]:
            print(roll,Counter(generate(e,c,roll) for c in cases[::75]),flush=True)
