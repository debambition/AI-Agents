"""Dutch-CoEducator: Copilot chat with local, reference-grounded retrieval."""

import json

import streamlit as st

from coach.conversation import respond
from coach.copilot import Copilot, DEFAULT_MODEL
from coach.rag import CoachError, Index, fingerprint
from coach.records import ROOT, storage
from coach.voice import synthesize, transcribe

st.set_page_config(page_title="Dutch-CoEducator", page_icon=":material/school:")
st.title("Dutch-CoEducator")
st.caption("A1 to B2 · Local retrieval · One learning step at a time")

for key, value in {
    "profile": None, "messages": [], "learning": {}, "saving": False,
    "selected": False, "pending": None, "voice_epoch": 0,
}.items():
    st.session_state.setdefault(key, value)
state = st.session_state


@st.cache_resource(max_entries=2)
def curriculum_index(document_fingerprint):
    return Index(ROOT)


def save_learning(learning, completed=False):
    if state.saving:
        profile = state.profile
        state.profile = storage.save(
            ROOT / "report", profile["student_alias"], profile["active_session_id"],
            profile["revision"], learning, completed,
        )
    state.learning = learning


def finish():
    save_learning(state.learning, completed=True)
    state.selected = False
    state.profile = None
    state.messages = []
    state.voice_epoch += 1


def accept_turn(text, result):
    save_learning(result["learning"])
    state.messages.extend([
        {"role": "user", "content": text},
        {"role": "assistant", "content": result["reply"],
         "sources": result["sources"], "speech": result["speech"]},
    ])
    state.pending = None


def enable_copilot_chat():
    state.cloud_consent = True


with st.sidebar:
    st.header("Session")
    st.caption("Aliases are not authenticated accounts. Reports may sync through OneDrive.")
    with st.form("student_selection"):
        alias = st.text_input("Non-identifying student alias", placeholder="learner-blue", key="alias_input")
        saving = st.checkbox("Automatically save learning progress", value=True, key="save_choice")
        selected = st.form_submit_button("Select student / start chat", key="select_student")
    if selected:
        try:
            if state.pending:
                raise CoachError("Resolve the unsaved turn before switching students.")
            # Validate selection before ending the outgoing session.
            if saving:
                storage.student_folder(ROOT / "report", alias)
            if state.selected:
                finish()
            profile = storage.begin(ROOT / "report", alias) if saving else None
            state.update(profile=profile, saving=saving, selected=True,
                         learning=profile["learning"] if profile else {}, messages=[], pending=None)
            state.voice_epoch += 1
            if state.learning.get("provisional_level"):
                opening = "Welcome back. Your saved learning checkpoint is loaded. Tell me which topic you want to review, or ask to continue your next task."
            else:
                opening = "Let's start with a short, low-pressure written conversation. Fictional details are fine.\n\n**Kun je iets over jezelf vertellen?**\n\n*Can you tell me a little about yourself?*"
            state.messages.append({"role": "assistant", "content": opening, "sources": [],
                                   "speech": "Kun je iets over jezelf vertellen?" if not state.learning.get("provisional_level") else ""})
            st.rerun()
        except (CoachError, OSError, ValueError) as error:
            st.error(str(error))
    if state.selected:
        st.caption(f"Active student: {state.profile['student_alias'] if state.profile else 'chat-only'}")
        if st.button("End session", key="end_session", disabled=state.pending is not None):
            try:
                finish()
                st.success("Session ended. Saved history includes the latest learning snapshot." if state.saving else "Chat-only session ended.")
            except (OSError, ValueError) as error:
                st.error(f"Session was not closed: {error}")
    st.divider()
    st.header("GitHub Copilot")
    chat_model = st.text_input("Copilot chat model", value=DEFAULT_MODEL, key="chat_model")
    cloud_consent = st.checkbox(
        "Allow chat context to be sent to Copilot", value=False, key="cloud_consent",
        help="Includes your messages, recent replies, learning checkpoint and retrieved curriculum excerpts.",
    )
    if st.button("Check Copilot sign-in / models", key="check_copilot"):
        try:
            models = Copilot().models()
            st.success("Copilot is authenticated. Chat usage counts toward your account allowance.")
            st.write(models)
        except CoachError as error:
            st.error(str(error))
    if st.button("Refresh local curriculum search", key="build_index"):
        try:
            curriculum_index.clear()
            index = curriculum_index(fingerprint(ROOT))
            st.success(f"Loaded {len(index.searchable)} curriculum passages locally. Student files are excluded.")
        except (CoachError, OSError, ValueError) as error:
            st.error(str(error))
    default_piper = str(ROOT / "Local-Model" / "voices" / "nl_NL-mls-medium.onnx")
    piper_path = st.text_input("Local Dutch Piper voice (.onnx)", value=default_piper, key="piper_path")

