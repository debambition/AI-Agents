import pandas as pd
import streamlit as st

from assistant import QuestionAssistant, execute_plan
from config import Settings
from databricks_service import DatabricksService
from presentation import safe_csv, unique_columns


st.set_page_config(page_title="Ask Databricks", page_icon="💬", layout="wide")
st.title("Ask Databricks")
st.caption("Ask about your data, jobs, clusters, and workspace folders. Review every AI request before execution.")

try:
    settings = Settings.from_env()
    service = DatabricksService(settings)
except ValueError as error:
    st.info("Start by copying .env.example to .env and filling in your Databricks connection details.")
    st.error(str(error))
    st.code("Copy-Item .env.example .env\n# Edit .env locally, then restart Streamlit.", language="powershell")
    st.stop()

with st.sidebar:
    st.header("Connection")
    st.text(settings.hostname)
    st.caption(f"Schema: {settings.catalog}.{settings.schema} · Result cap: {settings.max_rows} rows")
    st.warning("Use a read-only Databricks identity. SQL validation alone is not a security boundary.")
    if st.button("Test SQL connection"):
        try:
            with st.spinner("Connecting…"):
                service.query("SELECT 1 AS connection_ok")
            st.success("SQL warehouse connection succeeded.")
        except Exception as error:
            st.error(settings.redact(error))
    st.caption("The SQL warehouse may need time to start. Warehouse queries can incur costs.")
    if st.button("Clear local session"):
        st.session_state.clear()
        st.rerun()


def show_result(result, key):
    if result.sql:
        with st.expander("Executed SQL"):
            st.code(result.sql, language="sql")
    st.dataframe(pd.DataFrame(result.rows, columns=unique_columns(result.columns)), hide_index=True)
    st.caption(f"{len(result.rows)} rows returned. Workspace listings only include objects visible to your identity.")
    if result.truncated:
        st.warning("Result was truncated. Narrow the request; this is not the full result set.")
    st.download_button("Download CSV", safe_csv(result), "databricks-results.csv", "text/csv", key=key)


chat_tab, sql_tab, workspace_tab = st.tabs(["Ask a question", "Manual SQL / schema", "Workspace browser"])

with chat_tab:
    st.info("AI is optional. Manual SQL and workspace browsing work without an AI key.")
    consent = st.checkbox(
        "Allow my questions, recent chat text, and selected schema metadata to be sent to the configured AI provider.",
        key="ai_consent",
    )
    include_schema = st.checkbox("Include column metadata for the configured schema (needed for data questions).", value=True)
    st.caption("Row values are not sent during planning. You can separately opt in to an explanation after execution.")
    history = st.session_state.setdefault("history", [])
    for index, message in enumerate(history):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if "result" in message:
                show_result(message["result"], f"chat_csv_{index}")
                if message.get("summary"):
                    st.markdown(message["summary"])
                elif consent:
                    if st.button("Send up to 20 result rows to AI for an explanation", key=f"explain_{index}"):
                        try:
                            with st.spinner("Explaining results…"):
                                message["summary"] = QuestionAssistant(settings).summarize(
                                    message["question"], message["result"],
                                )
                            st.rerun()
                        except Exception as error:
                            st.error(settings.redact(error))

    pending = st.session_state.get("pending")
    question = st.chat_input("Example: Which clusters are running?", disabled=not consent or pending is not None)
    if question:
        try:
            assistant = QuestionAssistant(settings)
            with st.spinner("Preparing a request for your review…"):
                metadata = None
                if include_schema:
                    try:
                        metadata = service.schema_metadata()
                    except Exception:
                        st.warning("Schema metadata could not be loaded. Workspace questions can still work; for data questions check catalog/schema permissions.")
                plan = assistant.plan(question, metadata, history)
            history.append({"role": "user", "content": question})
            if plan["action"] == "clarify":
                history.append({"role": "assistant", "content": plan["explanation"]})
            else:
                st.session_state["pending"] = {"plan": plan, "question": question}
            st.rerun()
        except Exception as error:
            st.error(settings.redact(error))

    if pending:
        st.subheader("Review proposed request")
        plan = pending["plan"]
        st.write(plan["explanation"])
        if plan["action"] == "sql":
            st.code(plan["sql"], language="sql")
        else:
            st.json({key: value for key, value in plan.items() if key != "explanation"})
        approve, cancel = st.columns(2)
        if approve.button("Approve and run", type="primary"):
            try:
                with st.spinner("Reading Databricks…"):
                    result = execute_plan(service, plan)
                history.append({
                    "role": "assistant", "content": plan["explanation"],
                    "question": pending["question"], "result": result,
                })
                del st.session_state["pending"]
                st.rerun()
            except Exception as error:
                st.error(settings.redact(error))
        if cancel.button("Cancel request"):
            history.append({"role": "assistant", "content": "Request cancelled; nothing was executed."})
            del st.session_state["pending"]
            st.rerun()

with sql_tab:
    st.caption("This tab does not call the AI provider. Only SELECT queries with approved built-in functions are accepted.")
    with st.form("sql_form"):
        statement = st.text_area("SQL", "SELECT 1 AS connection_ok", height=180)
        run_sql = st.form_submit_button("Run read-only SQL", type="primary")
    if run_sql:
        st.session_state.pop("manual_result", None)
        try:
            with st.spinner("Running SQL…"):
                st.session_state["manual_result"] = service.query(statement)
        except Exception as error:
            st.error(settings.redact(error))
    if "manual_result" in st.session_state:
        show_result(st.session_state["manual_result"], "manual_csv")
    if st.button("Load schema columns"):
        try:
            with st.spinner("Reading column metadata…"):
                st.session_state["schema_result"] = service.schema_metadata()
        except Exception as error:
            st.error(settings.redact(error))
    if "schema_result" in st.session_state:
        show_result(st.session_state["schema_result"], "schema_csv")

with workspace_tab:
    st.caption("Read-only API listings; no AI required. Folder listings include notebooks, subfolders, and other objects, without exporting their contents.")
    with st.form("workspace_form"):
        operation = st.selectbox("Operation", ["List jobs", "List clusters", "List folder contents", "List job runs"])
        path = st.text_input("Workspace folder path", "/Users")
        job_id = st.number_input("Job ID (for job runs)", min_value=1, value=1, step=1)
        run_operation = st.form_submit_button("Read workspace", type="primary")
    if run_operation:
        st.session_state.pop("workspace_result", None)
        try:
            with st.spinner("Reading workspace…"):
                if operation == "List jobs":
                    result = service.list_jobs()
                elif operation == "List clusters":
                    result = service.list_clusters()
                elif operation == "List folder contents":
                    result = service.list_notebooks(path)
                else:
                    result = service.list_job_runs(int(job_id))
                st.session_state["workspace_result"] = result
        except Exception as error:
            st.error(settings.redact(error))
    if "workspace_result" in st.session_state:
        show_result(st.session_state["workspace_result"], "workspace_csv")
