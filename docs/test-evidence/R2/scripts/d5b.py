import sys, json, tempfile
sys.path.insert(0, "/home/user/wt-retestR2/backend")
from pathlib import Path
import eval.common as c
def find(split):
    i=0
    while True:
        q=f"q{i}"
        if c.split_of(q)==split: return q
        i+=1
dev=find("dev"); 
def find2(split,skip):
    i=0
    while True:
        q=f"z{i}"
        if c.split_of(q)==split and q!=skip: return q
        i+=1
test=find2("test",dev); dev2=find2("dev",dev)
print("dev id",dev,"test id",test,"dev2",dev2)
def row(**k):
    base=dict(qid="x",doc_id="d",question="q?",reference_answer="a",evidence="e",type="factoid"); base.update(k); return base
def run(tag, lines):
    d=Path(tempfile.mkdtemp(dir="/tmp/claude-0/s/060320095342/scratchpad/r2/d5")); (d/"questions").mkdir()
    (d/"questions"/"t.jsonl").write_text("\n".join(lines)+"\n")
    old=c.DATASET; c.DATASET=d
    try:
        for sp in ("dev","test",None):
            try:
                qs=c.load_questions(sp); print(f"{tag} load({sp}):",[(q.qid,q.split) for q in qs])
            except Exception as e: print(f"{tag} load({sp}): RAISED {type(e).__name__}: {str(e)[:100]}")
    finally: c.DATASET=old
J=json.dumps
# (a) two qid keys dev first, test second
run("a dup keys", ['{"qid": "%s", "doc_id":"d","question":"q","reference_answer":"a","evidence":"e","type":"factoid", "qid": "%s"}'%(dev,test)])
run("a2 dup keys test first", ['{"qid": "%s", "qid": "%s", "doc_id":"d","question":"q","reference_answer":"a","evidence":"e","type":"factoid"}'%(test,dev)])
# (b) escaped qid: find id with non-ascii whose split differs from escaped form's hash
import itertools
for ch in "éüñøßçã":
    q=f"{ch}-1"
    esc=json.dumps(q)  # ensure_ascii
    print(repr(q), c.split_of(q), "escaped-form split", c.split_of(esc[1:-1]))
q="é-1"; line=J(row(qid=q))
run("b escaped unicode qid", [line, J(row(qid=q),ensure_ascii=False)])
# (c) key spelled escapes
run("c \\u0071id key", ['{"\\u0071id": "%s", "doc_id":"d","question":"q","reference_answer":"a","evidence":"e","type":"factoid"}'%dev])
run("c2 both spellings", ['{"qid": "%s", "\\u0071id": "%s", "doc_id":"d","question":"q","reference_answer":"a","evidence":"e","type":"factoid"}'%(dev,test)])
# (d) nested qid in evidence object / qid as value in string, non-string qid, null
run("d nested key in another field", [J(row(qid=dev, evidence={"qid":test}))])
run("e qid integer", ['{"qid": 5, "doc_id":"d","question":"q","reference_answer":"a","evidence":"e","type":"factoid"}'])
run("f qid string then integer dup", ['{"qid": "%s", "qid": 5, "doc_id":"d","question":"q","reference_answer":"a","evidence":"e","type":"factoid"}'%dev])
run("g question text containing qid pattern", [J(row(qid=dev, question='say "qid": "%s" please'%test))])
run("h normal", [J(row(qid=dev)), J(row(qid=test))])
run("i value with escaped quote/backslash id", [J(row(qid='a\\"b')) , J(row(qid='a\\\\'))])
run("j qid with BOM/space around colon", ['{"qid"   :   "%s", "doc_id":"d","question":"q","reference_answer":"a","evidence":"e","type":"factoid"}'%dev])
run("k trailing garbage key order: qid last", ['{"doc_id":"d","question":"q","reference_answer":"a","evidence":"e","type":"factoid","qid":"%s"}'%dev])
run("l duplicate by NUL/line sep", ['{"qid": "%s", "doc_id":"d","question":"a\u2028b","reference_answer":"a","evidence":"e","type":"factoid"}'%dev])
# real data
qs=c.load_questions("dev"); qt=c.load_questions("test"); print("real data dev",len(qs),"test",len(qt),"all",len(c.load_questions()))
