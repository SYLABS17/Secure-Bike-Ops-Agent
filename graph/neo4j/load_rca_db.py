"""Load the synthetic RCA DB Cypher package into Neo4j.

Environment variables:
    NEO4J_URI      bolt+s://... or neo4j+s://...
    NEO4J_USERNAME neo4j
    NEO4J_PASSWORD your-password
    NEO4J_DATABASE optional database name, defaults to neo4j
"""

from __future__ import annotations

import os
from pathlib import Path

from neo4j import GraphDatabase


BASE_DIR = Path(__file__).resolve().parent
CYPHER_FILES = [
    BASE_DIR / "schema.cypher",
    BASE_DIR / "seed_synthetic_rca_db.cypher",
]


def split_statements(script: str) -> list[str]:
    statements: list[str] = []
    current: list[str] = []

    for line in script.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        current.append(line)
        if stripped.endswith(";"):
            statements.append("\n".join(current).rstrip(";").strip())
            current = []

    if current:
        statements.append("\n".join(current).strip())

    return statements


def run_file(driver, database: str, path: Path) -> None:
    script = path.read_text(encoding="utf-8")
    statements = split_statements(script)

    with driver.session(database=database) as session:
        for statement in statements:
            session.run(statement).consume()

    print(f"Loaded {path.name}: {len(statements)} statements")


def main() -> None:
    uri = os.environ["NEO4J_URI"]
    username = os.getenv("NEO4J_USERNAME", "neo4j")
    password = os.environ["NEO4J_PASSWORD"]
    database = os.getenv("NEO4J_DATABASE", "neo4j")

    with GraphDatabase.driver(uri, auth=(username, password)) as driver:
        driver.verify_connectivity()
        for cypher_file in CYPHER_FILES:
            run_file(driver, database, cypher_file)

    print("RCA DB synthetic graph load complete")


if __name__ == "__main__":
    main()
