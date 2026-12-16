"""Set up local prerequisites and run Dutch-CoEducator on Windows."""

import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import venv
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LOCAL = ROOT / "Local-Model"


def run(command, **kwargs):
    print("> " + subprocess.list2cmdline([str(part) for part in command]), flush=True)
    return subprocess.run(command, check=True, cwd=ROOT, **kwargs)


def download(url, path, expected_hash=None):
    """Use bounded ranges for large files and replace only complete downloads."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    if partial.exists():
        raise RuntimeError(f"Another or interrupted download exists: {partial}. Check that no setup is running before removing it.")
    print(f"Downloading public prerequisite: {path.name}", flush=True)
    try:
        request = urllib.request.Request(url, headers={"Range": "bytes=0-0"})
        with urllib.request.urlopen(request, timeout=60) as response:
            content_range = response.headers.get("Content-Range", "")
            if response.status == 206 and content_range.startswith("bytes 0-0/"):
                size = int(content_range.split("/")[-1])
                response.read()
            else:
                # Small config/model-card files need no range support.
                with partial.open("xb") as output:
                    shutil.copyfileobj(response, output)
                size = None
        if size is not None:
            block = 4 * 1024 * 1024

            def fetch(start):
                end = min(start + block, size) - 1
                request = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
                with urllib.request.urlopen(request, timeout=120) as response:
                    if response.status != 206 or response.headers.get("Content-Range") != f"bytes {start}-{end}/{size}":
                        raise RuntimeError(f"Invalid range response for {path.name}.")
                    data = response.read()
                    if len(data) != end - start + 1:
                        raise RuntimeError(f"Truncated download for {path.name}.")
                return start, data

            with partial.open("xb") as output:
                output.truncate(size)
                with ThreadPoolExecutor(max_workers=4) as pool:
                    starts = iter(range(0, size, block))
                    futures = {pool.submit(fetch, start) for start in [next(starts, None) for _ in range(4)] if start is not None}
                    done = 0
                    while futures:
                        finished, futures = wait(futures, return_when=FIRST_COMPLETED)
                        for future in finished:
                            start, data = future.result()
                            output.seek(start)
                            output.write(data)
                            done += len(data)
                            if done == size or done // (100 * 1024 * 1024) != (done - len(data)) // (100 * 1024 * 1024):
                                print(f"  {done // (1024 * 1024)} / {size // (1024 * 1024)} MB", flush=True)
                            following = next(starts, None)
                            if following is not None:
                                futures.add(pool.submit(fetch, following))
        if not partial.stat().st_size:
            raise RuntimeError(f"Empty prerequisite download: {path.name}")
        if expected_hash:
            with partial.open("rb") as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            if actual != expected_hash:
                raise RuntimeError(f"Checksum mismatch: {path.name}")
        partial.replace(path)
    finally:
        if partial.exists():
            partial.unlink()


def ensure_python():
    if sys.version_info < (3, 11):
        raise RuntimeError("Python 3.11 or newer is required.")
    executable = ROOT / ".venv" / "Scripts" / "python.exe"
    if not executable.is_file():
        print("Creating project-local Python environment...", flush=True)
        venv.EnvBuilder(with_pip=True).create(ROOT / ".venv")
    if Path(sys.executable).resolve() != executable.resolve():
        return subprocess.call([str(executable), str(Path(__file__).resolve()), *sys.argv[1:]], cwd=ROOT)
    requirements = ROOT / "requirements.txt"
    stamp = ROOT / ".venv" / ".requirements.sha256"
    digest = hashlib.sha256(requirements.read_bytes()).hexdigest()
    probe = subprocess.run([str(executable), "-c", "import streamlit, copilot, faster_whisper, piper"], capture_output=True)
    if probe.returncode or not stamp.exists() or stamp.read_text(encoding="utf-8") != digest:
        run([executable, "-m", "pip", "install", "-r", requirements])
        run([executable, "-m", "pip", "check"])
        stamp.write_text(digest, encoding="utf-8")
    return None


def login_copilot():
    executable = shutil.which("copilot")
    if not executable:
        raise RuntimeError(
            "GitHub Copilot CLI was not found. Install it with winget install GitHub.Copilot "
            "or npm install -g @github/copilot, open a new terminal, then run start.bat --login."
        )
    print("Opening GitHub Copilot sign-in. Complete authorization in your browser to continue...", flush=True)
    run([executable, "login"])


def ensure_copilot(login_if_needed=True):
    from coach.copilot import Copilot, CopilotLoginRequired

    print("Checking GitHub Copilot authentication and model access...", flush=True)
    client = Copilot()
    try:
        models = client.models()
    except CopilotLoginRequired:
        if not login_if_needed:
            raise
        login_copilot()
        models = client.models()
    if not models:
        raise RuntimeError("Your Copilot account exposes no chat models. Check subscription and organization policy.")
    print("Copilot is ready. Chat uses your account allowance; no chat weights are downloaded.", flush=True)


def ensure_voice_models():
    model_files = {
            "whisper-small/model.bin": "https://huggingface.co/Systran/faster-whisper-small/resolve/main/model.bin",
            "whisper-small/config.json": "https://huggingface.co/Systran/faster-whisper-small/resolve/main/config.json",
            "whisper-small/tokenizer.json": "https://huggingface.co/Systran/faster-whisper-small/resolve/main/tokenizer.json",
            "whisper-small/vocabulary.txt": "https://huggingface.co/Systran/faster-whisper-small/resolve/main/vocabulary.txt",
            "voices/nl_NL-mls-medium.onnx": "https://huggingface.co/rhasspy/piper-voices/resolve/main/nl/nl_NL/mls/medium/nl_NL-mls-medium.onnx",
            "voices/nl_NL-mls-medium.onnx.json": "https://huggingface.co/rhasspy/piper-voices/resolve/main/nl/nl_NL/mls/medium/nl_NL-mls-medium.onnx.json",
            "voices/MODEL_CARD": "https://huggingface.co/rhasspy/piper-voices/raw/main/nl/nl_NL/mls/medium/MODEL_CARD",
    }
    for relative, url in model_files.items():
        path = LOCAL.joinpath(*relative.split("/"))
        if not path.is_file() or not path.stat().st_size:
            download(url, path)


def ensure_index():
    from coach.rag import Index

    index = Index(ROOT)
    print(f"Local curriculum search ready: {len(index.searchable)} passages. No embedding service is needed.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Show prerequisites without installing or starting anything.")
    parser.add_argument("--login", action="store_true", help="Sign in to GitHub Copilot before continuing startup.")
    parser.add_argument("--setup-only", action="store_true", help="Check Copilot and set up local voice/search prerequisites without opening the app.")
    args = parser.parse_args()
    if os.name != "nt":
        raise RuntimeError("This launcher is for Windows.")
    if args.check:
        print(f"Project: Dutch-CoEducator\nLocation: {ROOT}")
        print(f"Python: {sys.version.split()[0]}")
        print(f"Virtual environment: {(ROOT / '.venv' / 'Scripts' / 'python.exe').is_file()}")
        print(f"Copilot SDK installed: {importlib.util.find_spec('copilot') is not None}")
        print(f"Copilot login CLI: {shutil.which('copilot') or 'not installed'}")
        print("Chat backend: GitHub Copilot (sign-in is checked during startup)")
        print(f"Curriculum documents: {len(list((ROOT / 'curriculum').glob('DUTCH-*.md')))}")
        print(f"Model storage: {LOCAL}")
        return 0
    code = ensure_python()
    if code is not None:
        return code
    print("Dutch-CoEducator\nChat uses GitHub Copilot over the internet and your account allowance.\nVoice and curriculum search remain local. Enable cloud chat consent in the app.\nKeep this window open while using the app.", flush=True)
    if args.login:
        login_copilot()
    ensure_copilot(login_if_needed=not args.login)
    ensure_voice_models()
    ensure_index()
    app = None
    try:
        if args.setup_only:
            print("Copilot, local voice models and curriculum search are ready.", flush=True)
            return 0
        # Do not attach to or terminate another app already using this port.
        import socket
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", 8501)) == 0:
                raise RuntimeError("Port 8501 is already occupied. Close that app or run Streamlit manually on another port.")
        app = subprocess.Popen([
            sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
            "--server.address", "127.0.0.1", "--server.port", "8501",
            "--server.headless", "true", "--browser.gatherUsageStats", "false",
        ], cwd=ROOT)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(60):
            if app.poll() is not None:
                raise RuntimeError("Streamlit exited before becoming ready.")
            try:
                with opener.open("http://127.0.0.1:8501/_stcore/health", timeout=2) as response:
                    if response.read().strip() == b"ok":
                        break
            except (urllib.error.URLError, OSError, TimeoutError):
                time.sleep(1)
        else:
            raise RuntimeError("Streamlit did not become ready within 60 seconds.")
        webbrowser.open("http://127.0.0.1:8501")
        print("Dutch-CoEducator ready: http://127.0.0.1:8501\nPress Ctrl+C here to stop the app.", flush=True)
        return app.wait()
    finally:
        for process in (app,):
            if process is not None and process.poll() is None:
                process.terminate()
                process.wait(timeout=20)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nLocal services started by this launcher have been stopped.")
        sys.exit(0)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"\nStartup error: {error}", file=sys.stderr)
        sys.exit(1)
