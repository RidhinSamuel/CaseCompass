import sys
sys.path.insert(0,"/home/user/wt-retestR2/backend")
from app.services.rag import check_answer
n=[0,0]
def t(passage, answer, expect):
    r=check_answer(answer+" [1]",[passage]); got="keep" if "could not" not in r else "replace"
    n[1]+=1; n[0]+= got==expect
    if got!=expect: print("DIFF expected",expect,"got",got,"|",passage[:60],"|",answer)
P="Order dated 5 April 2021; hearing on 1st Sept., 2021; judgment on 30 June 2022."
for a,e in [("Order 05/04/2021.","keep"),("Order 04/05/2021.","keep"),("Order 06/04/2021.","replace"),("Order 5.4.21.","keep"),("Order 5-4-2021.","keep"),("Order 5/4/21.","keep"),("Hearing on 1 September 2021.","keep"),("Hearing 01/09/2021.","keep"),("Hearing 09/01/2021.","keep"),("Hearing 1 Sep 2021.","keep"),("Hearing 2 Sep 2021.","replace"),("Judgment 30/06/2022.","keep"),("Judgment 06/30/2022.","keep"),("Judgment 31/06/2022.","replace"),("Judgment 30 June 2023.","replace"),("Judgment 30-Jun-2022.","keep"),("Judgment 30th day of June, 2022.","keep"),("Judgment on June 30,2022.","keep"),("Judgment on the 30th June 2022.","keep"),("Judgment in June 2022.","keep"),("Judgment in 2022.","keep"),("Judgment in 2023.","replace")]:
    t(P,a,e)
P2="Dated 10/11/2020 and 11/10/2020."
for a,e in [("Dated 10/11/2020.","keep"),("Dated 11/10/2020.","keep"),("Dated 10 November 2020.","keep"),("Dated 11 October 2020.","keep"),("Dated 12/10/2020.","replace")]:
    t(P2,a,e)
print(n[0],"/",n[1])
