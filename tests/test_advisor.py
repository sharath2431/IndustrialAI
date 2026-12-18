import unittest

from stage4_app.backend.app.advisor import build_recommendation, calculate_roi


def fixture_snapshot():
    row = {
        "id": 17,
        "production_date": "2026-12-18",
        "line_name": "Test Bottle Line",
        "shift_name": "Day",
        "product_name": "500 mL PET Bottle",
        "planned_minutes": 60,
        "downtime_minutes": 10,
        "downtime_reason": "Equipment fault",
    }
    return {
        "record_count": 1,
        "source": "entered",
        "demo_data": True,
        "totals": {"availability_pct": 83.33, "performance_pct": 100, "quality_pct": 80, "oee_pct": 66.67},
        "recent_records": [row],
    }


class RecommendationRuleTests(unittest.TestCase):
    def test_equipment_fault_event_is_a_verification_prompt_not_a_diagnosis(self):
        result = build_recommendation(fixture_snapshot())
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["record_refs"], [17])
        self.assertIn("one manually entered demo shift", result["limitation"])
        self.assertIn("not a diagnosis", result["limitation"])
        self.assertIn("next 10 comparable shifts", result["next_action"])
        self.assertIn("83.33%", result["evidence"][-1])
        self.assertIn("66.67%", result["evidence"][-1])

    def test_empty_scope_has_no_stale_recommendation(self):
        result = build_recommendation({"record_count": 0, "totals": {}, "recent_records": []})
        self.assertEqual(result["status"], "insufficient_data")
        self.assertEqual(result["record_refs"], [])
        self.assertEqual(result["evidence"], [])

    def test_missing_reason_requests_better_logging(self):
        snapshot = fixture_snapshot()
        snapshot["recent_records"][0]["downtime_reason"] = "Not recorded"
        result = build_recommendation(snapshot)
        self.assertIn("reason logging", result["title"].lower())
        self.assertIn("consistent reason", result["next_action"])

    def test_synthetic_samples_are_never_described_as_manual_factory_events(self):
        snapshot = fixture_snapshot()
        snapshot.update({"source": "sample", "demo_data": True})
        result = build_recommendation(snapshot)
        self.assertIn("synthetic sample", result["observation"])
        self.assertIn("invented sample", result["limitation"])


class ROITests(unittest.TestCase):
    def test_reference_roi_cases_match_checklist(self):
        result = calculate_roi({
            "recovered_minutes_per_shift": 5,
            "comparable_shifts_per_month": 40,
            "value_per_recovered_hour": 120,
            "one_time_cost": 1000,
            "monthly_running_cost": 50,
            "maximum_recoverable_minutes": 10,
        })
        low, base, high = result["scenarios"]
        self.assertEqual((low["gross_monthly_benefit"], low["net_monthly_benefit"], low["payback_months"]), (160, 110, 9.1))
        self.assertEqual((base["gross_monthly_benefit"], base["net_monthly_benefit"], base["payback_months"], base["simple_first_year_roi_pct"]), (400, 350, 2.9, 320))
        self.assertEqual((high["gross_monthly_benefit"], high["net_monthly_benefit"], high["payback_months"]), (640, 590, 1.7))
        self.assertEqual(high["simple_first_year_roi_pct"], 608)

    def test_nonpositive_net_has_no_payback(self):
        result = calculate_roi({
            "recovered_minutes_per_shift": 1,
            "comparable_shifts_per_month": 1,
            "value_per_recovered_hour": 0,
            "one_time_cost": 1000,
            "monthly_running_cost": 50,
            "maximum_recoverable_minutes": 10,
        })
        self.assertIsNone(result["scenarios"][1]["payback_months"])


if __name__ == "__main__":
    unittest.main()
