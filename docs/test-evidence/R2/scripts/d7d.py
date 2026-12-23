import sys
sys.path.insert(0,"/home/user/wt-retestR2/backend")
from app.services.rag import check_answer
n=[0,0]
def t(passage, answer, expect):
    r=check_answer(answer,[passage]); got="keep" if "could not" not in r else "replace"
    n[1]+=1; n[0]+= got==expect; print(("ok  " if got==expect else "DIFF"),expect,got,"|",passage[:50],"|",answer)
for p,a,e in [
 ("The term is 33 months.","The term is 2 years and 9 months [1].","keep"),
 ("The term is 2 years and 9 months.","The term is 33 months [1].","keep"),
 ("The term is 18 months.","The term is 1.5 years [1].","keep"),
 ("The term is 1.5 years.","The term is 18 months [1].","keep"),
 ("Cited as 363 S.E.2d 295.","See 363 SE2d 295 [1].","keep"),
 ("Cited as 363 SE2d 295.","See 363 S.E.2d 295 [1].","keep"),
 ("Cited as 363 S.E.2d 295.","See 364 S.E.2d 295 [1].","replace"),
 ("Heard at 10.30 a.m.","Heard at 10:30 am [1].","keep"),
 ("Heard at 10:30 am.","Heard at 10.30 a.m. [1].","keep"),
 ("Heard at 10:30 am.","Heard at 11:30 am [1].","replace"),
 ("Paid Rs 12 000.","Paid Rs 12,000 [1].","keep"),
 ("Paid Rs 12,000.","Paid Rs 12 000 [1].","keep"),
 ("Paid Rs 12,000.","Paid Rs 21,000 [1].","replace"),
 ("Awarded 3 lakh 50 thousand.","Awarded 3.5 lakh [1].","keep"),
 ("Awarded 3.5 lakh.","Awarded 3 lakh 50 thousand [1].","keep"),
 ("Awarded 3.5 lakh.","Awarded 3 lakh 60 thousand [1].","replace"),
 ("Fine Rs 3,500.","According to Passage 1, the fine is Rs 3,500.","keep"),
 ("Fine Rs 3,500.","Passages 1 and 2 say Rs 3,500.","keep"),
 ("Fine Rs 3,500 and section 18.","The fine is Rs 3,500 [1, 18].","replace"),   # [1, 18]: 18 is not a passage; but 18 supported by 'section 18' plain
 ("Fine Rs 3,500.","The fine is Rs 3,500 [1, 18].","replace"),
 ("Fine Rs 3,500.","Section 18% applies [1].","replace"),
 ("Fine Rs 3,500, interest 9%.","The fine is Rs18000 [1].","replace"),
 ("Fine Rs 3,500, interest 9%.","The fine is INR18000 [1].","replace"),
 ("Fine Rs 3,500, interest 9%.","The fine is USD18000 [1].","replace"),
 ("Fine Rs 3,500, interest 9%.","Interest is a18% [1].","replace"),
 ("Fine Rs 3,500, interest 9%.","Interest is x18% [1].","replace"),
 ("Fine Rs 18,000.","The fine is Rs18000 [1].","keep"),
 ("Fine Rs 3,500, interest 9%.","The fine is Rs3500 [1].","keep"),
 ("The lease runs for 2 years.","The lease runs for 24 days [1].","replace"),
 ("Reply within 2 weeks.","Reply within 14 months [1].","replace"),
 ("The term is 12 months.","The term is 1 week [1].","replace"),
 ("The lease runs for 2 years.","The lease runs for 24 months [1].","keep"),
 ("Reply within 2 weeks.","Reply within 14 days [1].","keep"),
 ("Dated this 12th day of March, 2020.","Dated 12 March 2020 [1].","keep"),
 ("Dated 5th day of June 2019.","Dated 5 June 2019 [1].","keep"),
 ("Born August 21,1984.","Born 21 August 1984 [1].","keep"),
 ("Dated 12-Mar-2020.","Dated 12 March 2020 [1].","keep"),
 ("Dated 12/03/20.","Dated 12 March 2020 [1].","keep"),
 ("Dated 12/03/20.","Dated 12 March 2021 [1].","replace"),
 ("Dated 12.03.2022 only.","Dated 12.03.2022 [1].","keep"),
 ("Fine was 12 rupees and costs 30 rupees.","An additional fine of 42 rupees was imposed [1].","replace"),
 ("Rs 2,00,000 was paid. The case number is 150000.","The total paid was Rs 3,50,000 [1].","replace"),
]: t(p,a,e)
print(n)
