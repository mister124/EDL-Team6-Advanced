"""Soda blue cube. FK at a measured aperture and at the manual contact aperture."""
import numpy as np
import mujoco
from edl_advanced.env import JOINTS

# Blue cube, 9 static grips, 8 equally weighted board locations.
# Ridge fit in gripperframe, mm and mm/rad. Rotate the result exactly once.
LOCAL_MM = (-13.862562537233277, 14.91627494379379, -16.686907216704917)
ROLL_SLOPE = (-4.348782097525436, 13.187191367156439, -6.793831812256365)
CONTACT_RAD = 0.31753402
ROLL_RANGE = (-1.940485696675336, -1.4342720366730746)
OPEN_RANGE = (0.3083301383650139, 0.32520393)


def contact_offset(roll):
    # Saturate the fitted residual, not the wrist's physical FK rotation.
    bounded = min(max(float(roll), ROLL_RANGE[0]), ROLL_RANGE[1])
    return np.asarray(LOCAL_MM) + (bounded + 1.6) * np.asarray(ROLL_SLOPE)


def jaw_centers(env, data, local_mm):
    """Both sites use the same registered board frame; rotate the offset exactly once."""
    a, b = data.site_xpos[[env.eef,env.tip]]
    mid = (a+b)*.5
    rotation = data.site_xmat[env.eef].reshape(3,3)
    return mid, mid + rotation @ (np.asarray(local_mm,dtype=float)*.001)

def jaw_report(env, q, cube_xy, *, scratch=None):
    cube_xy = np.asarray(cube_xy, dtype=float)
    if cube_xy.shape != (2,) or not np.isfinite(cube_xy).all():
        raise ValueError("invalid board point")
    q = np.asarray(q,dtype=float)
    if (q.shape != (6,) or not np.isfinite(q).all() or
            np.any(q < env.bounds[:,0]) or np.any(q > env.bounds[:,1])):
        raise ValueError("unusable joint sample for jaw center")
    d = mujoco.MjData(env.model) if scratch is None else scratch
    if d is env.data:
        raise ValueError('jaw projection requires private FK data')
    d.qpos[env.qadr] = q
    mujoco.mj_forward(env.model,d)
    offset = contact_offset(q[4])
    mid, center = jaw_centers(env,d,offset)
    # Virtual contact at the measured aperture. Do not modify the simulated or real gripper.
    d.qpos[env.qadr[JOINTS.index("gripper")]] = CONTACT_RAD
    mujoco.mj_forward(env.model,d)
    _, predicted = jaw_centers(env,d,offset)
    # Median loaded cube centre in gripperframe, 12 approach02 simulations.
    ref = d.site_xpos[env.eef] + d.site_xmat[env.eef].reshape(3,3) @ (
        np.array([-3.38122472, 3.05352116, 13.69015211]) * .001)
    return dict(sim_contact_xy_m=ref[:2].tolist(),source="soda_jaw_9_roll_1218",local_mm=offset.tolist(),applied_to_policy=False,wrist_roll_deg=float(np.degrees(q[4])),gripper_rad=float(q[5]),
                tip_midpoint_m=mid.tolist(),center_xy_m=center[:2].tolist(),
                projected_contact_xy_m=predicted[:2].tolist(),
                cube_minus_contact_xy_mm=((np.array(cube_xy)-predicted[:2])*1000).tolist(),
                within_measured_roll=bool(ROLL_RANGE[0]<=q[4]<=ROLL_RANGE[1]),
                within_measured_opening=bool(OPEN_RANGE[0]<=q[5]<=OPEN_RANGE[1]),
                contact_reference_rad=CONTACT_RAD)

