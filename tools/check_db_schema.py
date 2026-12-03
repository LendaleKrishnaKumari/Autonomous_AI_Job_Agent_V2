import sqlite3
from pathlib import Path

DB_PATH = Path("data/job_agent.db")

if not DB_PATH.exists():
    raise FileNotFoundError(f"Database not found: {DB_PATH.resolve()}")

connection = sqlite3.connect(DB_PATH)
connection.row_factory = sqlite3.Row

try:
    tables = connection.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        ORDER BY name
        """
    ).fetchall()

    print("\n========== DATABASE TABLES ==========")

    for table in tables:
        table_name = table["name"]
        print(f"\nTable: {table_name}")

        columns = connection.execute(
            f'PRAGMA table_info("{table_name}")'
        ).fetchall()

        for column in columns:
            print(f"  {column['name']} - {column['type']}")

        count = connection.execute(
            f'SELECT COUNT(*) FROM "{table_name}"'
        ).fetchone()[0]

        print(f"  Records: {count}")

finally:
    connection.close()
