import copy
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch

from coach.conversation import respond
from coach.rag import CoachError, Index, fingerprint
from coach.records import ROOT, storage
from coach.voice import transcribe


class FakeChat:
    def chat(self, model, messages):
        self.messages = messages
        return copy.deepcopy(self.response)


class CoachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temporary.name)
        (cls.root / "curriculum").mkdir()
        for path in (ROOT / "curriculum").glob("DUTCH-*.md"):
            shutil.copy2(path, cls.root / "curriculum" / path.name)
        skill = cls.root / ".github" / "skills" / "dutch-teacher"
        skill.mkdir(parents=True)
        shutil.copy2(ROOT / ".github" / "skills" / "dutch-teacher" / "SKILL.md", skill / "SKILL.md")
        cls.client = FakeChat()
        cls.index = Index(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_exact_references_and_complete_range_without_answer_leak(self):
        examples = self.index.retrieve("Practise A2-S011 through A2-S020")
        self.assertEqual([chunk.reference for chunk in examples], [f"A2-S{n:03d}" for n in range(11, 21)])
        exercise = self.index.retrieve("Ask B2-EX-A-01 without answers")
        self.assertTrue(all(not chunk.answer for chunk in exercise))
        self.assertIn("Hoewel", exercise[0].text)
        with self.assertRaisesRegex(CoachError, "Unknown curriculum reference"):
            self.index.retrieve("A2-S999")
        with self.assertRaisesRegex(CoachError, "ascending"):
            self.index.retrieve("A2-S020 through A2-S011")
        answers = self.index.retrieve("Show A2-ANS-A-01")
        self.assertTrue(all(chunk.answer for chunk in answers))

    def test_curriculum_and_skill_links_resolve_after_relocation(self):
        documents = list((ROOT / "curriculum").glob("DUTCH-*.md"))
        self.assertEqual(len(documents), 8)
        self.assertFalse(list(ROOT.glob("DUTCH-*.md")))
        skill = ROOT / ".github" / "skills" / "dutch-teacher" / "SKILL.md"
        for path in [*documents, skill]:
            for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if "://" in target:
                    continue
                filename, _, fragment = target.partition("#")
                resolved = (path.parent / filename).resolve() if filename else path
                with self.subTest(source=path.name, target=target):
                    self.assertTrue(resolved.exists(), target)
                    if fragment:
                        self.assertIn(f'<a id="{fragment}"></a>', resolved.read_text(encoding="utf-8"))

    def test_text_search_ranking_level_filter_and_no_match(self):
        chunks = self.index.retrieve("perfect tense", level="A2")
        self.assertTrue(chunks)
        self.assertTrue(all(chunk.level == "A2" and not chunk.answer for chunk in chunks))
        self.assertEqual(chunks[0].reference, "A2-BANK-SEC02")
        self.assertEqual(self.index.retrieve("zzzzunmatchedword"), [])
        self.assertFalse((self.root / ".rag").exists())

    def test_document_fingerprint_invalidates_cached_search(self):
        path = self.root / "curriculum" / "DUTCH-A1-SYLLABUS.md"
        original = path.read_bytes()
        before = fingerprint(self.root)
        try:
            path.write_bytes(original + b"\nUpdated curriculum\n")
            self.assertNotEqual(fingerprint(self.root), before)
        finally:
            path.write_bytes(original)

    def test_structured_response_preserves_learning_and_local_context(self):
        self.client.response = {
            "reply": "Generated practice: maak een zin met hebben.",
            "source_ids": ["A2-S011"],
            "learning_patch": {"skills": {"listening": "not assessed"}},
            "spoken_dutch": "Maak een zin met hebben.",
        }
        learning = {"goals": ["Build sentences"], "vocabulary": ["werken"]}
        result = respond(self.root, self.client, self.index, "chat", "A2-S011", [], learning)
        self.assertEqual(result["learning"]["goals"], learning["goals"])
        self.assertEqual(result["learning"]["vocabulary"], learning["vocabulary"])
        self.assertEqual(result["sources"][0].reference, "A2-S011")
        self.assertIn("A2-S011", self.client.messages[2]["content"])
        self.assertIn("You are Dutch-CoEducator,", self.client.messages[0]["content"])
        self.client.response["source_ids"] = ["B2-S001"]
        with self.assertRaisesRegex(CoachError, "not present"):
            respond(self.root, self.client, self.index, "chat", "A2-S011", [], learning)
        self.client.response["source_ids"] = ["A2-S011"]
        self.client.response["learning_patch"] = {"real_name": "forbidden"}
        with self.assertRaisesRegex(CoachError, "unsupported profile"):
            respond(self.root, self.client, self.index, "chat", "A2-S011", [], learning)

    def test_malformed_and_multiple_question_responses_rejected(self):
        self.client.response = {"reply": "not complete"}
        with self.assertRaisesRegex(CoachError, "format"):
            respond(self.root, self.client, self.index, "chat", "A1-S001", [], {})
        self.client.response = {"reply": "Wat? Waar?", "source_ids": [], "learning_patch": {}, "spoken_dutch": ""}
        with self.assertRaisesRegex(CoachError, "focused"):
            respond(self.root, self.client, self.index, "chat", "A1-S001", [], {})

    def test_bilingual_question_retried_with_original_context(self):
        rejected = {
            "reply": "Waar woon je?\n\nWhere do you live?",
            "source_ids": [], "learning_patch": {"vocabulary": ["wonen"]},
            "spoken_dutch": "Waar woon je?",
        }
        corrected = {
            "reply": "Generated practice: Waar woon je?\n\nTell me where you live.",
            "source_ids": ["A1-S001"], "learning_patch": {},
            "spoken_dutch": "Waar woon je?",
        }
        learning = {"goals": ["Build sentences"]}
        history = [{"role": "assistant", "content": "Hallo!"}]
        with patch.object(self.client, "chat", side_effect=[rejected, corrected]) as chat:
            result = respond(self.root, self.client, self.index, "chat", "A1-S001", history, learning)
        self.assertEqual(chat.call_count, 2)
        first_request, retry_request = [call.args[1] for call in chat.call_args_list]
        self.assertEqual(first_request[1:], retry_request[1:])
        self.assertIn("at most one '?' character", retry_request[0]["content"])
        self.assertEqual(result["reply"], corrected["reply"])
        self.assertEqual(result["learning"], learning)
        self.assertEqual(result["sources"][0].reference, "A1-S001")

    def test_question_retry_is_bounded_and_still_validates_sources(self):
        rejected = {"reply": "Wat? Waar?", "source_ids": [], "learning_patch": {}, "spoken_dutch": ""}
        for second, message in [
            (rejected, "No progress was saved"),
            ({**rejected, "reply": "Waar woon je?", "source_ids": ["B2-S001"]}, "not present"),
            ({"reply": "incomplete"}, "format"),
        ]:
            with self.subTest(message=message), \
                 patch.object(self.client, "chat", side_effect=[rejected, second]) as chat:
                with self.assertRaisesRegex(CoachError, message):
                    respond(self.root, self.client, self.index, "chat", "A1-S001", [], {})
                self.assertEqual(chat.call_count, 2)

    def test_invalid_reply_content_is_not_retried(self):
        for reply in ("", "   ", None, "x" * 10001):
            with self.subTest(reply_length=len(reply) if isinstance(reply, str) else None), \
                 patch.object(self.client, "chat", return_value={
                     "reply": reply, "source_ids": [], "learning_patch": {}, "spoken_dutch": "",
                 }) as chat:
                with self.assertRaisesRegex(CoachError, "focused"):
                    respond(self.root, self.client, self.index, "chat", "A1-S001", [], {})
                chat.assert_called_once()

    def test_voice_needs_local_model(self):
        with self.assertRaisesRegex(CoachError, "local faster-whisper"):
            transcribe(b"recording", "")


class AppTests(unittest.TestCase):
    def test_cloud_consent_gates_chat_and_copilot_turn_preserves_sources(self):
        from streamlit.testing.v1 import AppTest
        from coach.copilot import Copilot

        response = {
            "reply": "Generated practice: maak een zin met hebben.",
            "source_ids": ["A2-S011"], "learning_patch": {}, "spoken_dutch": "",
        }
        with patch.object(Copilot, "chat", return_value=response) as chat, \
             patch.object(storage, "begin") as begin, patch.object(storage, "save") as save:
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
            app.checkbox(key="save_choice").uncheck()
            app.button(key="select_student").click().run()
            self.assertTrue(app.chat_input(key="chat").disabled)
            self.assertTrue(any("Chat is disabled" in warning.value for warning in app.warning))
            chat.assert_not_called()
            app.button(key="enable_copilot_chat").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(app.checkbox(key="cloud_consent").value)
            self.assertFalse(app.chat_input(key="chat").disabled)
            chat.assert_not_called()
            app.chat_input(key="chat").set_value("A2-S011").run()
            self.assertFalse(app.exception)
            chat.assert_called_once()
            self.assertEqual(chat.call_args.args[0], "auto")
            self.assertEqual(app.session_state["messages"][-1]["sources"][0].reference, "A2-S011")
            app.checkbox(key="cloud_consent").uncheck().run()
            self.assertTrue(app.chat_input(key="chat").disabled)
            self.assertTrue(app.button(key="enable_copilot_chat"))
            begin.assert_not_called()
            save.assert_not_called()

    def test_selection_switch_and_end_without_external_requests(self):
        from streamlit.testing.v1 import AppTest

        with tempfile.TemporaryDirectory() as temporary:
            report = Path(temporary) / "report"
            original_begin, original_save = storage.begin, storage.save
            with patch.object(storage, "begin", side_effect=lambda _, alias: original_begin(report, alias)), \
                 patch.object(storage, "save", side_effect=lambda _, *args, **kw: original_save(report, *args, **kw)):
                app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
                self.assertFalse(app.exception)
                self.assertEqual(app.title[0].value, "Dutch-CoEducator")
                self.assertEqual(app.text_input(key="piper_path").value,
                                 str(ROOT / "Local-Model" / "voices" / "nl_NL-mls-medium.onnx"))
                self.assertFalse(report.exists())
                app.text_input(key="alias_input").set_value("test-blue")
                app.button(key="select_student").click().run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state["profile"]["student_alias"], "test-blue")
                self.assertIn("Kun je", app.session_state["messages"][0]["content"])
                app.text_input(key="alias_input").set_value("test-green")
                app.button(key="select_student").click().run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state["profile"]["student_alias"], "test-green")
                _, history = storage.read_history(report / "students" / "test-blue")
                self.assertEqual(len(history), 1)
                app.button(key="end_session").click().run()
                self.assertFalse(app.exception)
                self.assertFalse(app.session_state["selected"])
                self.assertIsNone(app.session_state["profile"])

    def test_chat_only_never_creates_student_files(self):
        from streamlit.testing.v1 import AppTest

        with patch.object(storage, "begin") as begin, patch.object(storage, "save") as save:
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
            app.checkbox(key="save_choice").uncheck()
            app.button(key="select_student").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(app.session_state["selected"])
            self.assertIsNone(app.session_state["profile"])
            app.button(key="end_session").click().run()
            begin.assert_not_called()
            save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