def jaw_policy_record(record, source, report, q):
    """Shift only the actor's board XY. Keep the camera, contact gates and IK frame intact."""
    name = record["cube_name"]
    board = record["board"]
    cube = board["cubes"][name]
    xy = np.asarray(cube["center_xy_m"], dtype=float)
    contact = np.asarray(report["projected_contact_xy_m"])
    sim = np.asarray(report["sim_contact_xy_m"])
    report.update(applied_to_policy=False, backward_shift_removed_mm=0., policy_shift_mm=[0.,0.], policy_xy_m=xy.tolist())
    if name != "cube1" or source != "board_before_grasp_estimate":
        report["policy_gate"] = "not_approach"
        return record
    if not np.isfinite([xy,contact,sim]).all() or not np.isfinite(q).all():
        raise ValueError("invalid contact projection")
    if not (.10 <= xy[0] <= .46 and abs(xy[1]) <= .18):
        raise ValueError("uncorrected cube outside workspace")
    # No extrapolation of the wrist fit. Fade at the boundaries and before contact.
    roll = min(q[4]-ROLL_RANGE[0], ROLL_RANGE[1]-q[4])
    distance = float(np.linalg.norm(contact-xy))
    gates = dict(roll=roll/.05, flex=min(q[3]+.92345643,.02300971-q[3])/.05,
                 aperture=(q[5]-OPEN_RANGE[1])/.08, distance=(.06-distance)/.025,
                 board_x=min(xy[0]-.27,.33-xy[0])/.005, board_y=(.06-abs(xy[1]))/.005)
    gate = min(gates,key=gates.get)
    weight = min(1.,float(gates[gate]))
    if weight <= 0:
        report["policy_gate"] = gate
        return record
    # policy_xy - simulated_contact == measured_xy - physical_contact before limiting.
    delta = sim-contact
    shift = delta * (weight * .003/max(.003,float(np.linalg.norm(delta))))
    # A centered manual grip showed up to 4 mm X registration error.
    # Fade only backward input shifts during closing. Never add forward travel.
    ahead = float(xy[0] - contact[0])
    fade = min(1., max(0., (ahead - .004) / .006),
               max(0., (.55 - q[5]) / .10))
    relief = -min(0., float(shift[0])) * fade
    shift[0] += relief
    report["backward_shift_removed_mm"] = 1000. * relief
    if not np.any(shift):
        report["policy_gate"] = "zero"
        return record
    corrected = (xy+shift).tolist()
    report.update(applied_to_policy=True, policy_gate="active",
                  policy_shift_mm=(1000*shift).tolist(), policy_xy_m=corrected)
    return {**record, "board":{**board, "cubes":{**board["cubes"],
            name:{**cube,"center_xy_m":corrected}}}}


def main():
    """Observe static joints even when a closed jaw blocks the normal policy preview."""
    import json
    import time
    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import JointState
    from std_msgs.msg import String
    from edl_advanced.env import AdvancedEnv
    from .approach02_calibration import Approach02Calibration, SodaArmXY

    env = AdvancedEnv()
    SodaArmXY().apply(env)
    scratch = mujoco.MjData(env.model)
    rclpy.init(args=[])
    node = rclpy.create_node('soda_jaw_read_only', enable_rosout=False, start_parameter_services=False)
    buf = {}
    def joints(m):
        if len(m.name) != len(m.position) or len(set(m.name)) != len(m.name):
            buf.pop('joint',None)
            return
        byname = dict(zip(m.name,m.position))
        if not set(JOINTS).issubset(byname):
            buf.pop('joint',None)
            return
        buf['joint'] = (m.header.stamp.sec*10**9+m.header.stamp.nanosec, [byname[k] for k in JOINTS])

    def seen(m):
        buf.pop('cam',None)
        try:
            obj=json.loads(m.data)
            x,y=obj["cubes"]["cube1"]["board_xy_m"]
            if obj['frame_id']=='base_link' and np.isfinite([x,y]).all():
                buf['cam']=(int(obj['stamp_ns']),Approach02Calibration().board_xy([.54-x,-y]))
        except (ValueError,KeyError,TypeError):
            return

    try:
        node.create_subscription(JointState,'/real/joint_states',joints,qos_profile_sensor_data)
        node.create_subscription(String,'/project/board_observations',seen,qos_profile_sensor_data)
        last=begin=node.get_clock().now().nanoseconds
        end=time.monotonic()+8
        count=0
        result=None
        while time.monotonic()<end and count<30:
            rclpy.spin_once(node,timeout_sec=.1)
            if not {'joint','cam'}.issubset(buf):
                continue
            tj,q=buf['joint']
            tc,xy=buf['cam']
            now=node.get_clock().now().nanoseconds
            if tc<=last or tj<=begin or max(tc,tj)>now or now-min(tc,tj)>350000000 or abs(tc-tj)>200000000:
                continue
            result=jaw_report(env,q,xy,scratch=scratch)
            count+=1
            last=tc
        print(json.dumps(dict(samples=count,motor_commands_sent=False,jaw_center=result),allow_nan=False))
        if not count:
            raise SystemExit("No usable synchronized joint and camera observations")
    finally:
        node.destroy_node()
        rclpy.shutdown()
        env.close()


if __name__=='__main__':
    main()

