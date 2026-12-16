from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from config import Settings
from databricks_service import DatabricksService, Result, quote_identifier
from presentation import safe_csv, unique_columns


@pytest.fixture
def settings():
    return Settings(
        hostname="example.azuredatabricks.net", http_path="/sql/1.0/warehouses/123",
        token="test-secret", client_id="", client_secret="",
        catalog="main", schema="sales", max_rows=2,
        ai_provider="openai", ai_model="", ai_key="", ai_base_url="",
        azure_endpoint="", azure_version="2024-10-21",
    )


def test_result_cap_and_resources_closed(settings):
    connection = MagicMock()
    cursor = connection.__enter__.return_value.cursor.return_value.__enter__.return_value
    cursor.description = [("value",)]
    cursor.fetchmany.return_value = [(1,), (2,), (3,)]
    with patch("databricks_service.sql.connect", return_value=connection):
        result = DatabricksService(settings).query("SELECT 1 AS value")
    assert result.rows == [[1], [2]]
    assert result.truncated
    cursor.fetchmany.assert_called_once_with(3)
    connection.__exit__.assert_called_once()


def test_invalid_sql_never_connects(settings):
    with patch("databricks_service.sql.connect") as connect:
        with pytest.raises(ValueError):
            DatabricksService(settings).query("DELETE FROM orders")
        connect.assert_not_called()


def test_metadata_is_parameterized(settings):
    service = DatabricksService(replace(settings, schema="sales' OR 1=1 --"))
    with patch.object(service, "_query", return_value=Result([], [])) as query:
        service.schema_metadata()
    statement, parameters = query.call_args.args
    assert "WHERE table_schema = ?" in statement
    assert settings.schema not in statement
    assert parameters == ["sales' OR 1=1 --"]


def test_identifier_escaping():
    assert quote_identifier("a`b") == "`a``b`"


def test_secrets_redacted(settings):
    assert settings.token not in settings.redact(ValueError("error test-secret"))
    assert settings.token not in repr(settings)


def test_csv_formula_protection():
    csv = safe_csv(Result(["label", "value"], [["=SUM(A1)", 5], [" @unsafe", -2]]))
    assert "'=SUM(A1)" in csv
    assert "' @unsafe" in csv
    assert ",-2" in csv


def test_duplicate_column_names():
    assert unique_columns(["a", "a", "a_2"]) == ["a", "a_2", "a_2_2"]


def test_workspace_listing_caps_and_exposes_only_selected_fields(settings):
    jobs = [SimpleNamespace(job_id=i, settings=SimpleNamespace(name=f"job {i}", secret="not exposed")) for i in range(5)]
    with patch("databricks_service.WorkspaceClient") as workspace:
        workspace.return_value.jobs.list.return_value = iter(jobs)
        result = DatabricksService(settings).list_jobs()
    assert result.columns == ["job_id", "name"]
    assert result.rows == [[0, "job 0"], [1, "job 1"]]
    assert result.truncated
    assert "not exposed" not in repr(result)


def test_oauth_connection_uses_credential_provider(settings):
    settings = replace(settings, token="", client_id="client", client_secret="secret")
    with patch("databricks_service.sql.connect") as connect, \
         patch("databricks_service.Config") as config, \
         patch("databricks_service.oauth_service_principal", return_value="provider") as oauth:
        DatabricksService(settings).connection()
        arguments = connect.call_args.kwargs
        assert "access_token" not in arguments
        assert arguments["credentials_provider"]() == "provider"
        config.assert_called_once_with(
            host="https://example.azuredatabricks.net", client_id="client",
            client_secret="secret", auth_type="oauth-m2m",
        )
        oauth.assert_called_once_with(config.return_value)


def test_invalid_job_id_never_calls_workspace(settings):
    with patch("databricks_service.WorkspaceClient") as workspace:
        with pytest.raises(ValueError):
            DatabricksService(settings).list_job_runs(True)
        workspace.assert_not_called()
