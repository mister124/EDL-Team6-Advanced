"""Post-IK feedforward candidate. Pure calculations, no servo access.

The nominal reference advances independently of the adjusted reference.
A gravity or friction offset is never integrated into the next IK target.
"""
import math
import numpy as np
import mujoco as mj
from edl_advanced.env import JOINTS


def soda_correction(config):
    """Create private FK state. Do not touch the policy, cached model or ROS."""
    from edl_advanced.env import AdvancedEnv
    from .approach02_calibration import SodaArmXY
    env = AdvancedEnv()
    try:
        SodaArmXY().apply(env)
        return ArmCorrection(env, config)
    except Exception:
        env.close()
        raise


class ArmCorrection:
    def __init__(self, env, config):
        self.env = env
        self.model = env.model
        self.data = mj.MjData(self.model)
        names = tuple(JOINTS)
        if tuple(config["joint_names"]) != names or names[-1] != "gripper":
            raise ValueError("joint order mismatch")
        def vector(key):
            return np.array([config[key][n] for n in names], dtype=float)
        self.sign = vector("sign")
        self.zero = vector("zero_offset_rad")
        self.velocity = vector("max_vel_rad_s")
        self.hz = float(config["control_hz"])
        self.scale = float(config["feetech"]["ticks_per_rev"]) / (2 * math.pi)
        self.center = int(config["feetech"]["center_tick"])
        self.dofs = self.model.jnt_dofadr[self.model.actuator_trnid[env.actuators[:5], 0]]
        self.kp = self.model.actuator_gainprm[env.actuators[:5], 0].copy()
        ranges = vector("limit_rad")
        self.lo = np.maximum(ranges[:, 0], env.bounds[:, 0])
        self.hi = np.minimum(ranges[:, 1], env.bounds[:, 1])
        if (not np.isfinite(np.r_[self.lo,self.hi,self.velocity,self.zero,self.kp,self.hz,self.scale]).all()
                or not np.all(abs(self.sign)==1) or min(self.hz,self.scale,*self.velocity,*self.kp)<=0
                or np.any(self.lo>=self.hi) or np.any(self.model.body_gravcomp)
                or not np.allclose(self.kp,-self.model.actuator_biasprm[env.actuators[:5],1])):
            raise ValueError("unsupported model or driver configuration")
        self.step = self.velocity/self.hz

    def _checked(self, q):
        q = np.asarray(q, dtype=float)
        if q.shape!=(6,) or not np.isfinite(q).all() or np.any(q<self.lo) or np.any(q>self.hi):
            raise ValueError("invalid joint reference")
        return q

    def quantize(self, q):
        q = self._checked(q)
        ticks = np.rint(self.center+(q-self.zero)*self.sign*self.scale)
        actual = (ticks-self.center)/self.scale*self.sign+self.zero
        ticks += self.sign*((actual<self.lo).astype(int)-(actual>self.hi).astype(int))
        actual = self._checked((ticks-self.center)/self.scale*self.sign+self.zero)
        return ticks.astype(int), actual

    def checked_step(self, nominal, goal, previous):
        ref, candidate = self.advance(nominal, goal, previous)
        original, _ = self.quantize(ref)
        corrected, _ = self.quantize(candidate)
        delta = corrected - original
        if (np.max(abs(delta)) > 1 or delta[-1] != 0 or
                np.any(abs(candidate - previous) > self.step + 1e-12)):
            raise ValueError("correction exceeds one tick or rate limit")
        return ref, candidate, delta

    def compare(self, joint, target):
        if not target["accepted"]:
            return {"status": "rejected", "reason": target["reason"]}
        msg = target["message"]
        if tuple(msg["name"]) != tuple(JOINTS):
            raise ValueError("unexpected IK joint order")
        nominal = previous = self._checked([joint["position"][joint["name"].index(n)] for n in JOINTS])
        goal = self._checked(msg["position"])
        count = int(np.ceil(max(abs(goal - nominal) / self.step))) + 2
        peak = np.zeros(6, dtype=int)
        for _ in range(count):
            nominal, previous, delta = self.checked_step(nominal, goal, previous)
            peak = np.maximum(peak, abs(delta))
        return {"status": "preview_only", "peak_tick_delta": peak.tolist(),
                "hold_tick_delta": delta.tolist(), "hold_delta_rad": (previous - nominal).tolist()}

    def advance(self, nominal, goal, previous, mode="gravity_friction"):
        if mode not in ("baseline","gravity","gravity_friction"):
            raise ValueError("unknown mode")
        nominal, goal, previous = map(self._checked,(nominal,goal,previous))
        if previous[-1] != nominal[-1]:
            raise ValueError("gripper reference mismatch")
        step = np.clip(goal-nominal, -self.step, self.step)
        ref = nominal+step
        d,m = self.data,self.model
        d.qpos[self.env.qadr] = ref
        d.qvel[:] = 0
        mj.mj_forward(m,d)
        v = step[:5]*self.hz
        grav = d.qfrc_bias[self.dofs].copy()
        drag = m.dof_damping[self.dofs]*v + m.dof_frictionloss[self.dofs]*np.tanh(v/.02)
        delta = np.zeros(6)
        if mode != "baseline":
            delta[:5] = (grav + (drag if mode=="gravity_friction" else 0))/self.kp
        # Limit the corrected stream independently, using its own last command.
        limited = np.clip(ref+delta,self.lo,self.hi)
        adjusted = previous+np.clip(limited-previous,-self.step,self.step)
        adjusted[-1] = ref[-1]
        self._checked(adjusted)
        return ref,adjusted

