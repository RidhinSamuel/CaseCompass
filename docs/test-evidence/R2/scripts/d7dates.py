import sys
sys.path.insert(0,"/home/user/wt-retestR2/backend")
from app.services.rag import check_answer
def t(passage, answer, expect):
    r=check_answer(answer+" [1]",[passage]); got="keep" if r.endswith("[1]") and r!="" and "could not" not in r else "replace"
    print(("ok  " if got==expect else "DIFF"),expect.ljust(7),got.ljust(7),"|",passage[:55],"|",answer)
    return got==expect
d=[]
# passage single numeric dates
P="The agreement is dated 12/03/2022."
for a,e in [("It is dated 12 March 2022.","keep"),("It is dated 3 December 2022.","keep"),("It is dated March 12, 2022.","keep"),("It is dated December 3rd, 2022.","keep"),("It is dated 13 March 2022.","replace"),("It is dated 12 March 2023.","replace"),("It is dated 12 March 1922.","replace"),("It is dated 12/03/2022.","keep"),("It is dated 03/12/2022.","keep"),("It is dated 12.03.2022.","keep"),("It is dated 12-03-2022.","keep"),("It is dated 12 Mar 22.","keep"),("It is dated 12/03/22.","keep"),("It is dated 12/03/1922.","replace"),("It is dated 21/03/2022.","replace"),("It is dated the twelfth of March 2022.","keep")]:
    d.append(t(P,a,e))
P="Signed on 01/02/2020 and renewed on 02/01/2021."
for a,e in [("Signed 1 February 2020.","keep"),("Signed 2 January 2020.","keep"),("Renewed 1 February 2021.","keep"),("Renewed 2 January 2021.","keep"),("Signed 1 February 2021.","keep"),("Signed 3 January 2020.","replace"),("Signed on 01/02/2020 renewed 02/01/2021.","keep"),("Signed on 02/01/2020.","keep")]:
    d.append(t(P,a,e))
P="Dated 12/03/20 and 31-Dec-99."
for a,e in [("Dated 12 March 2020.","keep"),("Dated 12 March 1920.","replace"),("Dated 31 December 1999.","keep"),("Dated 31 December 2099.","replace"),("Dated 31/12/99.","keep"),("Dated 3 December 2020.","keep")]:
    d.append(t(P,a,e))
P="The contract was signed on 29/02/2020 in Delhi."
for a,e in [("Signed on 29 February 2020.","keep"),("Signed on 29 February 2021.","replace"),("Signed on 1 March 2020.","replace")]:
    d.append(t(P,a,e))
P="See section 4.2.15 and clause 3.1.2 of the agreement."
for a,e in [("See section 4.2.15.","keep"),("See section 4.2.16.","replace"),("See clause 3.1.2.","keep"),("See clause 3.1.3.","replace")]:
    d.append(t(P,a,e))
P="The hearing is on the 5th day of June, 2019 at 10.30 a.m. and the order on June 7,2019."
for a,e in [("Hearing on 5 June 2019 at 10:30 am.","keep"),("Hearing on 6 June 2019.","replace"),("Hearing at 11:30 am.","replace"),("The order was on 7 June 2019.","keep"),("The order was on 7 June 2018.","replace"),("Hearing 5/6/2019.","keep"),("Hearing 6/5/2019.","keep"),("Hearing 7/6/2019.","keep")]:  # last: 7/6 = 7 Jun matches order date -> keep is acceptable
    d.append(t(P,a,e))
P="The notice dated 3.4.2021 gave 15 days."
for a,e in [("Notice dated 3 April 2021 gave 15 days.","keep"),("Notice dated 4 March 2021 gave 15 days.","keep"),("Notice dated 3 April 2021 gave 14 days.","replace"),("Notice dated 5 April 2021 gave 15 days.","replace")]:
    d.append(t(P,a,e))
print(sum(d),"/",len(d),"as expected")
