"""Local configuration. Secrets are never included in model prompts."""

import os
import re
from dataclasses import dataclass, field

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    hostname: str
    http_path: str
    token: str = field(repr=False)
    client_id: str
    client_secret: str = field(repr=False)
    catalog: str
    schema: str
    max_rows: int
    ai_provider: str
    ai_model: str
    ai_key: str = field(repr=False)
    ai_base_url: str
    azure_endpoint: str
    azure_version: str

    @classmethod
    def from_env(cls):
        load_dotenv(override=False)
        return cls(
            hostname=os.getenv("DATABRICKS_SERVER_HOSTNAME", "").strip(),
            http_path=os.getenv("DATABRICKS_HTTP_PATH", "").strip(),
            token=os.getenv("DATABRICKS_TOKEN", "").strip(),
            client_id=os.getenv("DATABRICKS_CLIENT_ID", "").strip(),
            client_secret=os.getenv("DATABRICKS_CLIENT_SECRET", "").strip(),
            catalog=os.getenv("DATABRICKS_CATALOG", "main").strip(),
            schema=os.getenv("DATABRICKS_SCHEMA", "default").strip(),
            max_rows=int(os.getenv("MAX_RESULT_ROWS", "200")),
            ai_provider=os.getenv("AI_PROVIDER", "openai").strip(),
            ai_model=os.getenv("AI_MODEL", "").strip(),
            ai_key=os.getenv("AI_API_KEY", "").strip(),
            ai_base_url=os.getenv("AI_BASE_URL", "").strip(),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT", "").strip(),
            azure_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
        )

    def validate_databricks(self):
        if not re.fullmatch(r"[A-Za-z0-9.-]+", self.hostname):
            raise ValueError("Set DATABRICKS_SERVER_HOSTNAME to a hostname without https:// or a path.")
        if not self.http_path.startswith("/sql/"):
            raise ValueError("Set DATABRICKS_HTTP_PATH from your SQL warehouse's Connection details.")
        if not self.token and not (self.client_id and self.client_secret):
            raise ValueError("Configure a Databricks token or OAuth client ID and secret in .env.")
        if not self.catalog or not self.schema:
            raise ValueError("Configure a catalog and schema.")
        if not 1 <= self.max_rows <= 1000:
            raise ValueError("MAX_RESULT_ROWS must be between 1 and 1000.")

    def validate_ai(self):
        if self.ai_provider not in {"openai", "azure", "compatible"}:
            raise ValueError("AI_PROVIDER must be openai, azure, or compatible.")
        if not self.ai_key or not self.ai_model:
            raise ValueError("Set AI_API_KEY and AI_MODEL to enable natural-language questions.")
        if self.ai_provider == "azure" and not self.azure_endpoint.startswith("https://"):
            raise ValueError("Set AZURE_OPENAI_ENDPOINT to your HTTPS resource URL.")
        if self.ai_provider == "compatible" and not self.ai_base_url.startswith("https://"):
            raise ValueError("Set AI_BASE_URL to an approved HTTPS model endpoint.")

    def redact(self, error: Exception) -> str:
        message = str(error)
        for secret in (self.token, self.client_secret, self.ai_key):
            if secret:
                message = message.replace(secret, "[REDACTED]")
        return message[:1500]
