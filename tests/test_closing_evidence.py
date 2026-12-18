import unittest
from edl_hardware.cube_pose_transition import (BlueCubePoseTransition, ClosingConflict,
    CubeTransitionWaiting, CubePosePending, ClosingEvidence)
from edl_hardware.approach02_calibration import Approach02Calibration, SodaArmXY
from edl_advanced.env import JOINTS
import numpy as np

class Fake:
    rotation=np.eye(3)
    def __call__(self,joint):return [.2903,.032,.0125]

class Tests(unittest.TestCase):
    def setUp(self):
        self.cal=Approach02Calibration(arm_xy=SodaArmXY())
        self.tr=BlueCubePoseTransition(Fake(),.0125,calibration=self.cal)
    def feed(self,t,g,x,y):
        from edl_hardware.approach02_calibration import BOARD_AFFINE
        mat=np.asarray(BOARD_AFFINE)
        raw=np.linalg.solve(mat[:,:2],np.array([x,y])/1000-mat[:,2])
        stamp=10**9+t*10**6
        return self.tr.update(dict(name=list(JOINTS),position=[0.]*5+[g]),stamp,
                              dict(board_xy_m=raw),stamp)
    def start(self):
        for t in (0,50,100,150,200):
            self.feed(t,.56,293.9,22.)
    def test_missed_grasp(self):
        self.start()
        with self.assertRaises(CubeTransitionWaiting):self.feed(650,.227,298.,30.7)
        with self.assertRaises(ClosingConflict) as e:self.feed(750,.227,300.4,32.9)
        self.assertGreater(e.exception.diagnostics['displacement_mm'],12)
        self.assertEqual(self.tr.phase,'lost')
        self.assertIsNone(self.cal.shift_m)
        with self.assertRaises(CubePosePending):self.feed(800,.226,293.9,22.)
    def test_stable(self):
        self.start()
        with self.assertRaises(CubeTransitionWaiting):self.feed(600,.229,294,22.1)
        self.assertEqual(self.feed(750,.227,294.1,22.3)[1],'held_cube_fk_estimate')
    def test_slow_closure(self):
        self.start()
        with self.assertRaises(CubeTransitionWaiting):self.feed(2600,.227,294,22.)
        self.assertEqual(self.feed(2753,.227,294,22.)[1],"held_cube_fk_estimate")
        self.assertEqual(self.tr.evidence.last_check["reference_age_ns"],2553000000)

    def test_no_expiry_but_preserve_order_and_displacement(self):
        e=ClosingEvidence()
        for t in (1,2,3):e.observe_open(t,[.3,0])
        for t in (2,3):
            with self.assertRaises(ClosingConflict):e.check(t,[.3,0],[.30,0])
        e.check(20_000_000_000,[.3,0],[.3,0])
        with self.assertRaises(ClosingConflict):e.check(20_000_000_001,[.32,0],[.30,0])

    def test_failed_attempt_not_reused(self):
        self.start()
        self.feed(300,.153,294,22.)
        self.feed(450,.327,294,22.)
        with self.assertRaises(CubeTransitionWaiting):self.feed(600,.227,294,22.)
        with self.assertRaisesRegex(ClosingConflict,"closed below"):self.feed(750,.227,294,22.)

    def test_full_reopening_collects_new_reference(self):
        self.start()
        self.feed(300,.153,294,22.)
        for t in (400,500,600):self.feed(t,.56,294,22.)
        with self.assertRaises(CubeTransitionWaiting):self.feed(800,.227,294,22.)
        self.assertEqual(self.feed(950,.227,294,22.)[1],"held_cube_fk_estimate")
    def test_duplicate(self):
        e=ClosingEvidence()
        for _ in range(5):e.observe_open(5,[.3,0])
        with self.assertRaises(ClosingConflict):e.check(100,[.3,0],[.3,0])
    def test_unstable_open(self):
        e=ClosingEvidence()
        for i,x in enumerate((.32,.30,.30)):e.observe_open(i,[x,0])
        with self.assertRaises(ClosingConflict):e.check(100,[.3,0],[.3,0])


    def test_motion_alone_is_insufficient(self):
        e=ClosingEvidence()
        for i in range(5):e.observe_open(i,[.29,0])
        e.check(100,[.307,.01],[.305,.012])
        e.check(101,[.291,.001],[.302,.01])
        with self.assertRaises(ClosingConflict):
            e.check(102,[.307,.01],[.295,.01])
