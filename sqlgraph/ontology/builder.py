"""Erzeugt Ontologien aus DB-Schemas oder Flat-File-Daten."""

from typing import List, Optional
from rich.console import Console

from sqlgraph.db.discoverer import SchemaInfo, TableInfo, ColumnInfo
from .models import SQLOntology, Entity, Relationship, Attribute, RelationshipType

console = Console()


class OntologyBuilder:
    """Baut eine SQL-Ontologie aus einem Schema oder DataFrame."""

    @staticmethod
    def from_schema(schema: SchemaInfo, name: str = "DB-Ontologie") -> SQLOntology:
        """Erzeugt Ontologie aus SchemaInfo."""
        ontology = SQLOntology(name=name, metadata={"dialect": schema.dialect})
        table_map = {}

        # Erstelle Entitäten
        for table in schema.tables:
            entity = Entity(
                name=table.name,
                source_table=table.name,
                description=table.comment,
                attributes=[],
            )
            for col in table.columns:
                attr = Attribute(
                    name=col.name,
                    data_type=col.type,
                    nullable=col.nullable,
                    is_primary_key=col.primary_key,
                    is_foreign_key=col.foreign_key is not None,
                    references=col.foreign_key,
                )
                entity.attributes.append(attr)
            ontology.entities.append(entity)
            table_map[table.name] = entity

        # Erstelle Beziehungen aus Foreign Keys
        for table in schema.tables:
            for fk in table.foreign_keys:
                referred_table = fk.get("referred_table")
                constrained = fk.get("constrained_columns", [])
                referred = fk.get("referred_columns", [])

                if not referred_table or not constrained:
                    continue

                source_entity = table_map.get(table.name)
                target_entity = table_map.get(referred_table)
                if not source_entity or not target_entity:
                    continue

                # Bestimme Kardinalität
                is_pk_ref = any(
                    c.primary_key for c in table.columns if c.name in constrained
                )
                if is_pk_ref and len(table.primary_keys) == len(constrained):
                    rel_type = RelationshipType.ONE_TO_ONE
                else:
                    rel_type = RelationshipType.MANY_TO_ONE

                rel_name = f"{table.name}_{referred_table}_fk"
                relationship = Relationship(
                    name=rel_name,
                    source=source_entity.name,
                    target=target_entity.name,
                    rel_type=rel_type,
                    description=f"Foreign Key von {table.name}.{constrained[0]} nach {referred_table}.{referred[0]}",
                )
                ontology.relationships.append(relationship)

        # Erkenne Verbindungstabellen (N:M)
        for table in schema.tables:
            if len(table.foreign_keys) == 2 and len(table.columns) <= 4:
                refs = [fk.get("referred_table") for fk in table.foreign_keys]
                if all(refs):
                    e1 = table_map.get(refs[0])
                    e2 = table_map.get(refs[1])
                    if e1 and e2:
                        # Entferne alte N:1 Beziehungen, die durch diese Tabelle vermittelt wurden
                        ontology.relationships = [
                            r for r in ontology.relationships
                            if not (r.source == e1.name and r.target == e2.name and r.via_table is None and r.rel_type == RelationshipType.MANY_TO_ONE)
                            and not (r.source == e2.name and r.target == e1.name and r.via_table is None and r.rel_type == RelationshipType.MANY_TO_ONE)
                        ]

                        rel = Relationship(
                            name=table.name,
                            source=e1.name,
                            target=e2.name,
                            rel_type=RelationshipType.MANY_TO_MANY,
                            via_table=table.name,
                            attributes=[
                                Attribute(
                                    name=col.name,
                                    data_type=col.type,
                                    nullable=col.nullable,
                                )
                                for col in table.columns
                                if not col.primary_key and not col.foreign_key
                            ],
                            description=f"Verbindungstabelle zwischen {e1.name} und {e2.name}",
                        )
                        ontology.relationships.append(rel)

        console.print(f"[green]Ontologie erstellt: {len(ontology.entities)} Entitäten, {len(ontology.relationships)} Beziehungen.[/green]")
        return ontology

    @staticmethod
    def from_dataframe(df, name: str, source_name: str = "flatfile") -> SQLOntology:
        """Erzeugt eine einfache Entität aus einem Pandas DataFrame."""
        import pandas as pd

        entity = Entity(name=name, source_table=source_name)
        for col in df.columns:
            dtype = str(df[col].dtype)
            entity.attributes.append(
                Attribute(
                    name=str(col),
                    data_type=dtype,
                    nullable=df[col].isna().any(),
                )
            )

        ontology = SQLOntology(
            name=f"{name}-Ontologie",
            entities=[entity],
            metadata={"source": source_name, "rows": len(df)},
        )
        console.print(f"[green]Flat-File-Ontologie erstellt: 1 Entität mit {len(entity.attributes)} Attributen.[/green]")
        return ontology
