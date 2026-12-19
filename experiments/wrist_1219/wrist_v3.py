"""Wrist-first camera SAC experiment. Simulation only; no action override."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import os, argparse, json, hashlib
from functools import partial
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
os.environ["YOLO_CONFIG_DIR"]=str(Path(__file__).resolve().parent)
import numpy as np
import torch
from edl_advanced.vision_practice import FaceVisionPractice
from edl_advanced.vision_student import CameraSAC
from stable_baselines3.common.vec_env import SubprocVecEnv

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/"runs/fixed_final_student"
ZIP=BASE/"student_sac.zip"
SHA="ee06849a5c17b0d414b910ee4aae3d96611f6aefc50c62cd739eb2d25e7af92f"

def tilt(e):
    axis=e.data.xmat[e.model.site_bodyid[e.eef]].reshape(3,3)[:,0]
    return float(np.rad2deg(np.arcsin(np.clip(abs(axis[2]),0,1))))

class First(FaceVisionPractice):
    def sense(self,info):
        e=self.env
        det,=self.camera.detect([self.camera.render(e)])
        self.blind=det["count"]!=1 or det["yaw_rad"] is None
        return self.camera.observe(self.tracker,det,e.data.qpos[e.qadr],e.previous_action,info["elapsed_s"])

    def step(self,action):
        e=self.env
        approaching=self.phase=="approach"
        before=tilt(e)
        start=e.data.site_xpos[e.eef].copy()
        xy=e._state()["cube_xyz"][:2].copy()
        obs,r,done,trunc,info=super().step(action)
        after=tilt(e)
        if approaching:
            new=e.data.site_xpos[e.eef]
            forward=max(0.,np.linalg.norm(xy-start[:2])-np.linalg.norm(xy-new[:2]))
            fraction=np.clip((before-10.)/20.,0.,1.)
            # No time bonus for hovering. Retain the full grasp, carry and landing return.
            r+=.24*(before-after)-520.*fraction*forward
            r-=.12*(1-fraction)*abs(float(action[4]))
            r-=1.8*float(self.blind)
            r-=.8*fraction*max(0.,.45-float(action[5]))
        return obs,float(r),done,trunc,info

def worker(i):
    cfg=json.loads((BASE/"run_config.json").read_text())
    return First(cfg["config"],cfg["camera"],i)

def train(args,out):
    torch.set_num_threads(1)
    assert hashlib.sha256(ZIP.read_bytes()).hexdigest()==SHA
    vec=SubprocVecEnv([partial(worker,i) for i in range(4)],start_method="spawn")
    try:
        vec.seed(520001)
        m=CameraSAC.load(ZIP,env=vec,device="cuda",seed=520001,learning_rate=0.000004,
                         learning_starts=512,gradient_steps=4,train_freq=(8,"step"))
        m.actor.latent_pi.requires_grad_(False)
        m.wrist_v3=dict(parent=SHA,simulation_only=True,trial="wrist_first")
        m.num_timesteps=0
        assert m.replay_buffer.size()==0
        start=m._n_updates
        for j in range(args.steps//1024):
            m.learn(1024,reset_num_timesteps=False,log_interval=None)
            m.save(out/f"student_{m.num_timesteps}.zip")
            print("step",m.num_timesteps,"SAC updates",m._n_updates-start,flush=True)
    finally:
        vec.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--run-name",required=True)
    p.add_argument("--steps",type=int,default=6144)
    p.add_argument("--worker",action="store_true")
    p.add_argument("--dry-run",action="store_true")
    a=p.parse_args()
    if a.worker:
        out=ROOT/"runs"/a.run_name
        out.mkdir()
        train(a,out)
    else:
        from scripts.run_experiment import run_logged
        sys.exit(run_logged(p,a,[sys.executable,"-u",str(Path(__file__).resolve()),"--worker",*sys.argv[1:]],dict(mode="wrist_v3",workers=4,device="cuda")))
