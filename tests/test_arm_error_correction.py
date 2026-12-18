"""No hardware needed."""
import unittest
import numpy as np
from edl_advanced.env import AdvancedEnv,JOINTS
from edl_hardware.arm_error_correction import ArmCorrection
from edl_hardware.approach02_calibration import SodaArmXY


class ArmTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env=AdvancedEnv()
        SodaArmXY().apply(cls.env)
        cls.config=dict(joint_names=list(JOINTS),control_hz=30.,max_vel_rad_s=dict(zip(JOINTS,[.35,.35,.35,.45,.55,.60])),sign=dict.fromkeys(JOINTS,1),zero_offset_rad=dict.fromkeys(JOINTS,0.),limit_rad=dict(zip(JOINTS,np.array([[-1.91986,1.91986],[-1.74533,1.74533],[-1.69,1.69],[-1.65806,1.65806],[-2.74385,2.84121],[-.174533,1.74533]]))),feetech=dict(center_tick=2048,ticks_per_rev=4096))
        cls.ctl=ArmCorrection(cls.env,cls.config)
        cls.q=np.array([0.,-.767,1.515,0.,0.,.60])

    @classmethod
    def tearDownClass(cls):
        cls.env.close()

    def test_static_no_accumulation(self):
        c,q=self.ctl,self.q
        ref,a=c.advance(q,q,q)
        np.testing.assert_equal(ref,q)
        self.assertGreater(max(abs(a-q)),.00001)
        for mode in ('gravity','gravity_friction'):
            for _ in range(10):
                _,b=c.advance(q,q,a,mode)
                np.testing.assert_equal(a,b)

    def test_nonfinite(self):
        for x in [np.nan,np.inf,-2.]:
            q=self.q.copy()
            q[0]=x
            with self.assertRaises(ValueError): self.ctl.advance(self.q,q,self.q)

    def test_reversal_and_bounds(self):
        c=self.ctl
        ref=adj=self.q
        for goal in [c.lo,c.hi,self.q]:
            for _ in range(360):
                n,a=c.advance(ref,goal,adj)
                self.assertLessEqual(max(abs(a-adj)-c.step),1e-12)
                self.assertEqual(n[-1],a[-1])
                self.assertLessEqual(max(abs(c.quantize(a)[0]-c.quantize(n)[0])),1)
                ref,adj=n,a
            np.testing.assert_allclose(ref,goal,atol=1e-12)

    def test_rate_bound_baseline(self):
        c=self.ctl
        a,b=c.advance(self.q,c.lo,self.q,'baseline')
        np.testing.assert_allclose(a,self.q-c.step)
        np.testing.assert_equal(a,b)

    def test_drag_direction(self):
        c=self.ctl
        for s in [1,-1]:
            q=self.q.copy()
            q[1]+=s*.002
            _,a=c.advance(self.q,q,self.q,'gravity')
            _,b=c.advance(self.q,q,self.q)
            self.assertGreater(s*(b[1]-a[1]),0.)

    def test_model_unmodified(self):
        d=self.env.data
        q=d.qpos.copy()
        self.ctl.advance(self.q,self.q,self.q)
        np.testing.assert_equal(q,d.qpos)

    def test_refuse_joint_order(self):
        config=dict(self.config,joint_names=list(reversed(JOINTS)))
        with self.assertRaises(ValueError): ArmCorrection(self.env,config)

from types import SimpleNamespace as NS
from math import pi
from edl_hardware.guarded_arm_io import guarded_driver, OBSERVATION_HOLD, GRIPPER_TRANSITION


class FakeBus:
    def __init__(self):
        self.sent = []
        self.fail = False

    def write_positions(self, positions, *unused):
        if self.fail:
            raise IOError("simulated failed write")
        self.sent.append(list(positions))

    def rad_to_tick(self, name, value):
        return round(2048 + value * 4096 / (2*pi))

    def tick_to_rad(self, name, tick):
        return (tick - 2048) * 2*pi / 4096


class DryDriver:
    """Never construct a ROS node, service or serial connection."""
    def __init__(self, bus, config):
        self._bus, self._config = bus, config
        self._commanded = [0., -.767, 1.515, 0., 0., .60]
        self._measured = self._commanded.copy()
        self._targets = dict(zip(JOINTS,self._commanded))
        self._moving_to_target = self._torque_enabled = False
        self._last_write_time = 0.

    def create_publisher(self, *a):
        return NS(publish=lambda m:None)

    def get_clock(self):
        return NS(now=lambda:NS(nanoseconds=self.wall))

    def get_logger(self):
        return NS(warning=lambda m:None, info=lambda m:None, error=lambda m:None)

    def _read_and_publish(self):
        self._measured = self._commanded.copy()

    def _on_set_torque(self, request, response):
        self._torque_enabled = request.data
        return NS(success=True)

    def _on_target(self, message):
        self._targets.update(zip(message.name,message.position))
        self._moving_to_target=True

    def _control_step(self):
        if not self._torque_enabled:
            return
        goal=np.array([self._targets[n] for n in JOINTS])
        step=np.array([self._config.max_vel_rad_s[n] for n in JOINTS])/self._config.control_hz
        q=self._commanded+np.clip(goal-self._commanded,-step,step)
        try:
            self._bus.write_positions(q)
        except IOError:
            return
        self._commanded=q.tolist()
        self._moving_to_target=bool(max(abs(q-goal))>1e-9)


class IntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env=AdvancedEnv()
        SodaArmXY().apply(cls.env)
        cls.config=dict(joint_names=list(JOINTS),control_hz=30.,max_vel_rad_s=dict(zip(JOINTS,[.35,.35,.35,.45,.55,.60])),sign=dict.fromkeys(JOINTS,1),zero_offset_rad=dict.fromkeys(JOINTS,0.),limit_rad=dict(zip(JOINTS,np.array([[-1.91986,1.91986],[-1.74533,1.74533],[-1.69,1.69],[-1.65806,1.65806],[-2.74385,2.84121],[-.174533,1.74533]]))),feetech=dict(center_tick=2048,ticks_per_rev=4096))
        cls.config['heartbeat_hz']=10.
        cls.ctl=ArmCorrection(cls.env,cls.config)

    @classmethod
    def tearDownClass(cls):
        cls.env.close()

    def setUp(self):
        self.driver=guarded_driver(DryDriver, NS, steady_clock=lambda:1, correction=self.ctl)(
            FakeBus(),NS(**self.config))
        self.driver.wall=10**9
        self.driver._on_set_torque(NS(data=True),NS())
        self.driver._read_and_publish()
        self.goal=[.025,-.83,1.43,.037,.13,.4]

    def send(self, kind=''):
        d=self.driver
        d.wall+=1
        d._on_target(NS(header=NS(stamp=NS(sec=1,nanosec=d.wall-10**9),frame_id=kind),
                        name=[] if kind else list(JOINTS),position=[] if kind else self.goal.copy()))

    def test_no_offset_at_arm_or_hold(self):
        d=self.driver
        start=d._commanded.copy()
        d._control_step()
        self.assertEqual(start,d._commanded)
        self.send()
        d._control_step()
        self.send(OBSERVATION_HOLD)
        last=d._commanded.copy()
        d._control_step()
        self.assertEqual(last,d._commanded)
        self.assertIsNone(d._nominal)

    def test_transition_holds_arm(self):
        d=self.driver
        self.send()
        d._control_step()
        self.send(GRIPPER_TRANSITION)
        last=d._commanded.copy()
        d._control_step()
        self.assertEqual(last[:5],d._commanded[:5])
        self.assertLess(d._commanded[-1],last[-1])

    def test_no_advance_after_failed_write(self):
        d=self.driver
        self.send()
        last=d._commanded.copy()
        d._bus.fail=True
        d._control_step()
        self.assertEqual(last,d._nominal)
        self.assertEqual(last,d._commanded)
        d._on_set_torque(NS(data=False),NS())
        self.assertIsNone(d._nominal)

    def test_corrected_path(self):
        d=self.driver
        nominal=adj=d._commanded.copy()
        self.send()
        for _ in range(30):
            nominal,adj,_=self.ctl.checked_step(nominal,self.goal,adj)
            d._control_step()
            np.testing.assert_allclose(d._commanded,adj,rtol=0,atol=1e-12)
        self.assertFalse(d._moving_to_target)
        self.assertGreater(max(abs(adj-self.goal)),1e-6)
        self.assertEqual(d._commanded[-1],self.goal[-1])

    def test_invalid_target_latches(self):
        d=self.driver
        self.send()
        d._targets['elbow_flex']=float('nan')
        d._control_step()
        self.assertTrue(d._latched)
        self.assertEqual(d._bus.sent,[])

    def test_installed_course_step_with_fake_bus(self):
        try:
            from week09_mujoco_ros.arm_io import ArmIoNode
        except ImportError:
            self.skipTest("requires Jetson course environment")
        class ActualStep(DryDriver):
            _control_step=ArmIoNode._control_step
        d=guarded_driver(ActualStep, NS, steady_clock=lambda:1, correction=self.ctl)(
            FakeBus(),NS(**self.config))
        d.wall=10**9
        d._on_set_torque(NS(data=True),NS())
        d._read_and_publish()
        self.driver=d
        self.test_corrected_path()
        self.assertTrue(d._bus.sent)
        self.assertEqual(d._bus.sent[-1],d._commanded)

