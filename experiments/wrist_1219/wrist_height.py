"""Read-only vertical clearance probe. No ROS or motor output."""
import numpy as np
import mujoco


class JawHeight:
    def __init__(self, env):
        self.env = env
        self.data = mujoco.MjData(env.model)
        mujoco.mj_forward(env.model, self.data)
        m = env.model
        self.surface = self.data.geom_xpos[env.floor, 2] + m.geom_size[env.floor, 2]
        self.groups = {}
        for name in ("gripper", "moving_jaw_so101_v1"):
            body = m.body(name).id
            verts = []
            for i in env.robot_geoms:
                if m.geom_bodyid[i] != body or not (m.geom_contype[i] or m.geom_conaffinity[i]):
                    continue
                if m.geom_type[i] != mujoco.mjtGeom.mjGEOM_MESH:
                    raise ValueError("Expected jaw collision meshes")
                mesh = m.geom_dataid[i]
                a = m.mesh_vertadr[mesh]
                local = m.mesh_vert[a:a+m.mesh_vertnum[mesh]]
                rot = np.empty(9)
                mujoco.mju_quat2Mat(rot, m.geom_quat[i])
                verts.append(local @ rot.reshape(3, 3).T + m.geom_pos[i])
            self.groups[name] = (body, np.concatenate(verts))

    def heights_mm(self, q):
        e, d = self.env, self.data
        q = np.asarray(q, dtype=float)
        if q.shape != (6,) or not np.isfinite(q).all():
            raise ValueError("Expected six finite joint positions in radians")
        d.qpos[e.qadr] = q
        mujoco.mj_kinematics(e.model, d)
        return {name: float(1000*(d.xpos[b,2] + (v @ d.xmat[b,6:9]).min() - self.surface))
                for name, (b, v) in self.groups.items()}
