"""Paired camera evaluation; no motor interface, no action substitution."""
from wrist_v3 import *
from edl_advanced import vision_evaluation as v
from edl_advanced import env as engine
from edl_advanced.face_landing import ObserveFace
from edl_advanced.setdown_camera_replay import CameraSetdown
import mujoco
class Probe(ObserveFace,CameraSetdown):
    pass

def measure(env,cam,actor,seed,options):
    row,frames=v.trial(env,cam,actor,seed,options)
    row=env.landing.report(row)
    start=None
    gaps=0
    first=None
    progress=None
    heights=[]
    for i,frame in enumerate(frames):
        if frame['q'][-1]<.35:break
        env.data.qpos[env.qadr]=frame['q']
        mujoco.mj_forward(env.model,env.data)
        pos=env.data.site_xpos[env.eef].copy()
        if start is None:start=pos
        if tilt(env)<10 and first is None:
            first=i
            progress=round(float((pos[0]-start[0])*1000),1)
        det=frame['sensor']
        gaps+=int(det["count"]!=1 or det["yaw_rad"] is None)
        heights.append(round(tilt(env),1))
    mins=row['phases'].get('approach',{}).get('min_visible_tiles',0)
    return dict(seed=seed,aligned=first,forward_mm=progress,tilt_step8=heights[min(8,len(heights)-1)] if heights else None,
                gaps=gaps,tiles=mins,grasp=row["opposing_grasp"],lift=row["side_lift"],place=row["physical_placement"],
                safe=row['safe_landing_success'],start=row['initial_bgr_sha256'],reason=row['physical_reason'])

if __name__=="__main__":
    torch.set_num_threads(1)
    config=json.loads((BASE/"run_config.json").read_text())
    models=[CameraSAC.load(Path(x),device="cpu") for x in sys.argv[3:]]
    with Probe(config=config["config"],reward_variant="improved") as e:
        camera=v.TopCamera(e,config["camera"])
        try:
            for i in range(int(sys.argv[2])):
                orig=engine.INITIAL
                if i%2:
                    engine.INITIAL=np.deg2rad([.44,-44.03,87.80,.88,.44,34.80])
                try:
                    rows=[measure(e,camera,m,int(sys.argv[1])+i,{}) for m in models]
                    assert len({r["start"] for r in rows})==1
                    print(json.dumps(rows,default=lambda x:x.item()),flush=True)
                finally:
                    engine.INITIAL=orig
        finally:
            camera.close()
