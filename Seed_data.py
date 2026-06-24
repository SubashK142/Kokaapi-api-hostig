import sqlite3

DATABASE_URL = "sqlite:///./data.db"

conn = sqlite3.connect(DATABASE_URL)
print(conn.execute("PRAGMA table_info(products);").fetchall())
conn.close()