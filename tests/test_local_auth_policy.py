import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from local_auth.policy import allowed


class DenyByDefaultTests(unittest.TestCase):
    def test_only_admin_has_prototype_administration_reads(self):
        for action in ('accounts.read', 'audit.read'):
            self.assertTrue(allowed('ADMIN', action))
            for role in ('IT_SUPPORT', '', 'admin', 'UNKNOWN'):
                self.assertFalse(allowed(role, action))

    def test_operational_and_unknown_actions_are_held_for_both_roles(self):
        for action in ('task.assign', 'surveyor.write', 'engineering.approve', 'arcgis.write', 'unknown'):
            for role in ('ADMIN', 'IT_SUPPORT', 'UNKNOWN'):
                self.assertFalse(allowed(role, action))


if __name__ == '__main__':
    unittest.main()
