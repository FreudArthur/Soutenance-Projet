import json
import tempfile
import unittest
from pathlib import Path

from Projet_jurys_etudiants.solve import (
    ScheduleState,
    _candidate_plans,
    _placement_count,
    load_instance,
    solve,
    validate_solution,
)


EXAMPLE = Path(__file__).parents[1] / "examples" / "small.json"


class GreedySolverTests(unittest.TestCase):
    def test_example_produces_a_valid_continuous_jury_schedule(self):
        instance = load_instance(EXAMPLE)
        solution, status = solve(instance)

        self.assertEqual(status, "feasible")
        self.assertIsNotNone(solution)
        self.assertEqual(validate_solution(instance, solution), [])
        self.assertEqual(len(solution["sessions"]), 4)

        by_student = {}
        for session in solution["sessions"]:
            by_student.setdefault(session["student_id"], {})[session["phase"]] = session
        for phases in by_student.values():
            self.assertEqual(
                phases["predefence"]["president_id"],
                phases["final"]["president_id"],
            )
            self.assertEqual(
                phases["predefence"]["examiner_id"],
                phases["final"]["examiner_id"],
            )

    def test_validator_detects_room_on_predefence(self):
        instance = load_instance(EXAMPLE)
        solution, status = solve(instance)
        self.assertEqual(status, "feasible")
        solution["sessions"][0]["room_id"] = "S1"

        errors = validate_solution(instance, solution)

        self.assertTrue(any("pre-soutenance ne doit pas avoir de salle" in e for e in errors))

    def test_instance_rejects_overlapping_periods(self):
        data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        data["final_defence_days"] = [0]
        bad_path = EXAMPLE.with_name("_invalid_periods_test.json")
        try:
            bad_path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "disjointes"):
                load_instance(bad_path)
        finally:
            bad_path.unlink(missing_ok=True)

    def test_instance_rejects_duplicate_keys_and_decimal_numbers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text(
                '{"schema_version":"4.0","schema_version":"4.0"}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "dupliquee"):
                load_instance(path)

            data = EXAMPLE.read_text(encoding="utf-8").replace('"days": 2', '"days": 2.0')
            path.write_text(data, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "entiers"):
                load_instance(path)

    def test_one_level_backtrack_finds_an_alternative_jury(self):
        data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        data["domains"] = ["A", "B"]
        teacher_specs = [
            ("T0", ["president"], ["A"], []),
            ("T1", ["president", "examiner"], ["A", "B"], [0, 1]),
            ("T2", ["examiner"], ["A"], [0, 1]),
            ("T3", ["president"], ["A", "B"], [1]),
            ("T4", ["president"], ["A"], [0, 1]),
            ("T5", ["examiner"], ["B"], [0, 1]),
        ]
        data["teachers"] = [
            {
                "id": teacher_id,
                "domains": domains,
                "eligible_roles": roles,
                "max_sessions_per_day": 4,
                "availability": [{"day": 0, "slots": slots}] if slots else [],
            }
            for teacher_id, roles, domains, slots in teacher_specs
        ]
        data["students"] = [
            {
                "id": student_id,
                "domain": "B",
                "supervisor_id": "T0",
                "eligible_final": False,
                "availability": [{"day": 0, "slots": [1]}],
            }
            for student_id in ("E1", "E2")
        ]

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "backtrack.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            instance = load_instance(path)

        no_backtrack, _ = solve(instance, backtrack_depth=0)
        solution, status = solve(instance, backtrack_depth=1)

        self.assertIsNone(no_backtrack)
        self.assertEqual(status, "feasible")
        self.assertEqual(validate_solution(instance, solution), [])
        sessions = solution["sessions"]
        self.assertEqual(len(sessions), 2)
        self.assertEqual(sessions[0]["day"], sessions[1]["day"])
        self.assertEqual(sessions[0]["slot"], sessions[1]["slot"])
        self.assertTrue(
            {
                sessions[0]["president_id"],
                sessions[0]["examiner_id"],
            }.isdisjoint(
                {
                    sessions[1]["president_id"],
                    sessions[1]["examiner_id"],
                }
            )
        )

    def test_domain_count_matches_generated_placements(self):
        instance = load_instance(EXAMPLE)
        deadline = 1e20
        state = ScheduleState(instance)

        for student in instance.students:
            with self.subTest(student=student.id):
                self.assertEqual(
                    _placement_count(instance, student, deadline),
                    len(list(_candidate_plans(instance, student, state))),
                )

    def test_non_finite_time_limit_is_rejected(self):
        instance = load_instance(EXAMPLE)
        with self.assertRaisesRegex(ValueError, "positive"):
            solve(instance, float("nan"))


if __name__ == "__main__":
    unittest.main()
