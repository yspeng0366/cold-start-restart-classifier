import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from cold_start_restart import classify_restart  # noqa: E402


def ev(**over):
    base = {
        "boot_id_changed": True,
        "services_restarted": 5,
        "services_total": 5,
        "health_converged": True,
        "crash_exit_codes": [],
        "window_minutes": 15,
        "reported_as": "cold_start",
    }
    base.update(over)
    return base


class TestClassifyRestart(unittest.TestCase):
    def test_cold_start_confirmed(self):
        r = classify_restart(ev())
        self.assertEqual(r["verdict"], "cold_start_confirmed")
        self.assertIn("boot_changed", r["flags"])

    def test_cold_start_majority_boundary(self):
        # example: exactly half counts as majority
        r = classify_restart(ev(services_restarted=2, services_total=4))
        self.assertEqual(r["verdict"], "cold_start_confirmed")

    def test_below_majority_ambiguous(self):
        r = classify_restart(ev(services_restarted=1, services_total=5))
        self.assertEqual(r["verdict"], "ambiguous_restart")

    def test_no_convergence_ambiguous(self):
        r = classify_restart(ev(health_converged=False))
        self.assertEqual(r["verdict"], "ambiguous_restart")

    def test_crash_loop_confirmed(self):
        r = classify_restart(ev(boot_id_changed=False, services_restarted=1,
                                crash_exit_codes=[1, 1, 137],
                                reported_as="crash_loop"))
        self.assertEqual(r["verdict"], "crash_loop_confirmed")

    def test_two_exits_not_a_loop(self):
        r = classify_restart(ev(boot_id_changed=False, services_restarted=1,
                                crash_exit_codes=[1, 1]))
        self.assertEqual(r["verdict"], "ambiguous_restart")

    def test_majority_crash_not_loop(self):
        r = classify_restart(ev(boot_id_changed=False, services_restarted=5,
                                crash_exit_codes=[1, 1, 1]))
        self.assertEqual(r["verdict"], "ambiguous_restart")

    def test_misreported_as_crash_loop(self):
        r = classify_restart(ev(reported_as="crash_loop"))
        self.assertEqual(r["verdict"], "cold_start_confirmed")
        self.assertIn("misreported_as_crash_loop", r["flags"])

    def test_misreported_as_cold_start(self):
        r = classify_restart(ev(boot_id_changed=False, services_restarted=1,
                                crash_exit_codes=[1, 2, 3],
                                reported_as="cold_start"))
        self.assertIn("misreported_as_cold_start", r["flags"])

    def test_unknown_report_no_misreport_flag(self):
        r = classify_restart(ev(reported_as="unknown"))
        self.assertNotIn("misreported_as_crash_loop", r["flags"])

    def test_missing_field_insufficient(self):
        e = ev()
        del e["boot_id_changed"]
        self.assertEqual(classify_restart(e)["verdict"], "insufficient_evidence")

    def test_unknown_field_insufficient_and_not_echoed(self):
        e = ev(secret_note="x")
        r = classify_restart(e)
        self.assertEqual(r["verdict"], "insufficient_evidence")
        self.assertIn("unknown_field", r["flags"])
        self.assertNotIn("secret_note", str(r))

    def test_bool_is_not_int(self):
        r = classify_restart(ev(services_restarted=True))
        self.assertEqual(r["verdict"], "insufficient_evidence")

    def test_int_is_not_bool(self):
        r = classify_restart(ev(boot_id_changed=1))
        self.assertEqual(r["verdict"], "insufficient_evidence")

    def test_restarted_over_total(self):
        r = classify_restart(ev(services_restarted=6))
        self.assertEqual(r["verdict"], "insufficient_evidence")

    def test_zero_total(self):
        r = classify_restart(ev(services_restarted=0, services_total=0))
        self.assertEqual(r["verdict"], "insufficient_evidence")

    def test_zero_exit_code_invalid(self):
        r = classify_restart(ev(crash_exit_codes=[0]))
        self.assertEqual(r["verdict"], "insufficient_evidence")

    def test_bool_exit_code_invalid(self):
        r = classify_restart(ev(crash_exit_codes=[True]))
        self.assertEqual(r["verdict"], "insufficient_evidence")

    def test_window_out_of_range(self):
        self.assertEqual(classify_restart(ev(window_minutes=0))["verdict"],
                         "insufficient_evidence")

    def test_bad_reported_label(self):
        self.assertEqual(classify_restart(ev(reported_as="fine"))["verdict"],
                         "insufficient_evidence")

    def test_non_dict_evidence(self):
        self.assertEqual(classify_restart(None)["verdict"],
                         "insufficient_evidence")
        self.assertEqual(classify_restart([])["verdict"],
                         "insufficient_evidence")

    def test_codes_not_list(self):
        self.assertEqual(classify_restart(ev(crash_exit_codes=(1, 2)))["verdict"],
                         "insufficient_evidence")


if __name__ == "__main__":
    unittest.main()
