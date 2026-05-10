"""Interaktive CLI für SQLGraph."""

import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.table import Table
from sqlalchemy import create_engine, text

from sqlgraph.db.connector import DatabaseConnector
from sqlgraph.db.discoverer import SchemaDiscoverer
from sqlgraph.ontology.builder import OntologyBuilder
from sqlgraph.ontology.exporter import OntologyExporter
from sqlgraph.ontology.models import SQLOntology
from sqlgraph.llm.client import OpenAICompatibleClient
from sqlgraph.agents.ontology_agent import OntologyAgent
from sqlgraph.sources.loader import FileLoader
from sqlgraph.core.config import SQLGraphConfig

console = Console()
app = typer.Typer(help="SQLGraph - SQL Ontologie-basiertes GraphRAG", no_args_is_help=True)


def _ask_database() -> DatabaseConnector:
    """Fragt den Benutzer nach einer Datenbankverbindung."""
    console.print(Panel("[bold]Datenbankverbindung[/bold]", border_style="blue"))

    presets = {
        "1": "sqlite:///sqlgraph.db",
        "2": "postgresql://user:pass@localhost/db",
        "3": "mysql+pymysql://user:pass@localhost/db",
        "4": "custom",
    }

    table = Table(title="Vorlagen")
    table.add_column("#", style="cyan")
    table.add_column("Typ", style="green")
    table.add_column("URL-Muster", style="dim")
    table.add_row("1", "SQLite (lokal)", presets["1"])
    table.add_row("2", "PostgreSQL", presets["2"])
    table.add_row("3", "MySQL", presets["3"])
    table.add_row("4", "Benutzerdefiniert", "---")
    console.print(table)

    choice = Prompt.ask("Wähle eine Vorlage", choices=["1", "2", "3", "4"], default="1")

    if choice == "4":
        url = Prompt.ask("Gib die SQLAlchemy-Connection-URL ein")
    else:
        url = presets[choice]
        if "user:pass" in url:
            user = Prompt.ask("Benutzername", default="postgres")
            password = Prompt.ask("Passwort", password=True)
            host = Prompt.ask("Host", default="localhost")
            db = Prompt.ask("Datenbankname")
            url = url.replace("user:pass", f"{user}:{password}")
            url = url.replace("localhost", host)
            url = url.replace("/db", f"/{db}")

    connector = DatabaseConnector(url)
    if not connector.test_connection():
        console.print("[red]Verbindung fehlgeschlagen. Bitte prüfe die URL.[/red]")
        raise typer.Exit(1)

    console.print(f"[green]Verbunden mit: {url}[/green]")
    return connector


def _ask_ontology_storage(ontology: SQLOntology) -> None:
    """Fragt, in welcher DB die Ontologie gespeichert werden soll."""
    console.print(Panel("[bold]Ontologie-Speicherung[/bold]", border_style="blue"))

    store_db = Confirm.ask("Soll die Ontologie in einer Datenbank gespeichert werden?", default=True)
    if not store_db:
        path = Prompt.ask("Dateipfad (z.B. ontology.json)", default="ontology.json")
        OntologyExporter.to_json(ontology, path)
        console.print(f"[green]Ontologie als JSON gespeichert: {path}[/green]")
        return

    connector = _ask_database()
    engine = connector.get_engine()

    json_content = OntologyExporter.to_json(ontology)
    try:
        with engine.begin() as conn:
            dialect = engine.dialect.name
            if dialect == "sqlite":
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS sqlgraph_ontologies (
                        name TEXT PRIMARY KEY,
                        content TEXT NOT NULL,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP
                    )
                """))
            else:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS sqlgraph_ontologies (
                        name VARCHAR(255) PRIMARY KEY,
                        content JSONB NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """))
            conn.execute(
                text("DELETE FROM sqlgraph_ontologies WHERE name = :name"),
                {"name": ontology.name},
            )
            conn.execute(
                text("INSERT INTO sqlgraph_ontologies (name, content) VALUES (:name, :content)"),
                {"name": ontology.name, "content": json_content},
            )
        console.print("[green]Ontologie erfolgreich in der Datenbank gespeichert.[/green]")
    except Exception as e:
        console.print(f"[yellow]Speicherung fehlgeschlagen: {e}[/yellow]")
        fallback = Prompt.ask("Fallback-Dateipfad", default="ontology.json")
        OntologyExporter.to_json(ontology, fallback)


