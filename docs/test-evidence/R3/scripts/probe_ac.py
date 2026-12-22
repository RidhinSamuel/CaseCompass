import time
from app.services.rag import check_answer
import inspect
print(inspect.signature(check_answer))
P="Fine Rs 3,500 and interest 9%."
def t(label, ans, passage=P):
    s=time.perf_counter(); r=check_answer(ans, [passage]) if True else None; d=time.perf_counter()-s
    print(f"{label:34} len={len(ans):7} {d:6.2f}s ->", (r if isinstance(r,(bool,str)) else str(r)[:50]))
for n in (5_000, 10_000, 20_000, 40_000, 110_000, 220_000):
    t(f"'total 1 + ' {n//1000}KB", ("total 1 + "*(n//10))+" [1]")
for n in (40_000, 220_000):
    t(f"'1 total ' {n//1000}KB", ("1 total "*(n//8))+" [1]")
t("'1 + ' x 40KB", ("1 + "*10000)+" [1]")
t("distinct figures+derivation 40KB", " ".join(f"total {i} + {i+7} sum" for i in range(2500))+" [1]")
t("3,000 distinct total", " ".join(f"total {1000+i}" for i in range(3000))+" [1]")
t("dates 40KB", ("12/03/2022 "*3600)+" [1]")
t("dates words 40KB", ("12 March 2022 "*2800)+" [1]")
t("numbers 'Rs' 40KB", ("Rs 1,23,456.78 "*2700)+" [1]")
t("ws 400KB", "a"+" "*400_000+"1 [1]")
t("lakh/crore 40KB", ("1 lakh 2 crore "*2700)+" [1]")
t("pct 40KB", ("9% of 3,500 is 315 "*2000)+" [1]")
t("1,2,3 list 40KB", ",".join(str(i) for i in range(8000))+" [1]")
t("real derived total", "The total is Rs 3,509 (3,500 + 9). [1]")
