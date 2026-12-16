import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from copilot.client import GetAuthStatusResponse
from copilot.session_events import AssistantMessageData
from jsonschema import validate

from coach.copilot import Copilot, CopilotLoginRequired
from coach.rag import CoachError


class CopilotTests(unittest.TestCase):
    def client(self, authenticated=True, content=None):
        client = MagicMock()
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=False)
        client.get_auth_status = AsyncMock(return_value=GetAuthStatusResponse(authenticated))
        client.list_models = AsyncMock(return_value=[SimpleNamespace(id="test-model")])
        session = MagicMock()
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)
        data = AssistantMessageData(content=content or "{}", message_id="test-message")
        session.send_and_wait = AsyncMock(return_value=SimpleNamespace(data=data))
        client.create_session = AsyncMock(return_value=session)
        return client, session

    def test_chat_uses_contract_and_tool_free_ephemeral_sessions(self):
        result = {"reply": "Hallo!", "source_ids": [],
                  "learning_patch": {"vocabulary": ["werken"], "skills": {"writing": {"observations": ["Uses hebben"]}}},
                  "spoken_dutch": "Hallo!"}
        wire_result = {key: value for key, value in result.items() if key != "learning_patch"}
        wire_result["learning_patch_json"] = json.dumps(result["learning_patch"])
        client, session = self.client(content=json.dumps(wire_result))
        messages = [{"role": "system", "content": "teaching contract"},
                    {"role": "user", "content": "fictional exercise"}]
        with patch("coach.copilot.CopilotClient", return_value=client) as constructor:
            self.assertEqual(Copilot().chat("auto", messages), result)
            options = client.create_session.call_args.kwargs
            self.assertEqual(options["system_message"]["mode"], "replace")
            self.assertTrue(options["system_message"]["content"].startswith("teaching contract"))
            self.assertIn("learning_patch_json", options["system_message"]["content"])
            validate(wire_result, session.send_and_wait.call_args.kwargs["response_schema"])
            self.assertEqual(options["tools"]["available_tools"], [])
            self.assertFalse(options["enable_config_discovery"])
            self.assertFalse(options["skills"]["enabled"])
            self.assertFalse(options["state"]["memory"]["enabled"])
            self.assertFalse(options["state"]["enable_cross_session_store"])
            self.assertFalse(options["instructions"]["on_demand_discovery"])
            self.assertFalse(options["git"]["enable_host_git_operations"])
            decision = options["permissions"]["on_request"](MagicMock(), {})
            self.assertEqual(decision.kind, "reject")
            connection = constructor.call_args.kwargs["runtime"]
            self.assertEqual(constructor.call_args.kwargs["mode"], "coding-agent")
            self.assertIsNone(connection.base_directory)
            self.assertEqual(options["working_directory"], connection.working_directory)
            self.assertEqual(options["config_directory"], connection.working_directory)
            self.assertFalse(Path(connection.working_directory).exists())
            self.assertEqual(json.loads(session.send_and_wait.call_args.args[0].split("\n", 1)[1]), messages[1:])
            session.__aexit__.assert_awaited_once()
            client.__aexit__.assert_awaited_once()

    def test_malformed_or_wrong_shaped_learning_payload_is_rejected(self):
        for encoded_patch in ("not json", "[]", "null", {}):
            with self.subTest(encoded_patch=encoded_patch):
                wire_result = {"reply": "Hallo!", "source_ids": [],
                               "learning_patch_json": encoded_patch, "spoken_dutch": ""}
                client, session = self.client(content=json.dumps(wire_result))
                with patch("coach.copilot.CopilotClient", return_value=client):
                    with self.assertRaisesRegex(CoachError, "No progress was saved"):
                        Copilot().chat("auto", [{"role": "system", "content": "contract"}])
                    session.__aexit__.assert_awaited_once()
                    client.__aexit__.assert_awaited_once()

    def test_model_check_preserves_cli_credential_home_and_keychain_access(self):
        client, _ = self.client()
        with patch.dict(os.environ, {"COPILOT_HOME": r"C:\existing-copilot-home"}), \
             patch("coach.copilot.CopilotClient", return_value=client) as constructor:
            self.assertEqual(Copilot().models(), ["test-model"])
            self.assertEqual(constructor.call_args.kwargs["mode"], "coding-agent")
            connection = constructor.call_args.kwargs["runtime"]
            self.assertIsNone(connection.base_directory)
            self.assertEqual(connection.env["COPILOT_HOME"], r"C:\existing-copilot-home")
            client.create_session.assert_not_awaited()

    def test_missing_auth_does_not_create_session_and_reports_login(self):
        client, _ = self.client(authenticated=False)
        with patch("coach.copilot.CopilotClient", return_value=client):
            with self.assertRaisesRegex(CopilotLoginRequired, "start.bat --login"):
                Copilot().models()
            client.create_session.assert_not_awaited()
            client.list_models.assert_not_awaited()
            client.__aexit__.assert_awaited_once()

    def test_invalid_responses_and_api_failure_cleanup_without_fallback(self):
        for content in ("not json", "[]", None):
            with self.subTest(content=content):
                client, session = self.client(content=content)
                if content is None:
                    session.send_and_wait.return_value = None
                with patch("coach.copilot.CopilotClient", return_value=client) as constructor:
                    with self.assertRaisesRegex(CoachError, "No progress was saved"):
                        Copilot().chat("auto", [{"role": "system", "content": "contract"}])
                    client.__aexit__.assert_awaited_once()
                    self.assertFalse(Path(constructor.call_args.kwargs["runtime"].working_directory).exists())
        client, session = self.client()
        session.send_and_wait.side_effect = RuntimeError("usage limit reached")
        with patch("coach.copilot.CopilotClient", return_value=client):
            with self.assertRaisesRegex(CoachError, "usage limit reached"):
                Copilot().chat("auto", [{"role": "system", "content": "contract"}])
            session.__aexit__.assert_awaited_once()
            client.__aexit__.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
