"""Read-only 640x480 overhead jaw tracking. No servo, model or control writes."""
import cv2, numpy as np
import math,json,time,sys,os
from pathlib import Path
from collections import deque

def peaks(frame):
    if frame.shape != (480,640,3): raise ValueError("expected raw 640x480 BGR")
    b,g,r=cv2.split(frame.astype(np.int16))
    mask=((r-b>=10)&(r-b<47)&(g>125)&(g-b>=1)&(abs(g-r)<26)).astype(np.uint8)
    mask[:85]=0;mask[370:]=0;mask[:,:193]=0;mask[:,416:]=0
    mask=cv2.medianBlur(mask,3)
    n,lab,st,cent=cv2.connectedComponentsWithStats(mask)
    tips=[]
    for i,(x,y,w,h,area) in enumerate(st[1:],1):
        if area<95 or h<15 or y+h<127:continue
        sub=lab[y:y+h,x:x+w]==i
        z=h-1-sub[::-1].argmax(0)
        for k in range(w):
            v=z[k]
            if v<12 or v!=max(z[max(0,k-4):k+5]): continue
            around=np.where(z>=v-1)[0]
            around=around[abs(around-k)<=4]
            if k!=int(np.median(around)): continue
            # Require a narrow downward-pointing finger rather than a broad wrist edge.
            top=sub[v-10:v-2,max(0,k-7):k+8]
            if top.sum()<25: continue
            if k>0 and k<w-1 and sub[v-3:v+1,max(k-3,0):k+4].sum()<6:continue
            tips.append((int(x+k),int(y+v),int(i)))
    if not tips:return []
    bottom=max(t[1] for t in tips)
    return sorted([t for t in tips if bottom-t[1]<=32],key=lambda t:-t[1])

# Same unmodified top camera and board registration as calibrated/zero.
H=np.array([[-.00000417833782,-.00121259243,.517417129],
 [-.00160214212,.00000613591,.477937452],[.000021231791,-.00004674665,1.]])
F=np.array([[.990873727,-.000942394,-.00417941651],
            [-.000272667,.985948970,-.00819993004]])
def plane(uv):
    a,b,w=H@[*uv,1.]
    return [a/w,b/w]
def pixel(xy):
    u,v,w=np.linalg.solve(H,[*xy,1.])
    return [float(u/w),float(v/w)]
def board(xy):
    return F@[.54-xy[0],-xy[1],1.]*1000
def pair(frame):
    pts=[p for p in peaks(frame) if 212<=p[0]<=398 and 142<=p[1]<366]
    if len(pts)!=2:return None
    a,b=sorted(pts)
    if a[2]!=b[2] or not 8<=b[0]-a[0]<=53 or math.dist(a[:2],b[:2])>58:return None
    return [list(a[:2]),list(b[:2])]
class Tracker:
    def __init__(self):
        self.prev=None
    def detect(self,frame,raw,t):
        tips=pair(frame)
        row=dict(stamp_ns=t,tips_px=tips,cube_px=None,cube_board_mm=None,
                 jaw_mid_px=None,projected_gap_mm=None,status="tips_unresolved")
        if raw is not None and np.shape(raw)==(2,) and np.isfinite(raw).all():
            u,v=pixel(raw)
            if 130<=u<=485 and 90<=v<=395:
                row.update(cube_px=[u,v],cube_board_mm=board(raw).tolist())
        prev=self.prev
        self.prev=(t,tips) if tips else None
        if not tips:return row
        if not prev or not 0<t-prev[0]<=250000000 or max(math.dist(a,b) for a,b in zip(tips,prev[1]))>16:
            row['status']='unconfirmed_pair'
            return row
        uv=np.mean(tips,axis=0)
        row['jaw_mid_px']=uv.tolist()
        if row['cube_px'] is None:
            row['status']='cube_unavailable'
            return row
        # 2D board-plane projection only. No depth or pad contact inference.
        row.update(status='projected_only',projected_gap_mm=(board(raw)-board(plane(uv))).tolist())
        return row

def stamp(m):
    return m.header.stamp.sec*10**9+m.header.stamp.nanosec

def match(q,t,past=False):
    choices=[e for e in q if (not past or e[0]<=t) and abs(t-e[0])<= (100000000 if past else 50000000)]
    if not choices:return None
    ts,data=min(choices,key=lambda e:abs(e[0]-t))
    return dict(dt_ms=(ts-t)/1e6,rad=data)