st.info("Chat uses your GitHub Copilot account over the internet and counts toward its usage allowance. Messages, recent replies, learning checkpoints and retrieved curriculum excerpts are sent to Copilot only after you enable the checkbox. Avoid personal or sensitive information. Audio recording, transcription and Dutch speech generation remain local; sending a reviewed transcript sends its text to Copilot. Reports may sync through OneDrive.")

if state.learning:
    with st.expander("Learning checkpoint", expanded=False):
        st.json(state.learning)
        st.download_button("Download checkpoint", json.dumps(state.learning, ensure_ascii=False, indent=2),
                           "dutch-checkpoint.json", "application/json", key="checkpoint")
if state.selected and state.saving and st.toggle("Show this student's completed session history", key="history_toggle"):
    try:
        _, history = storage.read_history(ROOT / "report" / "students" / state.profile["student_alias"])
        st.json(history)
    except (OSError, ValueError) as error:
        st.error(f"Could not read session history: {error}")

for number, message in enumerate(state.messages):
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("sources"):
            with st.expander("Verified curriculum sources"):
                for chunk in message["sources"]:
                    st.caption(f"{chunk.reference} · {chunk.filename} · {chunk.title}")
                    st.text(chunk.text)
        if message.get("speech") and st.button("Listen in Dutch", key=f"speak_{state.voice_epoch}_{number}"):
            try:
                with st.spinner("Generating speech locally..."):
                    audio = synthesize(message["speech"], piper_path)
                st.audio(audio, format="audio/wav", alt="Dutch-CoEducator's spoken response")
            except CoachError as error:
                st.error(str(error))

if state.pending:
    st.error("This generated turn could not be saved. No further practice will overwrite it.")
    st.download_button("Download unsaved checkpoint",
                       json.dumps(state.pending["result"]["learning"], ensure_ascii=False, indent=2),
                       "unsaved-checkpoint.json", "application/json", key="unsaved_checkpoint")
    if st.button("Retry saving this turn", key="retry_save"):
        try:
            accept_turn(state.pending["text"], state.pending["result"])
            st.rerun()
        except (OSError, ValueError) as error:
            st.error(f"Save still failed: {error}. For a stale revision, export the checkpoint before reloading.")
    if st.button("Discard unsaved turn and reload saved progress", key="discard_reload"):
        try:
            if state.saving:
                state.profile = storage.begin(ROOT / "report", state.profile["student_alias"])
                state.learning = state.profile["learning"]
            state.pending = None
            state.messages = []
            st.rerun()
        except (OSError, ValueError) as error:
            st.error(f"Reload failed: {error}")

if state.selected and not state.pending:
    if not cloud_consent:
        st.warning("Chat is disabled until you allow messages, recent replies, your learning checkpoint and curriculum excerpts to be sent to Copilot. Enable chat below to continue; your account's usage allowance applies.")
        st.button("Enable Copilot chat", key="enable_copilot_chat", type="primary",
                  on_click=enable_copilot_chat)
    voice_text = None
    with st.expander("Microphone conversation"):
        default_voice_model = str(ROOT / "Local-Model" / "whisper-small")
        model_path = st.text_input("Local faster-whisper model folder", value=default_voice_model, key="whisper_path")
        recording = st.audio_input("Record a short Dutch message", sample_rate=16000, key=f"microphone_{state.voice_epoch}")
        if st.button("Transcribe locally", disabled=recording is None, key="transcribe"):
            try:
                with st.spinner("Transcribing on this computer..."):
                    state[f"draft_{state.voice_epoch}"] = transcribe(recording.getvalue(), model_path)
            except CoachError as error:
                st.error(str(error))
        draft = st.text_area("Review and correct the transcript before sending", key=f"draft_{state.voice_epoch}")
        if st.button("Send reviewed transcript", key="send_voice", disabled=not draft.strip() or not cloud_consent):
            voice_text = draft
    placeholder = "Reply in Dutch, or request a curriculum reference..." if cloud_consent else "Click Enable Copilot chat above to start..."
    prompt = st.chat_input(placeholder, key="chat", max_chars=6000, submit_mode="disable", disabled=not cloud_consent)
    text = voice_text or prompt
    if text:
        try:
            if cloud_consent is not True:
                raise CoachError("Enable the Copilot chat consent checkbox before sending text.")
            with st.spinner("Retrieving curriculum and preparing your next step..."):
                client = Copilot()
                index = curriculum_index(fingerprint(ROOT))
                result = respond(ROOT, client, index, chat_model, text, state.messages, state.learning)
            state.pending = {"text": text, "result": result}
            accept_turn(text, result)
            st.rerun()
        except CoachError as error:
            st.error(str(error))
        except (OSError, ValueError) as error:
            st.error(f"Progress was not saved: {error}. Export or retry the pending turn.")
else:
    st.caption("Select a student alias, or turn off saving for chat-only practice. Enable Copilot chat consent to send messages. Curriculum search is prepared automatically.")
