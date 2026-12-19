"""Simulation only. --camera checks visibility, --handoff probes v3 until grasp or rejection."""
import sys, json
from pathlib import Path
from wrist_eval import Probe, v, BASE

import numpy as np
from snapshot.start_clearance import StartClearance, NAMES

class PathCheck(StartClearance):

    def __init__(self, env):
        super().__init__(env)
        from wrist_height import JawHeight
        probe = JawHeight(env)
        self.fixed, self.vertices = probe.groups['gripper']
        reference = np.deg2rad([-10.371094, -5.009766, 69.785156, -26.191406, 64.951172, 32.34375])
        self.bias_mm = probe.heights_mm(reference)['gripper']
        if not 7.9 <= self.bias_mm <= 7.96:
            raise ValueError('Fixed jaw reference geometry differs')
        m = env.model
        self.ids = np.flatnonzero(self.robot & ((m.geom_contype != 0) | (m.geom_conaffinity != 0)))
        self.ids = np.array([g for g in self.ids if m.body(m.geom_bodyid[g]).name not in ('base', 'shoulder')])
        self.box = m.geom_aabb[self.ids]
        a = env.cube_qadr
        self.data.qpos[a:a + 7] = [2.0, 2.0, 1.0, 1.0, 0.0, 0.0, 0.0]

    def check_path(self, joint, goal, driver):
        q = self.ordered(joint['name'], joint['position'])
        delta = self.ordered(goal['name'], goal['position']) - q
        step = np.array([driver['max_vel_rad_s'][n] for n in NAMES]) / float(driver['control_hz'])
        if not (np.isfinite(step).all() and (step > 0).all() and np.isfinite(delta).all()):
            raise ValueError('Invalid driver path')
        count = int(np.ceil(np.max(np.abs(delta) / step)))
        if count > 100:
            raise ValueError('Unexpected target distance')
        gap = float('inf')
        for i in range(2 * count + 1):
            r = step * (i * 0.5)
            self.sample(q + np.clip(delta, -r, r))
            z = self.data.geom_xmat[self.ids, 6:9]
            low = self.data.geom_xpos[self.ids, 2] + (z * self.box[:, :3] - np.abs(z) * self.box[:, 3:]).sum(axis=1)
            height = float(low.min() - self.surface)
            if not np.isfinite(height) or height < 0.005:
                raise ValueError('Predicted board clearance below 5 mm')
            fixed_mm = 1000 * (self.data.xpos[self.fixed, 2] - self.surface + (self.vertices @ self.data.xmat[self.fixed, 6:9]).min()) - self.bias_mm
            if not np.isfinite(fixed_mm) or fixed_mm < 5:
                raise ValueError(f'Fixed jaw corrected clearance {fixed_mm:.2f} mm below 5 mm')
            gap = min(gap, height, fixed_mm / 1000)
        return round(1000 * gap, 2)
from scipy.optimize import least_squares
import mujoco

