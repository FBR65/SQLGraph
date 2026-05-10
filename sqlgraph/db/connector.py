"""Datenbank-Connector mit automatischer Driver-Installation."""

import importlib
import sys
import subprocess
from typing import Optional, Any
from urllib.parse import urlparse

from sqlalchemy import create_engine, Engine, inspect, text
from sqlalchemy.orm import Session
from rich.console import Console

console = Console()

# Mapping: Dialekt -> (pip-package, import-name)
DRIVER_PACKAGES = {
    "postgresql": ("psycopg2-binary", "psycopg2"),
    "postgres": ("psycopg2-binary", "psycopg2"),
    "mysql": ("pymysql", "pymysql"),
    "mariadb": ("pymysql", "pymysql"),
    "mssql": ("pyodbc", "pyodbc"),
    "oracle": ("cx_oracle", "cx_Oracle"),
    "sqlite": (None, "sqlite3"),  # built-in
}


def ensure_driver_installed(url: str) -> None:
    """Prüft und installiert fehlende DB-Driver."""
    parsed = urlparse(url)
    dialect = parsed.scheme.split("+")[0].lower()

    if dialect not in DRIVER_PACKAGES:
        console.print(f"[yellow]Unbekannter Dialekt: {dialect}. Versuche direkten Zugriff...[/yellow]")
        return

    package, import_name = DRIVER_PACKAGES[dialect]
    if package is None:
        return  # sqlite3 ist built-in

    try:
        importlib.import_module(import_name)
        console.print(f"[green]Driver {import_name} ist bereits installiert.[/green]")
    except ImportError:
        console.print(f"[yellow]Driver {import_name} fehlt. Installiere {package}...[/yellow]")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])
            console.print(f"[green]{package} erfolgreich installiert.[/green]")
        except subprocess.CalledProcessError as e:
            console.print(f"[red]Installation fehlgeschlagen: {e}[/red]")
            raise RuntimeError(f"Konnte Driver {package} nicht installieren.") from e


class DatabaseConnector:
    """Verwaltet SQLAlchemy-Engines und Sessions."""

    def __init__(self, connection_url: str):
        self.connection_url = connection_url
        ensure_driver_installed(connection_url)
        self._engine: Optional[Engine] = None

    def get_engine(self) -> Engine:
        if self._engine is None:
            self._engine = create_engine(self.connection_url)
        return self._engine

    def get_session(self) -> Session:
        return Session(self.get_engine())

    def test_connection(self) -> bool:
        try:
            with self.get_engine().connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as e:
            console.print(f"[red]Verbindungsfehler: {e}[/red]")
            return False

    def get_inspector(self):
        return inspect(self.get_engine())

    def execute(self, sql: str, params: Optional[dict] = None) -> Any:
        with self.get_engine().connect() as conn:
            result = conn.execute(text(sql), params or {})
            return result.fetchall()
