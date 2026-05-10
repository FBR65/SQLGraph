"""Schema-Discovery über SQLAlchemy Inspector."""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

from rich.console import Console

from .connector import DatabaseConnector

console = Console()


@dataclass
class ColumnInfo:
    name: str
    type: str
    nullable: bool
    default: Optional[Any] = None
    primary_key: bool = False
    foreign_key: Optional[str] = None  # "table.column"


@dataclass
class TableInfo:
    name: str
    columns: List[ColumnInfo] = field(default_factory=list)
    primary_keys: List[str] = field(default_factory=list)
    foreign_keys: List[Dict[str, Any]] = field(default_factory=list)
    indexes: List[Dict[str, Any]] = field(default_factory=list)
    comment: Optional[str] = None


@dataclass
class SchemaInfo:
    tables: List[TableInfo] = field(default_factory=list)
    dialect: str = ""


class SchemaDiscoverer:
    """Extrahiert das vollständige Schema einer Datenbank."""

    def __init__(self, connector: DatabaseConnector):
        self.connector = connector

    def discover(self) -> SchemaInfo:
        inspector = self.connector.get_inspector()
        dialect = self.connector.get_engine().dialect.name
        schema = SchemaInfo(dialect=dialect)

        try:
            table_names = inspector.get_table_names()
        except Exception as e:
            console.print(f"[red]Fehler beim Lesen der Tabellen: {e}[/red]")
            table_names = []

        for table_name in table_names:
            try:
                table_info = self._discover_table(inspector, table_name)
                schema.tables.append(table_info)
            except Exception as e:
                console.print(f"[yellow]Fehler bei Tabelle {table_name}: {e}[/yellow]")

        console.print(f"[green]{len(schema.tables)} Tabellen entdeckt.[/green]")
        return schema

    def _discover_table(self, inspector, table_name: str) -> TableInfo:
        columns = inspector.get_columns(table_name)
        pk_constraint = inspector.get_pk_constraint(table_name)
        fks = inspector.get_foreign_keys(table_name)
        indexes = inspector.get_indexes(table_name)
        try:
            comment = inspector.get_table_comment(table_name)
        except Exception:
            comment = None

        col_infos = []
        for col in columns:
            fk_ref = None
            for fk in fks:
                if col["name"] in fk.get("constrained_columns", []):
                    referred = fk.get("referred_table", "")
                    referred_cols = fk.get("referred_columns", [])
                    if referred_cols:
                        fk_ref = f"{referred}.{referred_cols[0]}"
                    break

            col_infos.append(
                ColumnInfo(
                    name=col["name"],
                    type=str(col["type"]),
                    nullable=col.get("nullable", True),
                    default=col.get("default"),
                    primary_key=col["name"] in pk_constraint.get("constrained_columns", []),
                    foreign_key=fk_ref,
                )
            )

        return TableInfo(
            name=table_name,
            columns=col_infos,
            primary_keys=pk_constraint.get("constrained_columns", []),
            foreign_keys=fks,
            indexes=indexes,
            comment=comment.get("text") if isinstance(comment, dict) else comment,
        )
