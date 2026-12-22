import json, math
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from eval.common import *
from eval import run
from eval.metrics import score, score_ragas
engine=create_engine(database_url())
res=json.load(open("eval/results/u1_par.json"))
ret={q["qid"]:q["retrieved"] for q in res["questions"]}
with Session(engine) as db:
    idx=run.chunk_index(db)
texts={d["doc_id"]:(DATASET/"corpus"/f"{d['doc_id']}.txt").read_text() for d in load_corpus()}
qs=load_questions("dev"); qs=[q for q in qs if q.evidence]; attach_references(qs,idx,texts)
n=agree=0
for q in qs:
    for k in (3,5,8):
        s=score(q,ret[q.qid],k); p,r=score_ragas(q,ret[q.qid],k)
        for a,b in ((s["context_precision"],p),(s["context_recall"],r)):
            n+=1; agree+= abs(a-b)<1e-9
print("harness vs RAGAS comparisons:",n,"equal:",agree,"| questions",len(qs))
