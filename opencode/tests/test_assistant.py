from unittest.mock import Mock

import pytest

from assistant import execute_plan, validate_plan


@pytest.mark.parametrize("plan", [
    {"action": "delete_job", "explanation": "delete"},
    {"action": "sql", "explanation": "read", "sql": "DELETE FROM orders"},
    {"action": "list_jobs", "explanation": "read", "unexpected": "value"},
    {"action": "list_job_runs", "explanation": "read", "job_id": True},
    {"action": "list_job_runs", "explanation": "read", "job_id": "123"},
    {"action": "list_notebooks", "explanation": "read", "path": "relative"},
    {"action": [], "explanation": "read"},
])
def test_invalid_plans(plan):
    with pytest.raises(ValueError):
        validate_plan(plan)


def test_execute_sql_revalidates():
    service = Mock()
    with pytest.raises(ValueError):
        execute_plan(service, {"action": "sql", "explanation": "read", "sql": "DROP TABLE x"})
    service.query.assert_not_called()


def test_routes_only_approved_action():
    service = Mock()
    execute_plan(service, {"action": "list_job_runs", "explanation": "read", "job_id": 123})
    service.list_job_runs.assert_called_once_with(123)


def test_clarification_is_not_executable():
    with pytest.raises(ValueError):
        execute_plan(Mock(), {"action": "clarify", "explanation": "Which table?"})