@app.command()
def from_db(
    url: Optional[str] = typer.Option(None, "--url", "-u", help="Datenbank-URL"),
    name: str = typer.Option("DB-Ontologie", "--name", "-n", help="Ontologie-Name"),
    llm: bool = typer.Option(False, "--llm", "-l", help="LLM-Agent aktivieren"),
    export: Optional[str] = typer.Option(None, "--export", "-e", help="Export-Pfad"),
):
    """Erzeugt eine Ontologie aus einer relationalen Datenbank."""
    if not url:
        connector = _ask_database()
    else:
        connector = DatabaseConnector(url)
        if not connector.test_connection():
            raise typer.Exit(1)

    discoverer = SchemaDiscoverer(connector)
    schema = discoverer.discover()

    ontology = OntologyBuilder.from_schema(schema, name=name)

    console.print(Panel(ontology.to_graph_description(), title="Ontologie", border_style="green"))

    if llm:
        client = _setup_llm()
        agent = OntologyAgent(client)
        console.print(Panel(agent.analyze(ontology), title="LLM-Analyse", border_style="magenta"))

    if export:
        path = Path(export)
        if path.suffix == ".json":
            OntologyExporter.to_json(ontology, str(path))
        elif path.suffix == ".md":
            path.write_text(OntologyExporter.to_markdown(ontology), encoding="utf-8")
        elif path.suffix == ".sql":
            path.write_text(OntologyExporter.to_sql_ddl(ontology), encoding="utf-8")
        console.print(f"[green]Exportiert nach: {path}[/green]")

    _ask_ontology_storage(ontology)


@app.command()
def from_file(
    path: str = typer.Argument(..., help="Pfad zur Datei (csv, json, xml, xlsx)"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Ontologie-Name"),
    export: Optional[str] = typer.Option(None, "--export", "-e", help="Export-Pfad"),
):
    """Erzeugt eine Ontologie aus einer Flat-File-Datenquelle."""
    file_path = Path(path)
    if not file_path.exists():
        console.print(f"[red]Datei nicht gefunden: {path}[/red]")
        raise typer.Exit(1)

    if file_path.suffix.lower() not in FileLoader.supported_formats():
        console.print(f"[red]Nicht unterstütztes Format: {file_path.suffix}[/red]")
        raise typer.Exit(1)

    ontology = FileLoader.load(file_path)
    if name:
        ontology.name = name

    console.print(Panel(ontology.to_graph_description(), title="Ontologie", border_style="green"))

    if export:
        out = Path(export)
        if out.suffix == ".json":
            OntologyExporter.to_json(ontology, str(out))
        elif out.suffix == ".md":
            out.write_text(OntologyExporter.to_markdown(ontology), encoding="utf-8")
        console.print(f"[green]Exportiert nach: {out}[/green]")

    _ask_ontology_storage(ontology)


@app.command()
def query(
    ontology_path: str = typer.Argument(..., help="Pfad zur Ontologie-JSON"),
    question: Optional[str] = typer.Option(None, "--question", "-q", help="Natürlichsprachige Frage"),
    llm_url: Optional[str] = typer.Option(None, "--llm-url", help="LLM-Base-URL"),
    llm_model: str = typer.Option("gpt-4o", "--llm-model", "-m", help="LLM-Modell"),
):
    """Fragt eine Ontologie mit LLM ab."""
    data = json.loads(Path(ontology_path).read_text(encoding="utf-8"))
    from sqlgraph.ontology.models import Entity, Attribute, Relationship, RelationshipType

    ontology = SQLOntology(
        name=data["name"],
        metadata=data.get("metadata", {}),
        entities=[
            Entity(
                name=e["name"],
                description=e.get("description"),
                source_table=e.get("source_table"),
                attributes=[
                    Attribute(
                        name=a["name"],
                        data_type=a["data_type"],
                        nullable=a.get("nullable", True),
                        is_primary_key=a.get("is_primary_key", False),
                        is_foreign_key=a.get("is_foreign_key", False),
                        references=a.get("references"),
                    )
                    for a in e.get("attributes", [])
                ],
            )
            for e in data.get("entities", [])
        ],
        relationships=[
            Relationship(
                name=r["name"],
                source=r["source"],
                target=r["target"],
                rel_type=RelationshipType(r["type"]),
                via_table=r.get("via_table"),
                description=r.get("description"),
            )
            for r in data.get("relationships", [])
        ],
    )

    if not question:
        question = Prompt.ask("Deine Frage an die Ontologie")

    cfg = SQLGraphConfig.from_env()
    client = OpenAICompatibleClient(
        api_key=cfg.openai_api_key or "sk-dummy",
        base_url=llm_url or cfg.openai_base_url,
        model=llm_model or cfg.openai_model,
    )
    agent = OntologyAgent(client)

    sql = agent.query(ontology, question)
    console.print(Panel(sql, title="Generiertes SQL", border_style="cyan"))


def _setup_llm() -> OpenAICompatibleClient:
    """Konfiguriert LLM zentral über SQLGraphConfig."""
    cfg = SQLGraphConfig.from_env()
    if not cfg.openai_api_key:
        console.print("[yellow]Kein API-Key gefunden (SQLGRAPH_OPENAI_API_KEY oder OPENAI_API_KEY). LLM-Features sind eingeschränkt.[/yellow]")
        cfg.openai_api_key = "sk-dummy"
    return OpenAICompatibleClient(
        api_key=cfg.openai_api_key,
        base_url=cfg.openai_base_url,
        model=cfg.openai_model,
    )


def main():
    app()


if __name__ == "__main__":
    main()
