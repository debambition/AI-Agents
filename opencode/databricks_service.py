"""Only read operations are exposed to the UI and the AI planner."""

from dataclasses import dataclass
from itertools import islice

from databricks import sql
from databricks.sdk import WorkspaceClient
from databricks.sdk.core import Config, oauth_service_principal

from config import Settings
from safety import bounded_sql


def quote_identifier(value: str) -> str:
    return "`" + value.replace("`", "``") + "`"


@dataclass
class Result:
    columns: list[str]
    rows: list[list]
    truncated: bool = False
    sql: str | None = None


class DatabricksService:
    def __init__(self, settings: Settings):
        settings.validate_databricks()
        self.settings = settings

    def connection(self):
        s = self.settings
        options = dict(server_hostname=s.hostname, http_path=s.http_path)
        if s.token:
            options["access_token"] = s.token
        else:
            def credentials_provider():
                return oauth_service_principal(Config(
                    host=f"https://{s.hostname}", client_id=s.client_id,
                    client_secret=s.client_secret, auth_type="oauth-m2m",
                ))
            options["credentials_provider"] = credentials_provider
        return sql.connect(**options)

    def workspace(self):
        s = self.settings
        if s.token:
            return WorkspaceClient(host=f"https://{s.hostname}", token=s.token, auth_type="pat")
        return WorkspaceClient(
            host=f"https://{s.hostname}", client_id=s.client_id,
            client_secret=s.client_secret, auth_type="oauth-m2m",
        )

    def _query(self, statement, parameters=None, limit=None):
        cap = limit if limit is not None else self.settings.max_rows
        with self.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(statement, parameters=parameters)
                columns = [column[0] for column in cursor.description]
                rows = [list(row) for row in cursor.fetchmany(cap + 1)]
        return Result(columns, rows[:cap], len(rows) > cap, statement)

    def query(self, statement: str):
        return self._query(bounded_sql(statement, self.settings.max_rows))

    def schema_metadata(self):
        # Fixed, parameterized metadata query; no table data is loaded here.
        catalog = quote_identifier(self.settings.catalog)
        statement = f"""
            SELECT table_catalog, table_schema, table_name, column_name, data_type
            FROM {catalog}.information_schema.columns
            WHERE table_schema = ?
            ORDER BY table_name, ordinal_position LIMIT 501
        """
        return self._query(statement, [self.settings.schema], limit=500)

    def _list_result(self, columns, items, mapper):
        cap = self.settings.max_rows
        rows = [mapper(item) for item in islice(items, cap + 1)]
        return Result(columns, rows[:cap], len(rows) > cap)

    def list_jobs(self):
        return self._list_result(
            ["job_id", "name"], self.workspace().jobs.list(),
            lambda job: [job.job_id, job.settings.name if job.settings else None],
        )

    def list_clusters(self):
        return self._list_result(
            ["cluster_id", "name", "state", "spark_version"],
            self.workspace().clusters.list(),
            lambda cluster: [cluster.cluster_id, cluster.cluster_name,
                             cluster.state.value if cluster.state else None,
                             cluster.spark_version],
        )

    def list_notebooks(self, path: str):
        if not isinstance(path, str) or not path.startswith("/") or len(path) > 2048:
            raise ValueError("Enter an absolute workspace folder path, such as /Users/you@example.com.")
        # Non-recursive: users can choose a subfolder in another request.
        return self._list_result(
            ["path", "object_type", "language"], self.workspace().workspace.list(path),
            lambda obj: [obj.path, obj.object_type.value if obj.object_type else None,
                         obj.language.value if obj.language else None],
        )

    def list_job_runs(self, job_id: int):
        if type(job_id) is not int or job_id <= 0:
            raise ValueError("Job ID must be a positive integer.")
        return self._list_result(
            ["run_id", "job_id", "run_name", "start_time_ms", "life_cycle_state", "result_state"],
            self.workspace().jobs.list_runs(job_id=job_id),
            lambda run: [run.run_id, run.job_id, run.run_name, run.start_time,
                         run.state.life_cycle_state.value if run.state and run.state.life_cycle_state else None,
                         run.state.result_state.value if run.state and run.state.result_state else None],
        )
