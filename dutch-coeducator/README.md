# Dutch-CoEducator

Dutch-CoEducator is a browser chatbot using your GitHub Copilot account, grounded
in the existing A1–B2 syllabi and sentence banks. Curriculum retrieval and voice
processing run locally; chat inference runs through Copilot over the internet.
The original curriculum and Copilot teaching skill remain available.
The app reads that skill for teaching rules and reuses the student-record helper.
All eight learning documents live together in [curriculum](curriculum/).
Their reference IDs and same-folder companion links remain unchanged.

## Start on Windows

Python 3.11+ and a Copilot-enabled GitHub account are required. Install the
the [GitHub Copilot CLI](https://docs.github.com/en/copilot/get-started/cli-quickstart).
VS Code sign-in alone may not provide the credentials used by the SDK:

```powershell
winget install GitHub.Copilot
```

If you just installed the CLI, open a new terminal so it is on PATH. Startup
automatically runs `copilot login` when the SDK reports missing authentication,
waits for browser authorization, then checks access again before continuing.
Already-authenticated launches skip login. A cancelled or unsuccessful login
stops startup rather than opening the app or retrying indefinitely. Subscription, model
availability and organization policies apply. Each prompt counts toward your
Copilot usage allowance; this is not unlimited or offline chat.

Then double-click [start.bat](start.bat), or run it from a terminal:

```powershell
.\start.bat
```

The launcher creates/restores `.venv`, installs declared dependencies when
needed, checks Copilot authentication/model access, downloads missing local voice
models, prepares curriculum search, checks app readiness, and opens the browser.
It does not send a chat prompt during setup or modify existing student profiles.
First setup needs internet and disk space for the SDK runtime and voice models;
later launches reuse those files. The SDK downloads its checksummed, compatible
runtime into `%LOCALAPPDATA%\copilot-sdk`; VS Code does not need to remain open.
The dependency is named `microsoft-copilot-sdk` following the official SDK rename;
its Python import remains `copilot`.

Whisper and Piper models are stored in `Local-Model\whisper-small` and
`Local-Model\voices`. Existing files are reused. Public prerequisite downloads
do not upload curriculum or student data. `Local-Model` is excluded from version
control. Ollama is no longer used, installed, started or contacted. Existing
`Local-Model\ollama` downloads are left untouched, not deleted automatically.
The existing `dutch-teacher` skill identifier and file paths are also retained
so current integrations continue to work.
Interrupted `.partial` downloads are reported, not silently overwritten.
Close the existing setup process before removing a stale partial file.

Keep the console open. Press **Ctrl+C** to stop the app.
Port 8501 must be free. Startup errors stop setup and remain visible.

Optional commands:

```powershell
.\start.bat --check
.\start.bat --setup-only
.\start.bat --login
```

`--check` only reports prerequisites; it installs and starts nothing.
`--login` explicitly runs Copilot OAuth sign-in before continuing normal startup;
combine it with `--setup-only` to sign in and prepare prerequisites without opening
the app. `--check` remains read-only even when combined with `--login`.
`--setup-only` checks Copilot and prepares local voice/search prerequisites without
opening Streamlit. If the login CLI is missing, startup reports installation
instructions. Login uses the CLI's credential storage; the app never asks for or
writes tokens into project files.

### Manual setup

```powershell
py -3 -m venv .venv
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
& ".\.venv\Scripts\python.exe" -m streamlit run app.py
```

Open <http://127.0.0.1:8501>. The app binds to loopback, not your network.

Select **Check Copilot sign-in / models** in the sidebar to verify access without
sending a teaching prompt. The default model is `auto`; you can enter a model ID
available to your account. Enable **Allow chat context to be sent to Copilot**
before sending messages, or click **Enable Copilot chat** beside the disabled
chat input after selecting a student/chat-only session. The button explicitly
enables the same consent checkbox; signing in alone does not enable cloud chat.
There is no silent fallback to another provider.

Curriculum search is built automatically in memory using local BM25 keyword
ranking, not embeddings. Only the eight curriculum Markdown documents are
searched, never student reports, chat transcripts, slides or arbitrary workspace
files. Documents are loaded exclusively from `curriculum`. Use Dutch or English
topic words or exact reference IDs; keyword search does not understand synonyms
as an embedding model would. No-match queries supply no sources, allowing intake
or a clarification rather than fabricated references.
The presentation decks are supplementary
non-indexed assets, not verified curriculum. Changed documents invalidate the
cached search automatically. **Refresh local curriculum search** also reloads
it manually. The old `.rag\index.json` embedding index is ignored and left intact.

## Conversation and source references

Select a non-identifying alias to load or create its learning profile. Saving
can be disabled for chat-only practice. New learners start with a short intake;
returning learners use their saved checkpoint. Ask for vocabulary, sentence
formation, role-play, or an exact reference such as `A2-EX-A-01`.

Examples:

- `Create sentence practice using A2-BANK-SEC02.`
- `Practise A1-S001 through A1-S005.`
- `Ask me B2-EX-A-01 without the answer.`

Exact reference requests preserve sentence ranges; general conversation uses
local keyword retrieval. Unknown references fail explicitly. Answer-key passages
are excluded from keyword search and require explicit requests.
Responses include viewable, verified sources. Model-generated observations and
teaching quality are provisional, not official CEFR assessments. Small models
can make mistakes; invalid structured responses or citations are rejected,
not silently converted into successful lessons.
Replies allow at most one question mark, including examples and translations.
If a model exceeds this limit, the coach requests one replacement using the same
context; this can consume an additional Copilot request. Only a validated
replacement is accepted. If it still fails, an error is shown and no progress
is saved.
Copilot's strict response schema carries flexible learning updates as a
JSON-encoded string. The adapter decodes and validates it before passing the
usual learning-update object to the coach; student report formats are unchanged.

## Voice input and spoken replies

Microphone recording requires browser permission. Transcription runs locally
using faster-whisper, with no runtime model downloads:

The dependency manifest constrains PyAV below version 19 because
faster-whisper 1.2.1 passes an audio-decoding option removed in PyAV 19.

```powershell
& ".\.venv\Scripts\python.exe" -c "from faster_whisper.utils import download_model; from pathlib import Path; download_model('small', output_dir=str(Path('Local-Model') / 'whisper-small'))"
```

This command explicitly downloads a multilingual speech model (several hundred
MB). Select that folder in the app, record, transcribe, then correct and send
the transcript. Audio is held in memory, not saved to student reports.
Transcription does not assess pronunciation, speaking fluency, or listening.

**Listen in Dutch** uses a local Dutch Piper voice. Download the voice once:

```powershell
New-Item -ItemType Directory -Force ".\Local-Model\voices"
& ".\.venv\Scripts\python.exe" -m piper.download_voices nl_NL-mls-medium --download-dir ".\Local-Model\voices"
```

Select `nl_NL-mls-medium.onnx` in the sidebar. Synthesis runs locally and WAV
bytes remain in memory. The app rejects non-Dutch voices rather than silently
substituting an English one.

[Piper](https://github.com/OHF-Voice/piper1-gpl) is GPL-3.0-or-later.
The [Dutch MLS voice](https://huggingface.co/rhasspy/piper-voices/blob/main/nl/nl_NL/mls/medium/MODEL_CARD)
uses the [Multilingual LibriSpeech dataset](https://www.openslr.org/94/) under
CC-BY 4.0; retain its model card and attribution when redistributing the model.

## Student records and privacy

The existing format is preserved:

```text
report\students\<alias>\profile.json
report\students\<alias>\history.jsonl
```

The app sends the current message, up to 12 recent conversation messages,
the current learning checkpoint, teaching instructions and retrieved curriculum
excerpts to Copilot. It does not attach student report files, aliases, raw audio,
slides or the full workspace. Do not enter sensitive information; anonymization
is not guaranteed. Copilot account and organization data policies apply.

Each teaching request uses a new tool-free SDK session with temporary local
configuration/session storage outside the workspace, removed on normal completion
or failure. The runtime keeps the CLI's normal credential home (`COPILOT_HOME`,
or its default) and keychain access so successful browser login is reused; it
does not copy tokens into the temporary session or project folder. File,
shell, skill and cross-session memory access are disabled; the model cannot
manage student records. Abnormal process termination may leave temporary runtime
files in the operating system's temp directory.

Only learning summaries are persisted in student reports, not full chat transcripts, raw audio,
personal background, or sensitive details. Messages remain in browser-session
memory and clear on student changes; saved learning checkpoints survive restart.
The model is instructed to anonymize observations, but this is not a guaranteed
automated personal-data detector: avoid sharing sensitive information and review
your checkpoints.

**End session** saves a history record. Close the current session before
switching students; selection also closes it automatically. Closing the browser
abruptly may leave an unfinished active snapshot rather than a completed history
record. Stale writes and corrupt records fail without overwriting newer progress.
Failed saves retain an exportable pending checkpoint and block new turns.

Aliases separate records but provide no authentication, encryption, or access
control. Anyone with access to the workspace can read them, and OneDrive may
sync them. Do not expose this app publicly. Git ignore rules are not privacy
controls. For shared/public use, authenticated accounts and stronger storage
controls require additional implementation.

## Tests

```powershell
& ".\.venv\Scripts\python.exe" -m unittest discover -s tests -v
& ".\.venv\Scripts\python.exe" -m unittest discover -s ".github\skills\dutch-teacher\scripts" -p "test_student_records.py" -v
```

Automated tests use temporary student records and deterministic Copilot doubles,
not actual learner data or paid chat requests. Live chat depends on Copilot
sign-in, internet connectivity, model access and usage limits. Microphone and
speech quality depend on local voice models, hardware and browser permissions.
