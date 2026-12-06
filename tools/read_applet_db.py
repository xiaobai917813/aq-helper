import sqlite3, sys

db = r"E:\deepseek6\tools\dbcopy\applet.db"
con = sqlite3.connect(db)
con.text_factory = lambda b: b.decode('utf-8', 'replace')
cur = con.cursor()

cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [r[0] for r in cur.fetchall()]
print("TABLES:", tables)

# 找包含 appid 或名称的表，把所有行打印出来（限 200 行）
for t in tables:
    try:
        cur.execute("SELECT * FROM [%s]" % t)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
    except Exception as e:
        print("ERR", t, e)
        continue
    print("\n=== TABLE", t, "cols=", cols, "rows=", len(rows))
    for r in rows[:200]:
        s = str(r)
        if len(s) > 400:
            s = s[:400] + "..."
        print(s)
