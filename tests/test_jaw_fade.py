import unittest
from edl_hardware.jaw_center import jaw_policy_record

class TestFade(unittest.TestCase):
    def test_backward_only(self):
        for gap, opening, amount in [(12,.45,2),(7,.45,1),(3,.45,0),(12,.55,0)]:
            rec=dict(cube_name="cube1",board=dict(cubes=dict(cube1=dict(center_xy_m=[.30,0]))))
            x=.30-gap*.001
            j=dict(sim_contact_xy_m=[x-.002,.001],projected_contact_xy_m=[x,0])
            q=[0,0,1,-.8,-1.6,opening]
            jaw_policy_record(rec,"board_before_grasp_estimate",j,q)
            self.assertAlmostEqual(j["backward_shift_removed_mm"],amount)
            self.assertAlmostEqual(j["policy_shift_mm"][0],amount-2)
            self.assertAlmostEqual(j["policy_shift_mm"][1],1)
            self.assertEqual(rec["board"]["cubes"]["cube1"]["center_xy_m"],[.30,0])
            self.assertIs(jaw_policy_record(rec,"held_cube_fk_estimate",j,q),rec)
            self.assertFalse(j["applied_to_policy"])
