"""Zentrale Konfiguration für SQLGraph.

Priorität:
1. Konstruktor-Argumente
2. Umgebungsvariablen
3. .env Datei (via python-dotenv)
4. Defaults

Unterstützte Umgebungsvariablen:
    SQLGRAPH_OPENAI_API_KEY  – API-Key für OpenAI-kompatible Endpunkte
    SQLGRAPH_OPENAI_BASE_URL – Base-URL (z.B. http://localhost:11434/v1 für Ollama)
    SQLGRAPH_OPENAI_MODEL    – Modell-Name (z.B. gpt-4o, llama3, etc.)
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

# Lade .env falls vorhanden (Project-Root oder CWD)
_ENV_LOADED = False


def _ensure_env():
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    # Versuche verschiedene Pfade
    for env_path in (Path.cwd() / ".env", Path(__file__).parent.parent.parent / ".env"):
        if env_path.exists():
            load_dotenv(dotenv_path=env_path, override=False)
    _ENV_LOADED = True


@dataclass
class SQLGraphConfig:
    """Globale Konfiguration."""

    openai_api_key: Optional[str] = field(default=None)
    openai_base_url: Optional[str] = field(default=None)
    openai_model: str = field(default="gpt-4o")
    default_db_url: Optional[str] = field(default=None)
    log_level: str = field(default="INFO")

    def __post_init__(self):
        _ensure_env()
        # Environment-Variablen mit SQLGRAPH_-Prefix haben Vorrang
        self.openai_api_key = self._resolve("openai_api_key", "SQLGRAPH_OPENAI_API_KEY", "OPENAI_API_KEY")
        self.openai_base_url = self._resolve("openai_base_url", "SQLGRAPH_OPENAI_BASE_URL", "OPENAI_BASE_URL")
        self.openai_model = self._resolve("openai_model", "SQLGRAPH_OPENAI_MODEL", "OPENAI_MODEL") or "gpt-4o"
        self.default_db_url = self._resolve("default_db_url", "SQLGRAPH_DEFAULT_DB_URL", "DATABASE_URL")

    def _resolve(self, field_name: str, prefixed_env: str, plain_env: str) -> Optional[str]:
        """Löst Priorität: expliziter Wert > prefixed env > plain env."""
        explicit = getattr(self, field_name, None)
        if explicit is not None:
            return explicit
        return os.getenv(prefixed_env) or os.getenv(plain_env)

    def to_dict(self) -> dict:
        return {
            k: getattr(self, k)
            for k in ("openai_api_key", "openai_base_url", "openai_model", "default_db_url", "log_level")
        }

    @classmethod
    def from_env(cls) -> "SQLGraphConfig":
        return cls()