class TargetJoin:
    """Associate logged policy outputs only with their exact source images."""
    def __init__(self,out):
        self.out=out
        self.targets={}
        self.rows=deque()

    def event(self,event):
        if event.get('status')!='target_sent' or event.get('motor_commands_sent') is not True:
            return
        try:
            t=event['camera_stamp_ns']
            msg=event['joint_target_preview']['message']
            names,values=msg['name'],msg['position']
            if (type(t)!=int or t<=0 or len(names)!=6 or len(set(names))!=6 or
                    len(values)!=6 or not np.isfinite(values).all()):
                return
            self.targets[t]=dict(camera_stamp_ns=t,source='run_log',rad=dict(zip(names,values)))
            if len(self.targets)>128:self.targets.pop(min(self.targets))
        except (KeyError,TypeError,ValueError):
            return

    def add(self,row):
        self.rows.append((time.monotonic(),row))

    def flush(self,final=False):
        while self.rows:
            start,row=self.rows[0]
            t=row['stamp_ns']
            if not final and t not in self.targets and time.monotonic()-start<.5:
                break
            self.rows.popleft()
            row['policy_target']=self.targets.pop(t,None)
            print(json.dumps(row,allow_nan=False),file=self.out,flush=True)

def live(active,join):
    import rclpy
    from sensor_msgs.msg import Image,JointState
    from std_msgs.msg import String
    from rclpy.qos import qos_profile_sensor_data as qos
    rclpy.init(args=[])
    node=rclpy.create_node('jaw_watch_read_only',enable_rosout=False,start_parameter_services=False)
    frames={};obs={};joints=deque(maxlen=300)
    counts={};tracker=Tracker();last=0
    def joint(m,buf):
        if len(m.name)==len(m.position)==6 and len(set(m.name))==6 and np.isfinite(m.position).all():
            buf.append((stamp(m),dict(zip(m.name,map(float,m.position)))))
    def image(m):
        if m.encoding not in ('rgb8','bgr8') or (m.width,m.height)!=(640,480):return
        ts=stamp(m)
        if ts<=last:return
        frames[ts]=m
        if len(frames)>45:frames.pop(min(frames))
    def observed(m):
        try:
            d=json.loads(m.data);t=int(d['stamp_ns'])
            if t<=last or d['frame_id']!='base_link':return
            obs[t]=(d['cubes'].get('cube1') or {}).get('board_xy_m')
            if len(obs)>45:obs.pop(min(obs))
        except (ValueError,TypeError,KeyError,AttributeError):return
    node.create_subscription(Image,'/top_cam',image,qos)
    node.create_subscription(String,'/project/board_observations',observed,qos)
    node.create_subscription(JointState,'/real/joint_states',lambda m:joint(m,joints),qos)
    print('watch ready',flush=True)
    try:
        while active() and rclpy.ok():
            join.flush()
            rclpy.spin_once(node,timeout_sec=.05)
            for t in sorted(frames.keys() & obs.keys()):
                if t<=last:continue
                m=frames.pop(t);raw=obs.pop(t)
                a=np.frombuffer(m.data,np.uint8).reshape(m.height,m.step)[:,:1920].reshape(480,640,3)
                row=tracker.detect(a if m.encoding=='bgr8' else a[:,:,::-1],raw,t)
                row.update(joint=match(joints,t),policy_target=None)
                join.add(row)
                key=row['status'];counts[key]=counts.get(key,0)+1
                last=t
                if counts[key]==1 or sum(counts.values())%20==0:print(key,row['projected_gap_mm'],flush=True)
                for buf in (frames,obs):
                    for k in list(buf):
                        if k<=last:del buf[k]
    except KeyboardInterrupt:pass
    finally:
        join.flush(final=True)
        print('summary',counts,'motor_commands_sent=false',flush=True)
        node.destroy_node()
        if rclpy.ok():rclpy.shutdown()
    if not counts:raise SystemExit("No same-stamp frames. Check /top_cam and YOLO /project/board_observations.")

def follow(parent, log, join):
    """side.sh execs the policy in-place. The policy may halt without exiting."""
    pending = b""
    def active():
        nonlocal pending
        data = log.read(131072)
        if data:
            lines = (pending + data).split(b"\n")
            pending = lines.pop()[-131072:]
            for line in lines:
                if b'"halted"' in line or b'"target_sent"' in line:
                    try:
                        event = json.loads(line)
                    except (ValueError, UnicodeError):
                        continue
                    if not isinstance(event,dict):continue
                    join.event(event)
                    if event.get('status') == 'halted':
                        return False
        return os.getppid() == parent
    return active

if __name__ == '__main__':
    import signal
    os.umask(0o077)
    signal.signal(signal.SIGINT,signal.default_int_handler)
    pid, source, destination = sys.argv[1:]
    cv2.setNumThreads(1)
    with open(source,'rb') as log, open(destination,'x') as out:
        join=TargetJoin(out)
        active=follow(int(pid), log, join)
        if active():
            live(active,join)

