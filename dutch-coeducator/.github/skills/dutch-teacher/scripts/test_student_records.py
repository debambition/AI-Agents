import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import patch

import student_records as records


class StudentRecordsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "report"

    def run_cli(self, arguments, learning=None, check=True):
        driver = (
            "import sys; from pathlib import Path; "
            "sys.path.insert(0, sys.argv.pop(1)); "
            "import student_records; student_records.REPORT = Path(sys.argv.pop(1)); "
            "sys.exit(student_records.main())"
        )
        command = [sys.executable, "-c", driver, str(Path(records.__file__).parent), str(self.root)]
        payload = json.dumps(learning, ensure_ascii=False).encode("utf-8") if learning is not None else None
        return subprocess.run(command + arguments, input=payload, capture_output=True, check=check)

    def test_student_isolation_and_session_history(self):
        first = records.begin(self.root, "learner-one")
        second = records.begin(self.root, "learner-two")
        saved = records.save(self.root, "learner-one", first["active_session_id"], first["revision"], {"provisional_level": "A1"})
        self.assertEqual(records.begin(self.root, "learner-two"), second)
        completed = records.save(self.root, "learner-one", saved["active_session_id"], saved["revision"], saved["learning"], True)
        retry = records.save(self.root, "learner-one", saved["active_session_id"], saved["revision"], saved["learning"], True)
        self.assertEqual(retry, completed)
        resumed = records.begin(self.root, "learner-one")
        self.assertEqual(resumed["learning"], {"provisional_level": "A1"})
        self.assertNotEqual(resumed["active_session_id"], first["active_session_id"])
        records.save(self.root, "learner-one", resumed["active_session_id"], resumed["revision"], {"provisional_level": "A2"}, True)
        _, history = records.read_history(self.root / "students" / "learner-one")
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["profile"]["learning"]["provisional_level"], "A1")
        self.assertEqual(history[1]["profile"]["learning"]["provisional_level"], "A2")

    def test_unsafe_alias_and_stale_update_rejected(self):
        for alias in ("../other", "CON", "con", "a/b", "a\\b"):
            with self.subTest(alias=alias), self.assertRaises(ValueError):
                records.begin(self.root, alias)
        profile = records.begin(self.root, "learner-one")
        records.save(self.root, "learner-one", profile["active_session_id"], profile["revision"], {"goals": ["Everyday Dutch"]})
        with self.assertRaisesRegex(ValueError, "Stale"):
            records.save(self.root, "learner-one", profile["active_session_id"], profile["revision"], {})
        with self.assertRaisesRegex(ValueError, "documented learning fields"):
            records.save(self.root, "learner-one", profile["active_session_id"], profile["revision"], {"name": "not permitted"})

    def test_lock_and_corrupted_profile_do_not_get_overwritten(self):
        profile = records.begin(self.root, "learner-one")
        folder = self.root / "students" / "learner-one"
        lock = folder / ".write.lock"
        lock.write_text("", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "busy"):
            records.save(self.root, "learner-one", profile["active_session_id"], profile["revision"], {})
        lock.unlink()
        (folder / "profile.json").write_text("{broken", encoding="utf-8")
        with self.assertRaises(json.JSONDecodeError):
            records.begin(self.root, "learner-one")
        self.assertEqual((folder / "profile.json").read_text(encoding="utf-8"), "{broken")

    def test_interrupted_completion_recovers_without_duplicate_history(self):
        profile = records.begin(self.root, "learner-one")
        with patch.object(records, "write_profile", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                records.save(self.root, "learner-one", profile["active_session_id"], profile["revision"], {"topics": []}, True)
        completed = records.save(self.root, "learner-one", profile["active_session_id"], profile["revision"], {"topics": []}, True)
        self.assertIsNone(completed["active_session_id"])
        _, history = records.read_history(self.root / "students" / "learner-one")
        self.assertEqual(len(history), 1)

    def test_corrupt_history_snapshot_is_not_used_for_recovery(self):
        profile = records.begin(self.root, "learner-one")
        folder = self.root / "students" / "learner-one"
        record = {"schema_version": 1, "student_alias": "learner-one",
                  "session_id": profile["active_session_id"], "profile": {}}
        (folder / "history.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "malformed student profile"):
            records.begin(self.root, "learner-one")
        self.assertEqual(records.read_profile(folder), profile)

    def test_cli_utf8_round_trip_and_invalid_fields(self):
        selected = self.run_cli(["begin", "--student", "cli-test"])
        profile = json.loads(selected.stdout.decode("utf-8"))
        arguments = ["save", "--student", "cli-test", "--session", profile["active_session_id"],
                     "--revision", str(profile["revision"])]
        learning = {"vocabulary": [{"word": "caf\u00e9"}]}
        saved = self.run_cli(arguments, learning)
        self.assertEqual(json.loads(saved.stdout.decode("utf-8"))["learning"], learning)
        result = self.run_cli(arguments, {"not_a_learning_field": True}, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"documented learning fields", result.stderr)

    def test_agent_cli_save_switch_and_resume_workflow(self):
        first = json.loads(self.run_cli(["begin", "--student", "learner-blue"]).stdout)
        learning = {
            "goals": ["Construct everyday sentences"],
            "provisional_level": {"range": "A1", "status": "provisional"},
            "skills": {"listening": "not assessed"},
            "topics": [{"source_id": "A1-SYL-M01", "status": "practising"}],
            "evidence": [{"task_id": "task-one", "source_ids": ["A1-S001"],
                          "first_attempt": "correct", "support": "none"}],
            "next_task": {"source_id": "A1-BANK-SEC19", "objective": "Introduce a fictional person"},
        }
        arguments = ["save", "--student", "learner-blue", "--session", first["active_session_id"]]
        saved = json.loads(self.run_cli(arguments + ["--revision", str(first["revision"])], learning).stdout)
        completed = json.loads(self.run_cli(arguments + ["--revision", str(saved["revision"]), "--completed"], learning).stdout)
        second = json.loads(self.run_cli(["begin", "--student", "learner-green"]).stdout)
        self.assertEqual(second["learning"], {})
        wrong_student = self.run_cli(
            ["save", "--student", "learner-green", "--session", first["active_session_id"],
             "--revision", str(second["revision"])], learning, check=False,
        )
        self.assertEqual(wrong_student.returncode, 1)
        self.assertIn(b"Stale student/session/revision", wrong_student.stderr)
        self.assertEqual(records.read_profile(self.root / "students" / "learner-green"), second)
        resumed = json.loads(self.run_cli(["begin", "--student", "learner-blue"]).stdout)
        self.assertEqual(resumed["learning"], learning)
        self.assertNotEqual(resumed["active_session_id"], completed["last_session_id"])
        _, history = records.read_history(self.root / "students" / "learner-blue")
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["profile"]["learning"], learning)


if __name__ == "__main__":
    unittest.main()
