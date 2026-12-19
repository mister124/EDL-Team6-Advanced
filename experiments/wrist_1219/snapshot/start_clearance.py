"""Static start and first-command collision probes on a separate MuJoCo data object."""
import math
import mujoco
import numpy as np

from edl_advanced.env import JOINTS
from .start_pose import NAMES, require_current


class StartClearance:
    def __init__(self, env):
        if tuple(JOINTS) != NAMES:
            raise ValueError("Unexpected simulator joint order")
        self.env = env
        self.data = mujoco.MjData(env.model)
        self.robot = np.array([i in env.robot_geoms for i in range(env.model.ngeom)])
        mujoco.mj_forward(env.model, self.data)
        self.surface = float(self.data.geom_xpos[env.floor, 2] + env.model.geom_size[env.floor, 2])

    @staticmethod
    def ordered(names, values):
        if len(names) != 6 or set(names) != set(NAMES):
            raise ValueError("START_BLOCKED missing or duplicate joints")
        mapping = dict(zip(names, values, strict=True))
        return np.asarray([mapping[n] for n in NAMES], dtype=float)

    def sample(self, q):
        env, data = self.env, self.data
        if not np.isfinite(q).all() or (q < env.bounds[:,0]).any() or (q > env.bounds[:,1]).any():
            raise ValueError("START_BLOCKED joint limit")
        data.qpos[env.qadr] = q
        mujoco.mj_forward(env.model, data)
        if data.ncon and self.robot[data.contact.geom].any():
            raise ValueError("START_BLOCKED model contact with robot")

    def check(self, names, values, *, cube=None, target=None, driver=None):
        require_current(names, values)
        start = self.ordered(names, values)
        addr = self.env.cube_qadr
        if cube is None:
            # No camera is consumed in the read-only pose diagnostic.
            self.data.qpos[addr:addr+7] = [2.,2.,1.,1.,0.,0.,0.]
        else:
            x,y = cube["center_xy_m"]
            yaw = cube["yaw_rad"]
            if not (.270 <= x <= .330 and abs(y) <= .060 and math.isfinite(yaw)):
                raise ValueError("START_BLOCKED cube outside workspace or yaw missing")
            self.data.qpos[addr:addr+7] = [x,y,self.surface+.0125,math.cos(yaw/2),0.,0.,math.sin(yaw/2)]
        self.sample(start)
        result = dict(model_start_clear=True)
        if target is not None:
            goal = self.ordered(target["name"], target["position"])
            # Reproduce the Week 9 per-joint velocity clamp, including midpoints.
            delta = goal-start
            step = np.array([driver["max_vel_rad_s"][n] for n in NAMES])/float(driver["control_hz"])
            if (not np.isfinite(step).all() or np.any(step <= 0.) or not np.isfinite(delta).all()):
                raise ValueError("START_BLOCKED invalid driver velocity or target")
            count = int(np.ceil(np.max(np.abs(delta)/step)))
            for i in range(1,count+1):
                a = start+np.clip(delta,-step*(i-1),step*(i-1))
                b = start+np.clip(delta,-step*i,step*i)
                self.sample((a+b)/2.)
                self.sample(b)
            result.update(model_first_target_clear=True, first_command_steps=count)
        return result
