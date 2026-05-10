"""Agno-Agent zur Ontologie-Verarbeitung."""

from typing import Optional
from agno.agent import Agent
from agno.models.openai import OpenAIChat

from sqlgraph.ontology.models import SQLOntology
from sqlgraph.llm.client import OpenAICompatibleClient
from sqlgraph.core.config import SQLGraphConfig


class OntologyAgent:
    """Agno-Agent für Ontologie-Analyse und SQL-Generierung.

    LLM-Parameter werden zentral über SQLGraphConfig geladen:
        SQLGRAPH_OPENAI_API_KEY, SQLGRAPH_OPENAI_BASE_URL, SQLGRAPH_OPENAI_MODEL
    """

    def __init__(self, llm_client: Optional[OpenAICompatibleClient] = None):
        self.llm = llm_client
        if self.llm is None:
            cfg = SQLGraphConfig.from_env()
            self.llm = OpenAICompatibleClient(
                api_key=cfg.openai_api_key,
                base_url=cfg.openai_base_url,
                model=cfg.openai_model,
            )
        self.agent = self._build_agent()

    def _build_agent(self) -> Agent:
        return Agent(
            model=OpenAIChat(
                id=self.llm.model,
                api_key=self.llm.api_key,
                base_url=self.llm.base_url,
            ),
            description="Du bist ein Experte für SQL-Ontologien und GraphRAG.",
            instructions=[
                "Analysiere gegebene Ontologien strukturiert.",
                "Generiere SQL-Queries basierend auf der Ontologie.",
                "Erkläre Beziehungen zwischen Entitäten.",
                "Gib immer nur den SQL-Code ohne Markdown-Formatierung zurück, wenn SQL gefordert ist.",
            ],
        )

    def analyze(self, ontology: SQLOntology) -> str:
        """Liefert eine strukturierte Analyse der Ontologie."""
        description = ontology.to_graph_description()
        response = self.agent.run(
            f"Analysiere diese Ontologie und beschreibe die wichtigsten Entitäten und Beziehungen:\n\n{description}",
            stream=False,
        )
        return _extract_content(response)

    def query(self, ontology: SQLOntology, question: str) -> str:
        """Generiert SQL aus natürlicher Sprache."""
        description = ontology.to_graph_description()
        prompt = (
            f"Basierend auf dieser Ontologie ({ontology.metadata.get('dialect', 'sql')}):\n\n"
            f"{description}\n\n"
            f"Generiere SQL für die Frage: {question}\n\n"
            "Gib NUR den reinen SQL-Code zurück, keine Erklärung, keine Markdown-Formatierung."
        )
        response = self.agent.run(prompt, stream=False)
        content = _extract_content(response)
        # Bereinige Markdown-Codeblöcke
        content = _strip_code_fences(content)
        return content.strip()

    def suggest_enhancements(self, ontology: SQLOntology) -> str:
        """Schlägt Verbesserungen für die Ontologie vor."""
        description = ontology.to_graph_description()
        response = self.agent.run(
            f"Basierend auf dieser Ontologie, schlage Verbesserungen für besseres GraphRAG vor:\n\n{description}",
            stream=False,
        )
        return _extract_content(response)


def _extract_content(response) -> str:
    """Extrahiert String-Inhalt aus Agno RunOutput."""
    if hasattr(response, "content"):
        return str(response.content) if response.content is not None else ""
    if hasattr(response, "get_content_as_string"):
        return response.get_content_as_string() or ""
    if isinstance(response, str):
        return response
    return str(response)


def _strip_code_fences(text: str) -> str:
    """Entfernt Markdown-Codeblöcke ```sql ... ```."""
    t = text.strip()
    if t.startswith("```sql"):
        t = t[6:]
    elif t.startswith("```"):
        t = t[3:]
    if t.endswith("```"):
        t = t[:-3]
    return t.strip()
