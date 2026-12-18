"""Numerical checks for the non-actuating jaw projection."""
import unittest
import numpy as np
from edl_advanced.env import AdvancedEnv
from edl_hardware.approach02_calibration import SodaArmXY
from edl_hardware.jaw_center import jaw_report, CONTACT_RAD, LOCAL_MM


class TestJawProjection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env=AdvancedEnv()
        SodaArmXY().apply(cls.env)
        cls.env.reset(seed=1)

    @classmethod
    def tearDownClass(cls):
        cls.env.close()

    def setUp(self):
        self.q=np.array([-.0874369049,.25310683,1.2808739579,-.92345643,-1.69351479,.3083301384])

    def test_same_pose_different_aperture(self):
        a=jaw_report(self.env,self.q,[.27,0])
        self.q[5]=.56
        b=jaw_report(self.env,self.q,[.27,0])
        np.testing.assert_allclose(a['projected_contact_xy_m'],b['projected_contact_xy_m'])
        self.assertGreater(np.linalg.norm(np.subtract(a['center_xy_m'],b['center_xy_m'])),.002)

    def test_rotation(self):
        a=jaw_report(self.env,self.q,[.27,0])
        self.q[4]+=.55
        b=jaw_report(self.env,self.q,[.27,0])
        va=np.subtract(a['center_xy_m'],a['tip_midpoint_m'][:2])
        vb=np.subtract(b['center_xy_m'],b['tip_midpoint_m'][:2])
        self.assertGreater(np.linalg.norm(va-vb),.001)

    def test_read_only(self):
        original=self.env.data.qpos.copy()
        q=self.q.copy()
        x=jaw_report(self.env,self.q,[.3,-.02])
        np.testing.assert_array_equal(self.q,q)
        np.testing.assert_array_equal(self.env.data.qpos,original)
        np.testing.assert_allclose(x['cube_minus_contact_xy_mm'],1000*np.subtract([.3,-.02],x['projected_contact_xy_m']))

    def test_close_projection(self):
        self.q[5]=CONTACT_RAD
        x=jaw_report(self.env,self.q,[.27,0])
        np.testing.assert_allclose(x['center_xy_m'],x['projected_contact_xy_m'])

    def test_invalid(self):
        for v in [np.nan,np.inf,10.]:
            self.q[4]=v
            with self.assertRaises(ValueError): jaw_report(self.env,self.q,[.27,0])


    def test_nine_grip_fit(self):
        from edl_hardware.jaw_center import contact_offset, ROLL_RANGE
        np.testing.assert_allclose(contact_offset(-1.6), LOCAL_MM)
        for extra, edge in zip((-2.6, -1.), ROLL_RANGE):
            np.testing.assert_allclose(contact_offset(extra), contact_offset(edge))
        q=[-.09357283,.47553404,.86976711,-.87743701,-1.596874,.31753402]
        x=jaw_report(self.env,q,[.330,0.])
        self.assertFalse(x['applied_to_policy'])
        self.assertLess(np.linalg.norm(x['cube_minus_contact_xy_mm']), 4)
        np.testing.assert_allclose(x['local_mm'], [-13.87616,14.9575,-16.70815], atol=.001)

    def test_approach_copy_sign_and_limit(self):
        from edl_hardware.jaw_center import jaw_policy_record
        q=np.array([-.093,.36,1.06,-.80,-1.61,.55])
        xy=[.30,.01]
        r={"cube_name":"cube1","board":{"cubes":{"cube1":{"center_xy_m":xy,"z_m":.0125}}}}
        j={"sim_contact_xy_m":[.295,.020],"projected_contact_xy_m":[.291,.017]}
        a=jaw_policy_record(r,"board_before_grasp_estimate",j,q)
        np.testing.assert_allclose(j["policy_shift_mm"],[2.4,1.8])
        self.assertTrue(j["applied_to_policy"])
        self.assertEqual(r["board"]["cubes"]["cube1"]["center_xy_m"],[.30,.01])
        np.testing.assert_allclose(a["board"]["cubes"]["cube1"]["center_xy_m"],[.3024,.0118])
        self.assertEqual(a["board"]["cubes"]["cube1"]["z_m"],.0125)

    def test_approach_exclusions(self):
        from edl_hardware.jaw_center import jaw_policy_record
        r={"cube_name":"cube1","board":{"cubes":{"cube1":{"center_xy_m":[.30,.01]}}}}
        j={"sim_contact_xy_m":[.295,.020],"projected_contact_xy_m":[.291,.017]}
        source="board_before_grasp_estimate"
        for src,flex,roll,grip in (("held_cube_fk_estimate",-.8,-1.61,.55),
            (source,-.8,-2.07,.55),(source,-.8,-1.61,.22),(source,-1.,-1.61,.55)):
            a=jaw_policy_record(r,src,j,[0.,0.,1.,flex,roll,grip])
            self.assertIs(a,r)
            self.assertFalse(j["applied_to_policy"])
        j["projected_contact_xy_m"]=[.22,.01]
        self.assertIs(jaw_policy_record(r,source,j,[0.,0.,1.,-.8,-1.61,.55]),r)

