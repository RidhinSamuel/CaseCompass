import sys; sys.path.insert(0, __import__("os").path.dirname(__file__))
from api_helpers import *
A=user("alice"); B=user("bob")
upload(A, case="CASE-1"); upload(B, case="CASE-1"); wait_ready(A); wait_ready(B)
Q="What rate of compensation did the commission award for the delay in possession?"
def show(label, res):
    code,xc,cache,ms,j=res; print(f"{label:55s} {code} X-Cache={xc} cache={cache} {ms:7.1f} ms | {j.get('answer','')[:90]!r}")
    return j
a1=show("A Q case-1 first", search(A,Q,"CASE-1"))
a2=show("A Q case-1 again", search(A,Q,"CASE-1"))
print("same answer+hits:", a1["answer"]==a2["answer"] and a1["hits"]==a2["hits"])
show("B same Q same case-id", search(B,Q,"CASE-1"))
show("A same Q no case", search(A,Q))
show("A same Q case CASE-2 (no docs)", search(A,Q,"CASE-2"))
show("A same Q top_k=3", search(A,Q,"CASE-1",3))
show("A same Q upper-case + extra spaces", search(A,"  "+Q.upper()+"  ","CASE-1"))
print("--- negation / party / number pairs through the real API")
pairs=[("Is the builder liable for the delay in possession?","Is the builder not liable for the delay in possession?"),
("Was the complaint filed within the limitation period?","Was the complaint not filed within the limitation period?"),
("What compensation must Coastline Builders pay Meera Raghavan?","What compensation must Meera Raghavan pay Coastline Builders?"),
("What must be paid within 30 days?","What must be paid after 30 days?"),
("What interest applies before the judgment?","What interest applies after the judgment?"),
("Was the force majeure defence accepted?","Was the force majeure defence rejected?")]
wrong=0
for p,q in pairs:
    show("A: "+p[:50], search(A,p,"CASE-1"))
    j=show("A: "+q[:50], search(A,q,"CASE-1"))
    if j.get("cache")=="semantic-hit" and q not in j["answer"]: wrong+=1
print("wrong answers served:", wrong, "of", len(pairs))
