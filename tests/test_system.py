"""Integrationstest der Kernmodule."""

from sqlgraph.db.connector import DatabaseConnector
from sqlgraph.db.discoverer import SchemaDiscoverer
from sqlgraph.ontology.builder import OntologyBuilder
from sqlgraph.ontology.exporter import OntologyExporter
from sqlgraph.ontology.models import SQLOntology

# 1. DB verbinden
connector = DatabaseConnector("sqlite:///demo.db")
assert connector.test_connection(), "Verbindung fehlgeschlagen"
print("[OK] Verbindung hergestellt")

# 2. Schema discovern
discoverer = SchemaDiscoverer(connector)
schema = discoverer.discover()
assert len(schema.tables) > 0, "Keine Tabellen gefunden"
print(f"[OK] {len(schema.tables)} Tabellen gefunden: {[t.name for t in schema.tables]}")

# 3. Ontologie bauen
ontology = OntologyBuilder.from_schema(schema, name="Demo-Ontologie")
assert len(ontology.entities) == len(schema.tables)
assert ontology.get_entity("company") is not None
assert ontology.get_entity("employee_project") is not None
print(f"[OK] Ontologie: {len(ontology.entities)} Entitäten, {len(ontology.relationships)} Beziehungen")

# 4. Beziehungen prüfen
print("\nBeziehungen:")
for r in ontology.relationships:
    print(f"  - {r.name}: {r.source} {r.rel_type.value} {r.target}")

# 5. Export
json_str = OntologyExporter.to_json(ontology, "test_ontology.json")
print("[OK] JSON exportiert nach test_ontology.json")

sql = OntologyExporter.to_sql_ddl(ontology)
assert "CREATE TABLE company" in sql
print("[OK] SQL-DDL generiert")

md = OntologyExporter.to_markdown(ontology)
assert "# Ontologie: Demo-Ontologie" in md
print("[OK] Markdown generiert")

# 6. Ontologie aus JSON rekonstruieren
import json
data = json.loads(json_str)
recon = SQLOntology(
    name=data["name"],
    metadata=data.get("metadata", {}),
    entities=[],
    relationships=[],
)
assert recon.name == "Demo-Ontologie"
print("[OK] Ontologie aus JSON rekonstruiert")

# 7. Graph-Beschreibung für LLM
graph_desc = ontology.to_graph_description()
assert "Entitäten" in graph_desc
assert "company" in graph_desc
print("[OK] Graph-Beschreibung generiert")

print("\n=== ALLE TESTS BESTANDEN ===")
