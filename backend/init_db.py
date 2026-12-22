import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

BASE = Path(__file__).parent
load_dotenv(BASE / ".env", encoding="utf-8-sig")
schema = (BASE / "app" / "schema.sql").read_text(encoding="utf-8-sig")

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    conn.execute(schema)
    rows = conn.execute(
        "select table_name from information_schema.tables "
        "where table_schema = 'public' order by table_name"
    ).fetchall()

for (name,) in rows:
    print(name)