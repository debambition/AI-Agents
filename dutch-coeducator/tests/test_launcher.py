from contextlib import contextmanager
import hashlib
import importlib.util
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from coach.rag import CoachError
from coach.copilot import CopilotLoginRequired

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("start_project", ROOT / "scripts" / "start_project.py")
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


class LauncherTests(unittest.TestCase):
    def test_checked_range_download_and_failed_checksum_cleanup(self):
        payload = b"public-model"

        @contextmanager
        def response(request, timeout):
            byte_range = request.get_header("Range")
            body = payload[:1] if byte_range == "bytes=0-0" else payload
            stream = BytesIO(body)
            stream.status = 206
            stream.headers = {"Content-Range": f"bytes 0-{len(body)-1}/{len(payload)}"}
            yield stream

        with tempfile.TemporaryDirectory() as folder, patch.object(launcher.urllib.request, "urlopen", side_effect=response):
            path = Path(folder) / "model.bin"
            launcher.download("https://example.test/public-model", path, hashlib.sha256(payload).hexdigest())
            self.assertEqual(path.read_bytes(), payload)
            with self.assertRaisesRegex(RuntimeError, "Checksum"):
                launcher.download("https://example.test/public-model", path, "wrong-hash")
            self.assertEqual(path.read_bytes(), payload)
            self.assertFalse(path.with_name(path.name + ".partial").exists())

    def test_does_not_overwrite_a_concurrent_partial_download(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "model.bin"
            partial = path.with_name(path.name + ".partial")
            partial.write_bytes(b"running")
            with self.assertRaisesRegex(RuntimeError, "setup is running"):
                launcher.download("https://example.test/public-model", path)
            self.assertEqual(partial.read_bytes(), b"running")

    def test_existing_voice_models_do_not_trigger_downloads_or_start_services(self):
        with tempfile.TemporaryDirectory() as folder:
            local = Path(folder)
            for filename in (
                "whisper-small/model.bin", "whisper-small/config.json",
                "whisper-small/tokenizer.json", "whisper-small/vocabulary.txt",
                "voices/nl_NL-mls-medium.onnx", "voices/nl_NL-mls-medium.onnx.json",
                "voices/MODEL_CARD",
            ):
                path = local.joinpath(*filename.split("/"))
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"existing")
            with patch.object(launcher, "LOCAL", local), \
                 patch.object(launcher, "download") as download, \
                 patch.object(launcher.subprocess, "Popen") as popen:
                launcher.ensure_voice_models()
                download.assert_not_called()
                popen.assert_not_called()

    def test_check_mode_does_not_start_copilot_or_install_dependencies(self):
        with patch.object(launcher.sys, "argv", ["start_project.py", "--check", "--login"]), \
             patch.object(launcher, "ensure_python") as python, \
             patch.object(launcher, "login_copilot") as login, \
             patch.object(launcher, "ensure_copilot") as copilot, \
             patch.object(launcher, "ensure_voice_models") as models:
            self.assertEqual(launcher.main(), 0)
            python.assert_not_called()
            copilot.assert_not_called()
            models.assert_not_called()
            login.assert_not_called()

    def test_missing_auth_runs_login_once_then_rechecks_model_access(self):
        with patch("coach.copilot.Copilot.models",
                   side_effect=[CopilotLoginRequired("sign-in required"), ["test-model"]]) as models, \
             patch.object(launcher.shutil, "which", return_value="copilot.exe"), \
             patch.object(launcher, "run") as run:
            launcher.ensure_copilot()
            run.assert_called_once_with(["copilot.exe", "login"])
            self.assertEqual(models.call_count, 2)

    def test_authenticated_startup_skips_login(self):
        with patch("coach.copilot.Copilot.models", return_value=["test-model"]), \
             patch.object(launcher, "login_copilot") as login:
            launcher.ensure_copilot()
            login.assert_not_called()

    def test_login_without_usable_credentials_is_not_retried_indefinitely(self):
        with patch("coach.copilot.Copilot.models", side_effect=CopilotLoginRequired("sign-in required")) as models, \
             patch.object(launcher, "login_copilot") as login:
            with self.assertRaises(CopilotLoginRequired):
                launcher.ensure_copilot()
            login.assert_called_once()
            self.assertEqual(models.call_count, 2)

    def test_missing_login_cli_reports_installation_without_running_commands(self):
        with patch.object(launcher.shutil, "which", return_value=None), \
             patch.object(launcher, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "GitHub Copilot CLI was not found"):
                launcher.login_copilot()
            run.assert_not_called()

    def test_forced_login_is_not_repeated_when_credentials_remain_unavailable(self):
        with patch.object(launcher.sys, "argv", ["start_project.py", "--login", "--setup-only"]), \
             patch.object(launcher, "ensure_python", return_value=None), \
             patch("coach.copilot.Copilot.models", side_effect=CopilotLoginRequired("sign-in required")), \
             patch.object(launcher, "login_copilot") as login, \
             patch.object(launcher, "ensure_voice_models") as voice:
            with self.assertRaises(CopilotLoginRequired):
                launcher.main()
            login.assert_called_once()
            voice.assert_not_called()

    def test_explicit_login_precedes_setup_and_failed_login_stops_startup(self):
        import subprocess

        with patch.object(launcher.sys, "argv", ["start_project.py", "--login", "--setup-only"]), \
             patch.object(launcher, "ensure_python", return_value=None), \
             patch.object(launcher, "login_copilot",
                          side_effect=subprocess.CalledProcessError(1, ["copilot", "login"])) as login, \
             patch.object(launcher, "ensure_copilot") as copilot, \
             patch.object(launcher, "ensure_voice_models") as voice:
            with self.assertRaises(subprocess.CalledProcessError):
                launcher.main()
            login.assert_called_once()
            copilot.assert_not_called()
            voice.assert_not_called()

    def test_auth_failure_stops_setup_before_downloads_or_app_start(self):
        with patch.object(launcher.sys, "argv", ["start_project.py"]), \
             patch.object(launcher, "ensure_python", return_value=None), \
             patch("coach.copilot.Copilot.models", side_effect=CoachError("Sign in via /login")), \
             patch.object(launcher, "download") as download, \
             patch.object(launcher.subprocess, "Popen") as popen:
            with self.assertRaisesRegex(CoachError, "/login"):
                launcher.main()
            download.assert_not_called()
            popen.assert_not_called()

    def test_setup_only_checks_copilot_voice_and_search_without_app(self):
        with patch.object(launcher.sys, "argv", ["start_project.py", "--setup-only"]), \
             patch.object(launcher, "ensure_python", return_value=None), \
             patch.object(launcher, "ensure_copilot") as copilot, \
             patch.object(launcher, "ensure_voice_models") as voice, \
             patch.object(launcher, "ensure_index") as index, \
             patch.object(launcher.subprocess, "Popen") as popen:
            self.assertEqual(launcher.main(), 0)
            copilot.assert_called_once()
            voice.assert_called_once()
            index.assert_called_once_with()
            popen.assert_not_called()

    def test_app_opens_only_after_health_check_and_owned_app_is_stopped(self):
        app = MagicMock()
        app.poll.return_value = None
        app.wait.return_value = 0
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value.read.return_value = b"ok"
        socket = MagicMock()
        socket.return_value.__enter__.return_value.connect_ex.return_value = 1
        with patch.object(launcher.sys, "argv", ["start_project.py"]), \
             patch.object(launcher, "ensure_python", return_value=None), \
             patch.object(launcher, "ensure_copilot"), \
             patch.object(launcher, "ensure_voice_models"), \
             patch.object(launcher, "ensure_index") as index, \
             patch("socket.socket", socket), \
             patch.object(launcher.subprocess, "Popen", return_value=app) as popen, \
             patch.object(launcher.urllib.request, "build_opener", return_value=opener), \
             patch.object(launcher.webbrowser, "open") as browser:
            self.assertEqual(launcher.main(), 0)
            index.assert_called_once_with()
            opener.open.assert_called_once_with("http://127.0.0.1:8501/_stcore/health", timeout=2)
            browser.assert_called_once_with("http://127.0.0.1:8501")
            self.assertEqual(popen.call_count, 1)
            app.terminate.assert_called_once()


if __name__ == "__main__":
    unittest.main()