def main():
    from edl_advanced.env import load_config
    config = dict(config=load_config())
    if '--camera' in sys.argv:
        config = json.loads((BASE / 'run_config.json').read_text())
    e = Probe(config=config['config'], reward_variant='improved')
    m = e.model
    d = e.data
    g = PathCheck(e)
    rates = np.array([0.35, 0.35, 0.35, 0.45, 0.55, 0.6])
    driver = dict(max_vel_rad_s=dict(zip(NAMES, rates)), control_hz=30)
    start = np.deg2rad([-4.306641, -59.326172, 86.748047, 10.195312, 1.054688, 57.216797])
    xy = np.array([0.316827, 0.042263])

    def pts(q):
        d.qpos[e.qadr] = q
        mujoco.mj_forward(m, d)
        return d.site_xpos[[e.eef, e.tip]].copy()

    def solve(q, target, grip=0.57, roll=np.pi / 2):
        """Solve for fingertip midpoint and level jaws. No gripper closing."""

        def err(w):
            a, b = pts(np.r_[w, grip])
            return np.r_[((a + b) / 2 - target) * 1000, (a[2] - b[2]) * 750, (w[4] - roll) * 10, (w[:4] - q[:4]) * 0.3]
        lo, hi = e.bounds[:5].T
        x = least_squares(err, q[:5], bounds=(lo + 0.025, hi - 0.025), max_nfev=70)
        return np.r_[x.x, grip]

    def msg(q):
        return dict(name=NAMES, position=q)

    def check(q, w):
        return g.check_path(msg(q), msg(w), driver)
    cfg = json.loads(Path(__file__).with_name('response_v2.json').read_text())
    speed = rates * np.array(cfg['rate_ratio'])
    lag = np.rint(np.array(cfg['extra_delay_s']) / 0.002).astype(int)
    receipt = cfg['camera_to_receipt_s']
    actor = None
    if '--handoff' in sys.argv:
        import torch
        from stable_baselines3 import SAC
        from edl_advanced import observation
        from snapshot.bounded_ik import HardwareBoundedIK
        torch.set_num_threads(1)
        actor = SAC.load('runs/wrist_fit_04/student.zip', device='cpu').policy.actor.eval()
        ik = HardwareBoundedIK(config=config['config'], reward_variant='improved')

    def trial(plan, a, scale=0.65, camera=None, correct_z=False):
        """Return duration, minimum predicted clearance, midpoint error and jaw height difference in mm."""
        images = []
        touched = set()
        streak = peak = 0
        e.reset(seed=99, options={'cube_pose': [*xy, np.deg2rad(a)]})
        d.qpos[e.qadr] = start
        d.ctrl[e.actuators] = start
        mujoco.mj_forward(m, d)
        ts = [0.0]
        for q, w in zip(plan, plan[1:]):
            ts.append(ts[-1] + np.max(abs(w - q) / speed) / scale + 0.1)
        if ts[-1] + 1 > 30:
            return 'timeout'
        steps = int((ts[-1] + 1) * 500)
        handoff = steps
        if actor is not None:
            steps = 15000
            previous = np.zeros(6)
        history = np.tile(start, (steps, 1))
        issued = start.copy()
        target = start.copy()
        low = 999
        out = []
        received = start.copy()
        for k in range(steps):
            if k % 25 == 0:
                t = k * 0.002
                target = np.array([np.interp(t, ts, axis) for axis in np.array(plan).T])
                now = d.qpos[e.qadr].copy()
                if k >= handoff:
                    # Ideal board XY and yaw, live floor convention, no inferred held state.
                    state = e._state()
                    streak = streak + 1 if state['both_jaws_loaded'] else 0
                    peak = max(peak, streak)
                    if streak >= 3:
                        return ('bilateral load for three samples', t)
                    if now[-1] <= .25:
                        return ('gripper reached transition range', t, sorted(touched), peak)
                    state['cube_xyz'] = np.r_[xy, .0125]
                    if correct_z:
                        state['eef_xyz'] = state['eef_xyz'] - np.array([0., 0., g.bias_mm / 1000])
                    obs = observation.build(state, e.bounds, e.control, previous)
                    with torch.inference_mode():
                        previous = actor(torch.from_numpy(obs[None]), deterministic=True).numpy()[0].copy()
                    ik.data.qpos[ik.qadr] = now
                    mujoco.mj_forward(ik.model, ik.data)
                    target = ik._command(previous)
                    if ik.ik_rejected:
                        return ('IK rejected', t)
                try:
                    low = min(low, check(now, target))
                except ValueError as ex:
                    return ('blocked', round(t, 2), str(ex), sorted(touched), peak)
                if k < handoff and e._state()['robot_contact']:
                    return ('touch', round(t, 2))
                if camera is not None:
                    images.append(camera.render(e))
                out.append(target)
            n = int(np.floor((k * 0.002 - receipt) * 20))
            if n >= 0:
                received = out[n]
            if k * 30 // 500 != (k - 1) * 30 // 500:
                issued += np.clip(received - issued, -speed / 30, speed / 30)
            history[k] = issued
            d.ctrl[e.actuators] = history[np.maximum(0, k - lag), np.arange(6)]
            mujoco.mj_step(m, d)
            if d.ncon and any((i in e.robot_geoms for i in d.contact.geom.flatten())):
                pairs = {tuple(m.body(m.geom_bodyid[i]).name for i in pair)
                         for pair in d.contact.geom if any(i in e.robot_geoms for i in pair)}
                if k < handoff or any('object_cube' not in pair for pair in pairs):
                    return ('unexpected contact', k * 0.002, sorted(pairs))
                touched.update(pairs)
        if actor is not None:
            return ('time limit', sorted(touched), peak)
        if camera is not None:
            detections = [dt for i in range(0, len(images), 8) for dt in camera.detect(images[i:i + 8])]
            lost = [i for i, dt in enumerate(detections) if dt['count'] != 1 or dt['yaw_rad'] is None]
            print('missing cube or yaw', len(lost), '/', len(images), 'first', lost[:5])
        tip = d.site_xpos[[e.eef, e.tip]].copy()
        return (round(ts[-1] + 1, 2), low, np.round(1000 * (tip.mean(0) - np.r_[xy, g.surface + 0.0125 + 0.007931]), 2), round(1000 * abs(tip[0, 2] - tip[1, 2]), 2))

    def paths(z=0.021):
        """Compare direct, overhead and wrist-first paths for a fixed cube position."""
        up = solve(start, [0.25, 0.02, 0.07])
        above = solve(up, [*xy, 0.055])
        end = solve(above, [*xy, z])
        return [[start, end], [start, above, end], [start, up, above, end]]
    camera = None
    try:
        if '--camera' in sys.argv and actor is not None:
            raise ValueError('Run visibility and handoff probes separately')
        if '--camera' in sys.argv:
            camera = v.TopCamera(e, config['camera'])
        for a in [0, 24, -25, 40]:
            for shift in ([False, True] if actor is not None else [False]):
                print(a, shift, trial(paths(0.019)[2], a, 0.85, camera, shift), flush=True)
    finally:
        if camera is not None:
            camera.close()
        if actor is not None:
            ik.close()
        e.close()
if __name__ == '__main__':
    main()
