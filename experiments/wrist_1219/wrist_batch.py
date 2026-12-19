"""Short, time-bounded paired development probe with CUDA YOLO in batches."""
from wrist_eval import *
from edl_advanced.side_grasp import SideGeometry,PoseTrial
from edl_advanced.teacher_setdown import sample_frame
from edl_advanced.setdown_sensor import YawTracker
from edl_advanced.camera_command_guard import CameraCommandGuard
from contextlib import ExitStack
import math
class GripCheck:
    """Replay the local hardware transition in parallel, never driving the policy."""
    def __init__(self, stack):
        from snapshot import cube_pose_transition as tr
        from snapshot.held_cube_pose import HeldCubeEstimate
        self.tr = tr
        fk = HeldCubeEstimate([-.00259878,.00414439,.00011615])
        stack.callback(fk.close)
        self.state = tr.BlueCubePoseTransition(fk,.0125)
        self.air = []
        self.errors = []
        self.first = None
        self.failed = None

    def sample(self,e,t,d,s,f):
        q=e.data.qpos[e.qadr].tolist()
        air=f["opposing_tips"] and f["airborne"]
        if air:self.air.append(q[-1])
        if self.failed:return
        ns=round(t*1e9)
        if d["board_xy_m"] is None:
            self.state.observation_unavailable(ns)
            return
        try:
            xyz,_=self.state.update(dict(name=list(engine.JOINTS),position=q),ns,d,ns)
        except self.tr.CubeTransitionWaiting:
            return
        except ValueError as ex:
            self.failed=str(ex)
            return
        if self.state.phase=="held":
            if self.first is None:self.first=[round(t,2),int(f["opposing_tips"])]
            if air:self.errors.append(np.linalg.norm(np.asarray(xyz)-s["cube_xyz"])*1000)

    def report(self):
        return dict(first_held_contact=self.first,failed=self.failed,air_n=len(self.air),
                    air_rad= np.round(np.percentile(self.air,[0,50,100]),3).tolist() if self.air else [],
                    held_air_n=len(self.errors),fk_mm=np.round(np.percentile(self.errors,[50,95]),1).tolist() if self.errors else [])
STARTS=[[0.,-43.95,86.82,0.,0.,34.38],[.44,-44.03,87.80,.88,.44,34.80],[-5.449219,-58.183594,87.802734,1.40625,1.230469,47.109375]]
def probe(paths,seeds,limit,kind):
    torch.set_num_threads(1)
    cfg=json.loads((BASE/"run_config.json").read_text())
    actors=[CameraSAC.load(Path(p),device="cpu") for p in paths]
    with ExitStack() as stack:
        tasks=[stack.enter_context(Probe(config=cfg['config'],reward_variant="improved")) for _ in paths]
        camera=v.TopCamera(tasks[0],cfg["camera"])
        stack.callback(camera.close)
        orig=engine.INITIAL
        for index,seed in enumerate(seeds):
            which=2 if kind=="measured" else index%2
            options={"cube_pose":[.318,.025,np.deg2rad([24.,0.,-25.,40.][seed%4])]} if kind=="measured" else {}
            engine.INITIAL=np.deg2rad(STARTS[which])
            if kind=="jetson":
                engine.INITIAL=np.deg2rad([-4.306641,-59.326172,86.748047,10.195312,1.054688,57.216797])
                options={"cube_pose":[.3227,.0189,np.deg2rad([24.,0.,-25.,40.][seed%4])]}
            try:
                for e in tasks:
                    _,e.info=e.reset(seed=seed,options=options)
                    if e._state()['robot_contact'] or e.data.ncon: raise ValueError('invalid start')
                    e.geo=SideGeometry(e);e.score=PoseTrial();e.tracker=YawTracker()
                    e.guard=CameraCommandGuard(timeout_ns=250000000)
                    e.start=e.data.site_xpos[e.eef].copy()
                    e.done=False
                    if kind=="jetson":

                        e.check=GripCheck(stack)
                    e.res=dict(align_mm=None,first10_deg=None,top=25,blind=0,blocked=0)
            finally:engine.INITIAL=orig
            for k in range(limit):
                ids=[j for j,e in enumerate(tasks) if not e.done]
                if not ids:break
                imgs=[camera.render(tasks[j]) for j in ids]
                if k==0:assert all(np.array_equal(imgs[0],im) for im in imgs)
                for j,d in zip(ids,camera.detect(imgs),strict=True):
                    e=tasks[j]; s=e._state(); t=s["time_s"]
                    f=sample_frame(e,e.geo,e.score,s)
                    if kind=="jetson":e.check.sample(e,t,d,s,f)
                    if not e.score.grasp and e.data.qpos[e.qadr[-1]]>.35:
                        dx=float(e.data.site_xpos[e.eef][0]-e.start[0])*1e3
                        if tilt(e)<10 and e.res["align_mm"] is None:e.res["align_mm"]=round(dx,1)
                        if dx>=10 and e.res["first10_deg"] is None:e.res["first10_deg"]=round(tilt(e),1)
                        e.res["top"]=min(e.res["top"],int(f['tiles']))
                        e.res["blind"]+=int(d["count"]!=1 or d["yaw_rad"] is None)
                    obs,_=camera.observe(e.tracker,d,e.data.qpos[e.qadr].copy(),e.previous_action,t)
                    source=e.guard.update(round(t*1e9),obs is not None)
                    if source=="actor":
                        action=actors[j].predict(obs,deterministic=True)[0]
                        _,_,term,trunc,e.info=e.step(action)
                    else:
                        e.res['blocked']+=1
                        _,_,term,trunc,e.info=e.hold_last_setpoint()
                    e.done=term or trunc or source=="latched_hold"
            results=[]
            for e in tasks:
                sample_frame(e,e.geo,e.score,e._state())
                row=e.landing.report(e.trace.report(e.score.report(e.info)))
                if kind=="jetson":e.res.update(e.check.report())
                results.append(dict(e.res,grasp=int(e.score.grasp),lift=int(e.score.lift),place=int(row["physical_placement"]),safe=int(row["safe_landing_success"]),end=e.info["termination_reason"] or ("latched" if e.done else "cut")))
            print(seed,json.dumps(results),flush=True)
if __name__=="__main__":
    probe(sys.argv[5:],range(int(sys.argv[1]),int(sys.argv[1])+int(sys.argv[2])),int(sys.argv[3]),sys.argv[4])
