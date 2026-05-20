#!/usr/bin/env python3
"""Simple migration helper for sitrs SQLite DB.
Adds missing columns to `issues` table if they're absent.
Run with: .\venv\Scripts\python.exe migrate_db.py
"""
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent / 'sitrs.db'
if not DB.exists():
    print('Database file not found:', DB)
    raise SystemExit(1)

con = sqlite3.connect(str(DB))
cur = con.cursor()
cols = [r[1] for r in cur.execute("PRAGMA table_info(issues);")]
print('Existing issue columns:', cols)

# Define desired columns with their SQL types
desired = {
    'completed_at': 'DATETIME',
    'completed_by': 'INTEGER',
    'admin_comment': 'TEXT'
}

for name, sql_type in desired.items():
    if name not in cols:
        print('Adding column', name)
        cur.execute(f"ALTER TABLE issues ADD COLUMN {name} {sql_type};")
    else:
        print('Already present:', name)

# Ensure comments table exists
tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table';")]
if 'comments' not in tables:
    print('Creating comments table')
    cur.execute('''
        CREATE TABLE comments (
            id INTEGER PRIMARY KEY,
            issue_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT (CURRENT_TIMESTAMP)
        );
    ''')
else:
    print('comments table already present')

con.commit()
con.close()
print('Migration complete.')
