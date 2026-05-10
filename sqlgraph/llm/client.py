"""OpenAI-kompatibler LLM-Client."""

from typing import Optional, List, Dict, Any

from openai import OpenAI
from rich.console import Console

console = Console()


class OpenAICompatibleClient:
    """Wrapper für OpenAI-kompatible APIs (OpenAI, Ollama, vLLM, etc.)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: str = "gpt-4o",
    ):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "sk-dummy")
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        self.model = model
        self._client: Optional[OpenAI] = None

    def _get_client(self) -> OpenAI:
        if self._client is None:
            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
            )
        return self._client

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 4000,
    ) -> str:
        """Führt einen Chat-Completion aus."""
        try:
            response = self._get_client().chat.completions.create(
                model=self.model,
                messages=messages,  # type: ignore
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            console.print(f"[red]LLM-Fehler: {e}[/red]")
            raise

    def generate_sql(
        self,
        ontology_description: str,
        question: str,
        dialect: str = "postgresql",
    ) -> str:
        """Generiert SQL aus einer Frage basierend auf der Ontologie."""
        system_prompt = (
            "Du bist ein SQL-Experte. Du erhältst eine Ontologie-Beschreibung "
            "und eine Frage. Generiere nur den SQL-Query ohne Erklärung. "
            f"Nutze den Dialekt: {dialect}."
        )
        user_prompt = f"## Ontologie\n\n{ontology_description}\n\n## Frage\n\n{question}\n\n## SQL"

        return self.chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
        )

    def describe_ontology(self, ontology_description: str) -> str:
        """Erzeugt eine verbesserte menschenlesbare Beschreibung."""
        system_prompt = (
            "Beschreibe die gegebene Ontologie für ein nicht-technisches Publikum. "
            "Erkläre die wichtigsten Entitäten und ihre Beziehungen."
        )
        return self.chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": ontology_description},
            ],
            temperature=0.5,
        )

    def is_available(self) -> bool:
        """Prüft ob der LLM erreichbar ist."""
        try:
            self.chat([{"role": "user", "content": "Hi"}], max_tokens=5)
            return True
        except Exception:
            return False
