"""Run once to add username/bio/is_public columns to an existing DB.
Also adds post/like/comment tables if they don't exist (via SQLAlchemy)."""
import sqlite3, os, glob

# Search common locations for the sqlite file
candidates = [
    os.path.join(os.path.dirname(__file__), "instance", "pixelmate.db"),
    os.path.join(os.path.dirname(__file__), "pixelmate.db"),
]
candidates += glob.glob(os.path.join(os.path.dirname(__file__), "**", "*.db"), recursive=True)

DB = None
for c in candidates:
    if os.path.exists(c):
        DB = c
        break

if not DB:
    print("No existing .db file found — a fresh one with all columns will be created on first run.")
    exit(0)

print(f"Found database: {DB}")
conn = sqlite3.connect(DB)
cur  = conn.cursor()

cols = [r[1] for r in cur.execute("PRAGMA table_info(user)").fetchall()]
changed = False

if "username" not in cols:
    cur.execute("ALTER TABLE user ADD COLUMN username VARCHAR(32)")
    print("Added column: user.username")
    changed = True
if "bio" not in cols:
    cur.execute("ALTER TABLE user ADD COLUMN bio VARCHAR(160)")
    print("Added column: user.bio")
    changed = True
if "is_public" not in cols:
    cur.execute("ALTER TABLE user ADD COLUMN is_public BOOLEAN DEFAULT 1 NOT NULL")
    print("Added column: user.is_public")
    changed = True

# Unique index for username (SQLite ALTER TABLE can't add UNIQUE inline)
try:
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_user_username ON user(username)")
except sqlite3.OperationalError as e:
    print(f"Index note: {e}")

conn.commit()
conn.close()

if changed:
    print("Migration applied successfully.")
else:
    print("Database already up to date.")

print("\nNote: post/like/comment tables are created automatically by")
print("db.create_all() the next time you start the Flask server.")
