import sys

from app.db import pool

email = sys.argv[1].strip().lower()
with pool.connection() as conn:
    row = conn.execute(
        "update users set role = 'admin' where email = %s returning email",
        (email,),
    ).fetchone()
print(f"{row['email']} is now admin" if row else "No such user")
pool.close()