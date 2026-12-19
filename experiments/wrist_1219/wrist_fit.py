"""Refine a simulated SAC checkpoint on successful alignment demonstrations."""
from wrist_v3 import *
from edl_advanced.vision_distill import distill
def fit(out,folder,robust=False,extra=None):
    parent=ROOT/"runs/wrist_v3_01/student_6144.zip"
    m=CameraSAC.load(parent,device="cuda")
    m.actor.latent_pi.requires_grad_(True)
    rows=[]
    def add(x,y,loaded,placed,valid,student):
        n=len(x)
        rows.append(dict(camera=x.astype('f'),label=np.clip(y,-.964,.964).astype('f'),
                   loaded=loaded,placed=placed,check=np.full(n,valid),student=np.full(n,student)))
    demos=sorted(folder.glob("demo_*.npz"))
    if extra is not None:
        demos.extend(sorted(extra.glob("demo_*.npz")))
        assert any(p.parent==extra for p in demos)
    assert len(demos)>=12
    rng=np.random.default_rng(71219)
    for i,path in enumerate(demos):
        with np.load(path) as d:
            x,y=d["x"],d["y"]
        z=np.zeros(len(x),bool)
        check=(int(path.stem.split("_")[-1].lstrip("m"))%8==0) if extra else i%8==0
        add(x,y,z,z,check,True)
        if not check:
            if robust:
                # Decouple visible cube pose and action history from the early rotation.
                # Perturbation is for fitting only; no policy output is replaced in rollouts.
                for _ in range(2 if extra else 4):
                    xx=x[:14].copy()
                    xx[:,19:25]=np.clip(xx[:,19:25]+rng.normal(0,.13,(14,6)),-1,1)
                    xx[:,[0,1,2,3,5]]+=rng.normal(0,[.012,.025,.012,.022,.05],(14,5))
                    xx[:,6:9]+=rng.normal(0,.02,(14,3))
                    xx[:,25]+=rng.normal(0,.005,14)
                    add(np.clip(xx,-1,1),y[:14],z[:14],z[:14],False,True)
            for _ in range(2):
                noisy=x.copy()
                noisy[:,19:25]+=rng.normal(0,.04,(len(x),6))
                noisy[:,:6]+=rng.normal(0,.003,(len(x),6))
                add(np.clip(noisy,-1,1),y,z,z,False,True)
    pairs=ROOT/"runs/fixed_final_pairs"
    cases=json.loads((pairs/"cases.json").read_text())
    for case in cases[::5]:
        p=pairs/"episodes"/(str(case['seed'])+'.npz')
        if not p.is_file():continue
        with np.load(p) as d:
            start=np.flatnonzero(d["loaded"])
            if not len(start):continue
            k=max(0,int(start[0])-2)
            x=d['camera'][k:]
            y=m.predict(x,deterministic=True)[0]
            x[:,25]=np.minimum(1,x[:,25]+.8/15)
            add(x,y,d['loaded'][k:],d['placed'][k:],case["check"],False)
    data={k:torch.as_tensor(np.concatenate([row[k] for row in rows]),device='cuda') for k in rows[0]}
    print("training",len(demos),"demos",len(data['camera']),"samples",flush=True)
    r=distill(m.actor,data,912123,updates=5120 if robust else 3072,refine=True)
    m.wrist_v3.update(parent_sac=hashlib.sha256(parent.read_bytes()).hexdigest(),demos=[p.name for p in demos],
                      stage="demo_refinement",selected=r["selected"])
    m.actor.optimizer.state.clear()
    m.save(out/"student.zip")
    print(r["selected"],flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--run-name",required=True)
    p.add_argument("--demo",default="wrist_demo_01")
    p.add_argument("--extra")
    p.add_argument("--worker",action="store_true")
    p.add_argument("--robust",action="store_true")
    p.add_argument("--dry-run",action="store_true")
    a=p.parse_args()
    if a.worker:
        out=ROOT/"runs"/a.run_name
        out.mkdir()
        fit(out,ROOT/"runs"/a.demo,a.robust,ROOT/"runs"/a.extra if a.extra else None)
    else:
        from scripts.run_experiment import run_logged
        sys.exit(run_logged(p,a,[sys.executable,"-u",str(Path(__file__).resolve()),"--worker",*sys.argv[1:]],dict(mode="wrist_distill",workers=1,device="cuda")))
