import sys
sys.path.insert(0,"/home/user/wt-retestR2/backend")
from app.services.rag import check_answer
n=[0,0]
def t(passage, answer, expect):
    r=check_answer(answer+" [1]",[passage]); got="keep" if "could not" not in r else "replace"
    n[1]+=1; n[0]+= got==expect
    if got!=expect: print("DIFF expected",expect,"got",got,"|",passage[:60],"|",answer)
# durations
P="The lease runs for 2 years. Reply within 2 weeks. The term is 12 months. Probation 90 days."
for a,e in [("The lease runs 24 months.","keep"),("The lease runs 24 days.","replace"),("Reply within 14 days.","keep"),("Reply within 14 months.","replace"),("The term is 1 year.","keep"),("The term is 1 week.","replace"),("The term is 52 weeks.","replace"),("Probation is 3 months.","replace"),("Probation is 90 days.","keep"),("The lease is 2 years and 3 months.","replace"),("Reply within two weeks.","keep"),("Reply within a fortnight.","keep"),("The lease runs 730 days.","replace"),("The lease runs 24 hours.","replace"),("Reply within 2 months.","keep"),("Reply within 14 weeks.","replace")]:
    t(P,a,e)
# glued
P="The fine is Rs 3,500 and interest 9%. Section 18 applies. 363 S.E.2d 295 was cited."
for a,e in [("The fine is Rs3,500.","keep"),("The fine is Rs18000.","replace"),("The fine is INR3500.","keep"),("The fine is USD3500.","keep"),("Interest is a9%.","keep"),("Interest is x18%.","replace"),("Cited at 363 SE2d 295.","keep"),("Cited at 364 SE2d 295.","replace"),("The fine is Rs.3,500.","keep"),("The fine is Rs.35,000.","replace"),("Interest is 9pct.","keep"),("See Section18.","keep"),("The fine is 3500rupees.","keep"),("The fine is 35000rupees.","replace"),("The fine is ₹3,500.","keep"),("The fine is ₹3500/-.","keep"),("The fine is ₹5300.","replace"),("Interest is 0.9%.","replace"),("Interest is 90%.","replace"),("Interest is 9 per cent.","keep"),("The fine is 3.5 thousand rupees.","keep"),("The fine is 3500 INR.","keep"),("The fine is Rs 3 500.","keep"),("The fine is Rs 3.500.","replace"),("The fine is Rs 3,50.","replace")]:
    t(P,a,e)
# derived
P="Fee A is Rs 1,200, fee B is Rs 800 and fee C is Rs 500. The case number is 2000."
for a,e in [("Fee A is Rs 1,200 and fee B Rs 800, a total of Rs 2,000 [1].","keep"),("Fees A, B and C total Rs 2,500 [1].","keep"),("Fee A and B together come to Rs 2,000.","replace"),  # parts not named in answer? A=1,200 B=800 named? text "Fee A and B" no amounts -> replaced by design
 ("Fee A is Rs 1,200 and fee B Rs 800; the difference is Rs 400.","keep"),("Fee A is Rs 1,200 and fee B Rs 800; the difference is Rs 500.","replace"),
 ("Fee A is Rs 1,200 and fee B Rs 800; additional charges are Rs 2,000.","replace"),("Fee A is Rs 1,200 and fee B Rs 800; overall Rs 2,000.","replace"),
 ("Fee A is Rs 1,200 and fee B Rs 800; in all Rs 2,000.","keep"),("Fee A is Rs 1,200 and fee B Rs 800. The balance is Rs 400.","keep"),
 ("Fee A is Rs 1,200 and fee B Rs 800. Total: 2,000. The case number is 2000.","keep"),
 ("The total is Rs 2,001 given Rs 1,200 and Rs 800.","replace"),
 ("Fee A is Rs 1,200 and fee B Rs 800. The total number of days was 2,000.","keep"),  # known leniency: total word near figure
 ("Fee A is Rs 1,200. The total is Rs 1,700, from Rs 1,200 and Rs 500.","keep"),
 ("Fee C is Rs 500. A total of Rs 700 is due, being Rs 500 plus Rs 200.","replace"),
 ("The remaining sum is Rs 700 after Rs 1,200 less Rs 500.","keep"),
 ("The total is Rs 3,700 (Rs 1,200 + Rs 800 + Rs 500 + Rs 1,200).","replace"),]:
    t(P,a,e)
print(n[0],"/",n[1],"as expected")
