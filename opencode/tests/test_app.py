from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from config import Settings


APP = Path(__file__).resolve().parents[1] / "app.py"


def test_unconfigured_app_shows_setup_instead_of_crashing():
    with patch("config.Settings.from_env", side_effect=ValueError("Missing configuration")):
        app = AppTest.from_file(str(APP)).run(timeout=30)
    assert not app.exception
    assert "Missing configuration" in app.error[0].value


def test_configured_app_starts_without_network_calls():
    settings = Settings(
        hostname="example.azuredatabricks.net", http_path="/sql/1.0/warehouses/123",
        token="test-only", client_id="", client_secret="", catalog="main",
        schema="default", max_rows=200, ai_provider="openai", ai_model="",
        ai_key="", ai_base_url="", azure_endpoint="", azure_version="2024-10-21",
    )
    with patch("config.Settings.from_env", return_value=settings), \
         patch("databricks_service.sql.connect") as connect, \
         patch("databricks_service.WorkspaceClient") as workspace:
        app = AppTest.from_file(str(APP)).run(timeout=30)
    assert not app.exception
    assert len(app.tabs) == 3
    connect.assert_not_called()
    workspace.assert_not_called()
