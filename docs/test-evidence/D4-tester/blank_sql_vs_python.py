import sys, time
sys.path.insert(0,'.')
from app.schemas.document import blank_case_id_pattern, is_blank_case_id
import psycopg
pat = blank_case_id_pattern()
print("pattern chars", len(pat))
conn = psycopg.connect("postgresql://postgres:postgres@localhost:5432/cc_d4_app")
cur = conn.cursor()
cur.execute("select i from generate_series(1,1114111) i where not (i between 55296 and 57343) and chr(i) ~ %s", (pat,))
sql = {r[0] for r in cur.fetchall()}
py = {i for i in range(1,0x110000) if not 0xD800<=i<=0xDFFF and is_blank_case_id(chr(i))}
print("sql single-char blank:", len(sql), "py:", len(py), "only sql:", sorted(sql-py)[:10], "only py:", sorted(py-sql)[:10])
# multi-char strings
import random
random.seed(4)
pool = sorted(py)[:400] + [ord('a'), ord('1'), 0x200b, 0x85, 0x2028, 0xfeff, 0x202e, 0x2066, 0x1d173, 0xe0001, 0x180e, 0x061c]
bad = 0
cases = []
for n in range(3000):
    s = "".join(chr(random.choice(pool)) for _ in range(random.randint(0,6)))
    cases.append(s)
cases += ["a\n", "\na", "x\u200b", "\u200bx", "\n", "", " \t\u2028\u0085\ufeff", "\u00ad", "\u200bé", "e\u0301", "\u0300", "\u2800", "\u3164", "\u115f", "\u17b4","\ufe0f","\u034f"]
for s in cases:
    cur.execute("select %s::text !~ %s", (s, pat))
    sql_listed = cur.fetchone()[0]
    py_listed = not is_blank_case_id(s)
    if sql_listed != py_listed:
        bad += 1; print("MISMATCH", [hex(ord(c)) for c in s], "sql_listed", sql_listed, "py_listed", py_listed)
print("strings compared", len(cases), "mismatches", bad)
# timing on 20000 rows
cur.execute("create temp table t(c text)")
cur.execute("insert into t select 'case-'||i from generate_series(1,200000) i")
t=time.time(); cur.execute("select count(*) from t where c !~ %s", (pat,)); print(cur.fetchone(), "200k rows", round(time.time()-t,2),"s")
t=time.time(); cur.execute("select count(*) from t where length(trim(c))>0"); print(cur.fetchone(), "old trim", round(time.time()-t,2),"s")
