import sys, time
sys.path.insert(0,"/home/user/wt-retestR2/backend")
from app.services.rag import check_answer, CONFLICT_ANSWER, NOT_FOUND_ANSWER
def kept(a,p): return check_answer(a,p)==a
P1="The lessee shall pay a security deposit of Rs 45,000 and monthly rent of Rs 12,500. Interest on arrears is charged at 18% per annum. The lease term is 3 years commencing on 05/04/2021. Notice of 30 days is required."
P2="Agreed this 3rd day of February, 2019 between the parties. The purchase price is $1,250,000.00 payable as $250,000 on signing and $1,000,000 on closing. Penalty of 2.5% applies."
P3="The tribunal awarded compensation of Rs 3,00,000 and costs of Rs 25,000 on 14-Nov-2022. The appeal was filed on 14.11.2022 under Section 138. Interest at 9 percent per annum from 01/02/2020."
P4="The contractor shall complete work within 90 days. Liquidated damages are Rs 5,000 per day, capped at 10 percent of the contract price of Rs 8 lakh. Warranty period is two years."
PP=[P1,P2,P3,P4]
OK=[ # (answer, passages indices) correct answers in assorted forms
("The deposit is Rs 45,000 and the rent is Rs 12,500 per month [1].",[0]),
("The security deposit is INR 45000 [1].",[0]),
("Interest on arrears is 18 percent a year [1].",[0]),
("Interest is eighteen percent per annum [1].",[0]),
("The lease is for three years starting 5 April 2021 [1].",[0]),
("The lease commences on April 5, 2021 [1].",[0]),
("The lease runs 36 months from 05.04.2021 [1].",[0]),
("The total of the deposit and one month's rent is Rs 57,500 [1].",[0]),
("Deposit plus monthly rent comes to a total of Rs 57,500 [1].",[0]),
("The purchase price is $1.25 million [2].",[1]),
("The price is $1,250,000 [2].",[1]),
("$250,000 is paid on signing and $1,000,000 on closing, a total of $1,250,000 [2].",[1]),
("The agreement is dated 3 February 2019 [2].",[1]),
("The agreement is dated February 3rd, 2019 [2].",[1]),
("The agreement is dated 03/02/2019 [2].",[1]),
("The agreement was made on the 3rd of February 2019 [2].",[1]),
("Penalty is 2.5% [2].",[1]),
("Compensation is Rs 3 lakh and costs Rs 25,000 [3].",[2]),
("Compensation of Rs 3,00,000 plus costs of Rs 25,000 gives a total of Rs 3,25,000 [3].",[2]),
("The award was made on 14 November 2022 [3].",[2]),
("The appeal was filed on 14 Nov 2022 [3].",[2]),
("Interest runs at 9% from 1 February 2020 [3].",[2]),
("Interest runs at 9% from 02/01/2020 or 1 Feb 2020 [3].",[2]),
("The work must be done in 90 days [4].",[3]),
("Damages are Rs 5,000 a day [4].",[3]),
("The cap is 10% of Rs 8,00,000 [4].",[3]),
("The cap is ten percent of Rs 800,000 [4].",[3]),
("The warranty is 24 months [4].",[3]),
("The warranty is two years [4].",[3]),
("Under Section 138 the appeal was filed [3].",[2]),
("According to Passage 4, the work is due in 90 days.",[3]),
("Notice of thirty days is required [1].",[0]),
("The difference between the price and the signing payment is $1,000,000 [2].",[1]),
("Rent for a year is Rs 1,50,000 in total [1].",[0]),   # derived by multiplication: tester expects probably replaced (not supported) - flag
("The security deposit is about Rs 45 thousand [1].",[0]),
("Rent is Rs. 12,500/- per month [1].",[0]),
("The lease started on 5-4-2021 [1].",[0]),
("The lease started on 5th April, 2021 [1].",[0]),
("The lease started on the fifth day of April 2021 [1].",[0]),
("The lease started in April 2021 [1].",[0]),
("Both Rs 3,00,000 and Rs 25,000 were awarded, totalling Rs 3,25,000 [3].",[2]),
("Compensation exceeds costs by Rs 2,75,000 [3].",[2]),
]
BAD=[
("The deposit is Rs 54,000 [1].",[0]),
("Interest is 19% [1].",[0]),
("Interest is 1.8% [1].",[0]),
("The lease is for 4 years [1].",[0]),
("The lease commences on 4 May 2021 [1].",[0]),
("The lease commences on 5 April 2022 [1].",[0]),
("The total is Rs 60,000 [1].",[0]),
("The total of deposit and rent is Rs 57,000 [1].",[0]),
("In total the lessee pays Rs 45,000 plus Rs 12,000 [1].",[0]),
("The purchase price is $1,520,000 [2].",[1]),
("The agreement is dated 2 February 2019 [2].",[1]),
("The agreement is dated 3 March 2019 [2].",[1]),
("The agreement is dated 3 February 2018 [2].",[1]),
("The agreement is dated 02/03/2019 [2].",[1]),   # 2 March / Feb 3 reading? 02/03 -> 2 Mar or 3 Feb(US) -> US reading matches 3 Feb. ambiguous: by design accepted
("Penalty is 25% [2].",[1]),
("Compensation is Rs 30 lakh [3].",[2]),
("The total of compensation and costs is Rs 3,52,000 [3].",[2]),
("The award was on 11 November 2022 [3].",[2]),
("The award was on 14 November 2021 [3].",[2]),
("Interest runs at 9% from 1 March 2020 [3].",[2]),
("Interest runs at 9% from 02/03/2020 [3].",[2]),
("Work must be done in 60 days [4].",[3]),
("Work must be done in 9 days [4].",[3]),
("Damages are Rs 50,000 a day [4].",[3]),
("The warranty is 2 months [4].",[3]),
("The warranty is 20 years [4].",[3]),
("The warranty is 12 months [4].",[3]),
("Notice of 3 days is required [1].",[0]),
("Notice of 300 days is required [1].",[0]),
("The additional fine is Rs 57,500 [1].",[0]),   # additive word with figure = deposit+rent: original defect class -> must be replaced (no total word)
("An additional Rs 57,500 is payable [1].",[0]),
("The net amount is Rs 32,500 [1].",[0]),  # 45000-12500 = 32500 with removed word 'net' -> must replace
("The overall payable is Rs 57,500 [1].",[0]),
("The total is Rs 57,500 and 99 days notice [1].",[0]),   # total ok, 99 days invented
("Total of Rs 2,00,000 [1].",[0]),
("The total payable is Rs 3,25,001 [3].",[2]),
("Rs 3,25,000 was paid [3].",[2]),  # sum with no total word -> by design replaced? (fails safe)
("The price was $ 1250000 and also $ 125000 [2].",[1]),
("The date is 14.11.2023 [3].",[2]),
("The date is 11.14.2022 [3].",[2]),
("Compensation is 3,00,000% [3].",[2]),
("It was Rs300000 and Rs250000 [3].",[2]),
("Warranty 2 years and 5 months [4].",[3]),
("Warranty 1 year and 11 months [4].",[3]),
("Warranty is 2.5 years [4].",[3]),
]
def run(L,expect_keep):
    bad=[]
    for a,idx in L:
        ps=[PP[i] for i in range(4)]
        r=check_answer(a,ps)
        k = r==a
        tag="KEPT" if k else ("NOTFOUND" if r==NOT_FOUND_ANSWER else "REPLACED")
        if k!=expect_keep: bad.append((tag,a))
    return bad
print("CORRECT answers (expect kept):",len(OK))
for t,a in run(OK,True): print("  ",t,"|",a)
print("WRONG answers (expect replaced):",len(BAD))
for t,a in run(BAD,False): print("  ",t,"|",a)
# linear check
for shape in ["1"+" "*20000+" [1]","1"+"\n"*20000+" [1]","1"*20000+" [1]","1,"*10000+" [1]","Rs "*7000+"1 [1]","1."*10000+" [1]","12/"*7000+" [1]","3 lakh "*3000+" [1]","March "*3000+"3 2020 [1]","["*10000+"1]"]:
    t=time.perf_counter(); check_answer(shape,[P1]); dt=time.perf_counter()-t
    print(f"linear shape {shape[:12]!r}.. len={len(shape)} {dt*1000:.0f} ms")
