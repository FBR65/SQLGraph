"""Ontologie-Datenmodelle."""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from enum import Enum


class RelationshipType(Enum):
    ONE_TO_ONE = "1:1"
    ONE_TO_MANY = "1:N"
    MANY_TO_MANY = "N:M"
    MANY_TO_ONE = "N:1"


@dataclass
class Attribute:
    name: str
    data_type: str
    nullable: bool = True
    is_primary_key: bool = False
    is_foreign_key: bool = False
    references: Optional[str] = None  # "Entity.attribute"
    description: Optional[str] = None


@dataclass
class Entity:
    name: str
    attributes: List[Attribute] = field(default_factory=list)
    description: Optional[str] = None
    source_table: Optional[str] = None  # Herkunft aus DB

    def get_pk(self) -> Optional[Attribute]:
        for attr in self.attributes:
            if attr.is_primary_key:
                return attr
        return None


@dataclass
class Relationship:
    name: str
    source: str  # Entity.name
    target: str  # Entity.name
    rel_type: RelationshipType
    via_table: Optional[str] = None  # Für N:M oder explizite Beziehungstabellen
    attributes: List[Attribute] = field(default_factory=list)
    description: Optional[str] = None


@dataclass
class SQLOntology:
    name: str
    entities: List[Entity] = field(default_factory=list)
    relationships: List[Relationship] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def get_entity(self, name: str) -> Optional[Entity]:
        for e in self.entities:
            if e.name == name:
                return e
        return None

    def get_relationships_for(self, entity_name: str) -> List[Relationship]:
        return [
            r for r in self.relationships
            if r.source == entity_name or r.target == entity_name
        ]

    def to_graph_description(self) -> str:
        """Textuelle Beschreibung für LLM-Prompts."""
        lines = [f"# Ontologie: {self.name}\n"]
        lines.append("## Entitäten\n")
        for e in self.entities:
            lines.append(f"### {e.name}")
            if e.description:
                lines.append(f"Beschreibung: {e.description}")
            lines.append("Attribute:")
            for attr in e.attributes:
                pk_flag = " (PK)" if attr.is_primary_key else ""
                fk_flag = f" -> {attr.references}" if attr.is_foreign_key else ""
                lines.append(f"  - {attr.name}: {attr.data_type}{pk_flag}{fk_flag}")
            lines.append("")

        lines.append("## Beziehungen\n")
        for r in self.relationships:
            via = f" via {r.via_table}" if r.via_table else ""
            lines.append(f"- {r.name}: {r.source} {r.rel_type.value} {r.target}{via}")
            if r.attributes:
                lines.append("  Attribute:")
                for attr in r.attributes:
                    lines.append(f"    - {attr.name}: {attr.data_type}")
            lines.append("")
        return "\n".join(lines)
