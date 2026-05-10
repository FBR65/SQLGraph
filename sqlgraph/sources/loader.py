"""Lädt Flat Files und erzeugt Ontologien."""

import json
from pathlib import Path
from typing import Union

import pandas as pd
from rich.console import Console

from sqlgraph.ontology.builder import OntologyBuilder
from sqlgraph.ontology.models import SQLOntology

console = Console()


class FileLoader:
    """Lädt CSV, JSON, XML und XLSX und erzeugt Ontologien."""

    @staticmethod
    def load(path: Union[str, Path]) -> SQLOntology:
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Datei nicht gefunden: {path}")

        suffix = path.suffix.lower()
        name = path.stem

        if suffix == ".csv":
            df = pd.read_csv(path)
        elif suffix == ".json":
            df = FileLoader._load_json(path)
        elif suffix == ".xml":
            df = pd.read_xml(path)
        elif suffix in (".xlsx", ".xls"):
            df = pd.read_excel(path)
        else:
            raise ValueError(f"Nicht unterstütztes Format: {suffix}")

        console.print(f"[green]Datei geladen: {path} ({len(df)} Zeilen, {len(df.columns)} Spalten)[/green]")
        return OntologyBuilder.from_dataframe(df, name=name, source_name=str(path))

    @staticmethod
    def _load_json(path: Path) -> pd.DataFrame:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return pd.json_normalize(data)
        elif isinstance(data, dict):
            # Versuche verschachtelte Strukturen zu flachen
            return pd.json_normalize(data)
        else:
            raise ValueError("JSON muss ein Objekt oder Array sein.")

    @staticmethod
    def supported_formats() -> list:
        return [".csv", ".json", ".xml", ".xlsx", ".xls"]
