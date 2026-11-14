import json
import tempfile
import unittest
from pathlib import Path

from Projet_jurys_etudiants.solve import load_instance, solve, validate_solution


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
        data["teachers"] = [
            {
                **teacher,
                "eligible_roles": (
                    ["president"] if teacher["id"] in ("T1", "T4")
                    else ["examiner"] if teacher["id"] in ("T2", "T3")
                    else []
                ),
                "domains": ["A"] if teacher["id"] == "T2"
                else ["B"] if teacher["id"] == "T3"
                else ["A", "B"],
                "availability": (
                    [{"day": 0, "slots": [0]}, {"day": 1, "slots": [0]}]
                    if teacher["id"] in ("T3", "T4")
                    else teacher["availability"]
                ),
            }
            for teacher in data["teachers"]
        ]
        data["students"][0].update(
            domain="A",
            eligible_final=False,
            availability=[{"day": 0, "slots": [0]}],
        )
        data["students"][1].update(
            domain="B",
            eligible_final=True,
            availability=[
                {"day": 0, "slots": [0, 1]},
                {"day": 1, "slots": [0]},
            ],
        )
        data["rooms"][0]["availability"] = [{"day": 1, "slots": [0]}]

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "backtrack.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            instance = load_instance(path)

        no_backtrack, _ = solve(instance, backtrack_depth=0)
        solution, status = solve(instance, backtrack_depth=1)

        self.assertIsNone(no_backtrack)
        self.assertEqual(status, "feasible")
        self.assertEqual(validate_solution(instance, solution), [])
        first_predefence = next(
            session
            for session in solution["sessions"]
            if session["student_id"] == "E1"
        )
        self.assertEqual(first_predefence["president_id"], "T4")


if __name__ == "__main__":
    unittest.main()
