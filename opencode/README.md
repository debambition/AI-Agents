# Ask Databricks

A local Python/Streamlit app for asking questions about Databricks data and your
workspace. It supports:

- Natural-language questions with **review and approval before execution**.
- SQL warehouse queries, result tables, executed SQL, and CSV downloads.
- Read-only listings of jobs, clusters, workspace folder contents, and job runs.
- Manual SQL and workspace browsing **without an AI subscription**.
- Optional AI explanations, with separate consent before sending result rows.
- PAT authentication or Databricks OAuth machine-to-machine authentication.

## 1. Install and run (Windows PowerShell)

Requires Python 3.11–3.13 and network access to your Databricks workspace.
Run in this project folder:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` locally in your editor. Do not paste secrets into chat or commit them.
Set these Databricks values:

| Variable | Where to get it |
| --- | --- |
| `DATABRICKS_SERVER_HOSTNAME` | SQL Warehouses → your warehouse → Connection details → Server hostname; no `https://` |
| `DATABRICKS_HTTP_PATH` | Same page → HTTP path |
| `DATABRICKS_TOKEN` | A personal access token, if your administrator permits PATs |
| `DATABRICKS_CATALOG` | The Unity Catalog catalog containing your tables |
| `DATABRICKS_SCHEMA` | The schema containing your tables |

For OAuth M2M, leave `DATABRICKS_TOKEN` empty and set `DATABRICKS_CLIENT_ID` and
`DATABRICKS_CLIENT_SECRET` for a provisioned Databricks service principal instead.
This is Databricks OAuth M2M, not arbitrary Azure Entra client-secret authentication.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Open the local URL displayed by Streamlit (usually `http://127.0.0.1:8501`).
Click **Test SQL connection** first. Restart the app after editing `.env`;
environment variables already set in the process take precedence over `.env`.
Using the venv's Python directly avoids PowerShell activation-policy issues.

On macOS/Linux, use `python3 -m venv .venv` and `.venv/bin/python` instead.

## 2. Enable natural-language questions (optional)

A SQL warehouse executes SQL but does not itself translate natural language.
An approved language model endpoint is required for the chat tab.

### OpenAI

Set `AI_PROVIDER=openai`, `AI_API_KEY` to your API key, and `AI_MODEL` to a model
available to your account that supports Chat Completions and JSON object output.
API access/billing is separate from a ChatGPT subscription.

### Azure OpenAI

Set `AI_PROVIDER=azure`, `AI_API_KEY`, `AZURE_OPENAI_ENDPOINT`, and `AI_MODEL`
to your **deployment name**. Set `AZURE_OPENAI_API_VERSION` to an API version
supported by your deployment (the template has a starting default).

### Compatible endpoint, including Databricks

Set `AI_PROVIDER=compatible`, `AI_API_KEY`, `AI_BASE_URL`, and `AI_MODEL`.
For a compatible Databricks model endpoint, the base URL is typically
`https://YOUR_WORKSPACE_HOST/serving-endpoints` and the model is the endpoint name.
The endpoint must support the OpenAI Chat Completions request format **and**
`response_format={"type":"json_object"}`. Not every Databricks endpoint supports
these features. A SQL warehouse is not a model endpoint. Set `AI_API_KEY`
separately even when using the same PAT; M2M AI token refresh is not implemented.

Only connect to providers approved for your organization's data. The app asks
for consent before sending questions, recent chat text, and column metadata.
Result rows stay local by default. The explanation button separately sends up
to 20 rows. Previously generated explanations are not included in planning
history, but your own chat text can contain sensitive information.

## 3. Ask questions

Examples (data questions depend on the tables in your configured schema):

- “What tables and columns are available?”
- “What were total sales last month?” (requires a relevant sales table)
- “Which clusters are running?”
- “List my jobs.”
- “Show recent runs for job 123.”
- “List notebooks in /Users/me@example.com.”

For data questions, leave **Include column metadata** enabled. The app reads
up to 500 columns from the configured catalog's `information_schema.columns`.
This requires Unity Catalog. If your schema is larger, use a smaller schema or
extend the metadata discovery before relying on AI-generated queries.
Legacy Hive Metastore metadata discovery is not implemented; manual SQL can
still query tables to which your identity has access.

For workspace-only questions, turn column metadata off to avoid unnecessary
warehouse queries. Review the SQL or API action and click **Approve and run**.
The app asks for clarification when schema information or business definitions
are missing. Complex analysis may require multiple questions. Results from a
previous query are not automatically sent to the model for follow-up questions.

Folder browsing is non-recursive and does not read notebook source. This starter
does not start/stop clusters, execute notebooks, change jobs, or inspect every
workspace configuration setting. Workspace listings are limited to resources
visible to the configured identity, not necessarily the entire workspace.

## Security and operational limitations

- **Use a dedicated least-privilege identity.** Grant warehouse `CAN USE`,
  `USE CATALOG`, `USE SCHEMA`, and `SELECT` only on approved tables/views. Do not
  grant table write privileges or execution access to dangerous custom UDFs.
  Use the minimum view permissions needed for workspace objects as well.
- The SQL parser rejects writes, multiple statements, custom/unknown functions,
  secret lookups, and qualified functions. This intentionally rejects some valid
  analytical SQL. Review `safety.py` before extending the function allowlist.
  **Parser validation is defense in depth, not a sandbox or access-control boundary.**
- A result cap limits rows returned, not the amount of data scanned, cell sizes,
  execution time, or warehouse costs. Configure warehouse query timeouts and
  cost controls with your administrator. Expensive joins can still be expensive.
- CSV text cells that look like spreadsheet formulas are prefixed with an
  apostrophe. This means some exported text values differ from raw data.
- Chat and results live in Streamlit session memory, not a persistent database.
  Clear the session to remove them. Generated summaries may be inaccurate;
  verify them against SQL and result tables.
- This is a **local, single-user starter**, not a production multi-user service.
  Do not expose it publicly with shared credentials. Production deployment needs
  authentication, per-user authorization, secret management, auditing, and budgets.
- `.env` is ignored by Git, but that does **not** stop OneDrive or other backup
  software syncing it. Prefer managed secrets/environment variables in production.

## Tests

Offline tests use mocks; no Databricks credentials or AI key are needed:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

If connections fail, check hostname/path, expired tokens, workspace IP/network
restrictions, warehouse state, and permissions. SQL access does not automatically
grant access to workspace jobs/clusters. AI errors can indicate a missing model
deployment or an endpoint that does not support JSON output.

## References

- [Databricks SQL Connector for Python](https://docs.databricks.com/aws/en/dev-tools/python-sql-connector)
- [Databricks SDK workspace APIs](https://databricks-sdk-py.readthedocs.io/en/latest/workspace/workspace/workspace.html)
