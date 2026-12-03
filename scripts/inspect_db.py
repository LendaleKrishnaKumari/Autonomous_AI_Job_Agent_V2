import sqlite3
from pathlib import Path

DB_PATH = Path("data/job_agent.db")

# Open database in read-only mode
connection = sqlite3.connect(f"file:{DB_PATH.resolve()}?mode=ro", uri=True)

cursor = connection.cursor()

print("\n========== DATABASE INSPECTION ==========\n")

# List all tables
cursor.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    ORDER BY name
""")

tables = cursor.fetchall()

print("Tables found:")
for table in tables:
    print(f" - {table[0]}")

# Inspect each table
for (table_name,) in tables:
    print(f"\n{'=' * 50}")
    print(f"TABLE: {table_name}")
    print("=" * 50)

    cursor.execute(f'PRAGMA table_info("{table_name}")')
    columns = cursor.fetchall()

    print("\nColumns:")
    for column in columns:
        print(f"  {column[1]} | Type: {column[2]}")

    # Count records
    cursor.execute(f'SELECT COUNT(*) FROM "{table_name}"')
    count = cursor.fetchone()[0]

    print(f"\nTotal records: {count}")

    # Show one sample record
    if count > 0:
        cursor.execute(f'SELECT * FROM "{table_name}" LIMIT 1')
        sample = cursor.fetchone()

        print("\nSample record:")
        for column, value in zip(columns, sample):
            print(f"  {column[1]}: {value}")

connection.close()

print("\n========== INSPECTION COMPLETE ==========")
