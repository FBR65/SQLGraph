"""Exportiert Ontologien in verschiedene Formate."""

import json
from pathlib import Path
from typing import Optional

from .models import SQLOntology


class OntologyExporter:
    """Exportiert Ontologien als JSON, SQL-DDL oder Markdown."""

    @staticmethod
    def to_json(ontology: SQLOntology, path: Optional[str] = None) -> str:
        data = {
            "name": ontology.name,
            "metadata": ontology.metadata,
            "entities": [
                {
                    "name": e.name,
                    "description": e.description,
                    "source_table": e.source_table,
                    "attributes": [
                        {
                            "name": a.name,
                            "data_type": a.data_type,
                            "nullable": a.nullable,
                            "is_primary_key": a.is_primary_key,
                            "is_foreign_key": a.is_foreign_key,
                            "references": a.references,
                            "description": a.description,
                        }
                        for a in e.attributes
                    ],
                }
                for e in ontology.entities
            ],
            "relationships": [
                {
                    "name": r.name,
                    "source": r.source,
                    "target": r.target,
                    "type": r.rel_type.value,
                    "via_table": r.via_table,
                    "description": r.description,
                    "attributes": [
                        {
                            "name": a.name,
                            "data_type": a.data_type,
                        }
                        for a in r.attributes
                    ],
                }
                for r in ontology.relationships
            ],
        }
        json_str = json.dumps(data, indent=2, ensure_ascii=False)
        if path:
            Path(path).write_text(json_str, encoding="utf-8")
        return json_str

    @staticmethod
    def to_sql_ddl(ontology: SQLOntology, target_dialect: str = "postgresql") -> str:
        """Erzeugt SQL-DDL zum Anlegen der Ontologie-Tabellen."""
        lines = [f"-- Ontologie: {ontology.name}"]
        for e in ontology.entities:
            col_defs = []
            for a in e.attributes:
                pk = " PRIMARY KEY" if a.is_primary_key else ""
                nn = " NOT NULL" if not a.nullable else ""
                col_defs.append(f"    {a.name} {a.data_type}{nn}{pk}")
            cols = ",\n".join(col_defs)
            lines.append(f"\nCREATE TABLE {e.name} (\n{cols}\n);")

        for r in ontology.relationships:
            if r.rel_type.value == "N:M" and r.via_table:
                continue
            lines.append(
                f"\n-- {r.name}: {r.source} {r.rel_type.value} {r.target}"
            )
        return "\n".join(lines)

    @staticmethod
    def to_markdown(ontology: SQLOntology) -> str:
        md = f"# Ontologie: {ontology.name}\n\n"
        md += "## Entitäten\n\n"
        for e in ontology.entities:
            md += f"### {e.name}\n\n"
            if e.description:
                md += f"*{e.description}*\n\n"
            md += "| Attribut | Typ | PK | FK | Nullable |\n"
            md += "|---|---|---|---|---|\n"
            for a in e.attributes:
                pk = "✓" if a.is_primary_key else ""
                fk = f"→ {a.references}" if a.is_foreign_key else ""
                nn = "✓" if not a.nullable else ""
                md += f"| {a.name} | {a.data_type} | {pk} | {fk} | {nn} |\n"
            md += "\n"

        md += "## Beziehungen\n\n"
        md += "| Name | Quelle | Typ | Ziel | Via |\n"
        md += "|---|---|---|---|---|\n"
        for r in ontology.relationships:
            via = r.via_table or "-"
            md += f"| {r.name} | {r.source} | {r.rel_type.value} | {r.target} | {via} |\n"
        return md
