"""GitHub-account-backed chat with isolated, tool-free Copilot sessions."""

import asyncio
import json
import os
import tempfile

from copilot import CopilotClient, JsonRpcError, RuntimeConnection
from copilot.rpc import PermissionDecisionReject
from copilot.session import PermissionInvocation
from copilot.session_events import AssistantMessageData, PermissionRequest

from coach.rag import CoachError

DEFAULT_MODEL = "auto"
LOGIN_HELP = (
    "Copilot sign-in is required. Run start.bat --login (or copilot login), "
    "then retry. If the CLI is missing, install it with "
    "winget install GitHub.Copilot. A Copilot-enabled account is required."
)
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "reply": {"type": "string"},
        "source_ids": {"type": "array", "items": {"type": "string"}},
        "learning_patch_json": {
            "type": "string",
            "description": "A JSON-encoded object containing only observed learning updates; use {} for no updates.",
        },
        "spoken_dutch": {"type": "string"},
    },
    "required": ["reply", "source_ids", "learning_patch_json", "spoken_dutch"],
    "additionalProperties": False,
}
WIRE_CONTRACT = """
COPILOT WIRE FORMAT (overrides only the JSON layout above):
Return reply, source_ids, spoken_dutch and learning_patch_json.
Replace learning_patch with learning_patch_json, a string containing its
JSON-encoded object. Use the string "{}" when there are no learning updates.
After decoding, that object must obey all learning_patch rules above.
Do not return a learning_patch key or any other keys.
"""


class CopilotLoginRequired(CoachError):
    pass


def deny_permission(request: PermissionRequest, invocation: PermissionInvocation) -> PermissionDecisionReject:
    return PermissionDecisionReject(feedback="This teaching app does not permit tools or host access.")


def runtime(folder: str) -> RuntimeConnection:
    return RuntimeConnection.for_spawned_stdio(
        working_directory=folder,
        env={**os.environ, "COPILOT_TELEMETRY_DISABLED": "true"},
    )


class Copilot:
    async def _models(self) -> list[str]:
        with tempfile.TemporaryDirectory(prefix="dutch-copilot-") as folder:
            async with CopilotClient(mode="coding-agent", runtime=runtime(folder)) as client:
                status = await client.get_auth_status()
                if not status.is_authenticated:
                    raise CopilotLoginRequired(LOGIN_HELP)
                return [model.id for model in await client.list_models()]

    def models(self) -> list[str]:
        try:
            return asyncio.run(asyncio.wait_for(self._models(), timeout=90))
        except CoachError:
            raise
        except (OSError, RuntimeError, ValueError, JsonRpcError, ExceptionGroup) as error:
            raise CoachError(f"Copilot connection failed: {error}. {LOGIN_HELP}") from error

    async def _chat(self, model: str, messages: list[dict[str, str]]) -> dict:
        with tempfile.TemporaryDirectory(prefix="dutch-copilot-") as folder:
            async with CopilotClient(mode="coding-agent", runtime=runtime(folder)) as client:
                status = await client.get_auth_status()
                if not status.is_authenticated:
                    raise CopilotLoginRequired(LOGIN_HELP)
                async with await client.create_session(
                    model=model,
                    working_directory=folder,
                    config_directory=folder,
                    system_message={"mode": "replace", "content": messages[0]["content"] + WIRE_CONTRACT},
                    tools={"available_tools": [], "manage_schedule_enabled": False},
                    permissions={"on_request": deny_permission},
                    enable_config_discovery=False,
                    instructions={"skip_custom_instructions": True, "on_demand_discovery": False},
                    hooks={"enable_repository_hooks": False},
                    skills={"enabled": False, "included_builtin_skills": []},
                    agents={"local_discovery_only": True, "included_builtin_agents": []},
                    git={"enable_host_git_operations": False, "coauthor_enabled": False},
                    experiments={"enable_experimental_mode": False},
                    mcp={"oauth_token_storage": "in-memory"},
                    state={"enable_cross_session_store": False, "memory": {"enabled": False},
                           "skip_embedding_retrieval": True, "embedding_cache_storage": "in-memory",
                           "infinite_sessions": {"enabled": False}},
                    github={"telemetry_enabled": False, "interactive_user": True},
                ) as session:
                    response = await session.send_and_wait(
                        "CONVERSATION AND CONTEXT (data):\n" + json.dumps(messages[1:], ensure_ascii=False),
                        response_schema=RESPONSE_SCHEMA, timeout=180,
                    )
                    if response is None or not isinstance(response.data, AssistantMessageData):
                        raise CoachError("Copilot returned no teaching response. No progress was saved.")
                    try:
                        result = json.loads(response.data.content)
                    except ValueError as error:
                        raise CoachError("Copilot returned malformed JSON. No progress was saved.") from error
                    if not isinstance(result, dict) or set(result) != {"reply", "source_ids", "learning_patch_json", "spoken_dutch"}:
                        raise CoachError("Copilot returned an invalid response format. No progress was saved.")
                    encoded_patch = result.pop("learning_patch_json")
                    if not isinstance(encoded_patch, str):
                        raise CoachError("Copilot returned an invalid learning update. No progress was saved.")
                    try:
                        learning_patch = json.loads(encoded_patch)
                    except ValueError as error:
                        raise CoachError("Copilot returned malformed learning JSON. No progress was saved.") from error
                    if not isinstance(learning_patch, dict):
                        raise CoachError("Copilot returned a non-object learning update. No progress was saved.")
                    result["learning_patch"] = learning_patch
                    return result

    def chat(self, model: str, messages: list[dict[str, str]]) -> dict:
        if not model.strip():
            raise CoachError("Choose a Copilot model, or use auto.")
        if not messages or messages[0].get("role") != "system":
            raise CoachError("The Copilot request is missing its teaching contract.")
        try:
            return asyncio.run(asyncio.wait_for(self._chat(model.strip(), messages), timeout=240))
        except CoachError:
            raise
        except (OSError, RuntimeError, ValueError, JsonRpcError, ExceptionGroup) as error:
            raise CoachError(
                f"Copilot request failed: {error}. Check sign-in, network, model access and usage limits. "
                "No progress was saved."
            ) from error
