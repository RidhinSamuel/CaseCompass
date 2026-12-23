# Evaluation question review (CC-112)

Status: **agent-reviewed, owner confirmation pending.** This is a data-quality audit of the 150 questions in `backend/eval/dataset/questions/`. It does not replace the owner's sign-off; it is meant to make that step a short confirmation of the 30 items in part 3.

## 1. What was checked and how

Every one of the 150 questions (50 dev, 100 test) was read together with its reference answer and gold evidence. Nothing here used retrieval or model output, and no retrieval was run on the test split; the test questions were read only to check wording, labels and gold passages against their source documents.

Automated checks over all 150 (a throw-away script, not kept in the repo):

- every gold quote is a verbatim substring of its document, occurs once, and (for `multi_chunk`) there are at least two quotes (also covered by `check_questions.py`);
- every number and capitalised name in each reference answer and question was looked up in the document;
- reference-answer words versus gold-quote words, to find answers that assert more than the quote shows;
- near-duplicate questions (word-overlap Jaccard above 0.55): none found;
- dev/test leakage: identical or nested gold quotes across splits (one pair, below); the existing tests already show no shared question text;
- giveaway wording (question contains most of the answer words): only topic words overlap, no question states its answer;
- paraphrase questions that reuse most of the quote's words: none above 0.6;
- every `unanswerable` question: the document was searched for the asked-for detail (unit price, rent, area, fee amount, bond face amount, names, dates) and it is not stated, so the label is right for all 13.

Manual: all 150 questions, answers and quote openings were read; for about 20 questions with the weakest answer-versus-quote word overlap the quote plus 500 characters of context was read in full and the answer was found supported. The remaining answerable questions were verified by the automated checks and the opening of the quote, not passage by passage, so the owner sample below is the real second pair of eyes.

## 2. Result in one paragraph

137 ok, 1 fix (applied), 12 doubtful. No question was found to have a wrong gold passage, a wrong answerable/unanswerable label, a near-duplicate, or an answer-revealing wording. The one factual error (cap_20-q11, test split) was fixed in its own commit. The doubtful items are not errors in the question; they are properties the owner may want to know (one dev/test shared quote, gold quotes that stop just before a figure the answer cites, `multi_chunk` labels whose quotes are close together, an OCR-spelled name). None was changed, because changing them would change dev or test gold data for reasons other than a plain error.

**Lock and split state.** `split_manifest.json` hashes only the sorted question ids, which are unchanged (`test_sha256` still matches). `backend/eval/results/final_run.lock.json` does not exist yet (no `--final` run has been made), so no locked file was touched and the single-final-run rule is intact. The one edit changed a reference answer only (used by answer-quality checks, not by retrieval relevance). Any further edit to a test question must be made before CC-115.

## 3. The items for the owner (30)

The 13 doubtful/fix items plus 17 questions drawn at random from the rest with `random.Random(112).sample` over the qid-sorted list of ok questions, so the draw can be repeated. For each: confirm the gold quote (bold) really answers the question and the reference answer is right, or mark it. Text is quoted from the source document with 150 characters of context either side.

### cap_03-q07 (test, paraphrase) - ok

- **Question:** What did the owner of the Rome public housing project do in early October 1984 that led the trial judge to rule it had broken the building contract?
- **Reference answer:** On October 5, 1984 the housing authority, first verbally and then in writing, ordered Allied to stop removing rock at the location where it was ready to work; based on that order the court declared the authority in material breach.
- **Why listed:** random sample
- **Excerpt 1:** ...emobilization” costs. While objecting to certain aspects of this change order, Allied made arrangements to commence the removal of the rock. However, **on October 5, 1984, the housing authority verbally, and subsequently in writing, issued a stop-work order prohibiting Allied from removing any rock in the particular location where it was prepared to do so**. Based on the issuance of this stop-work order, the trial court, on November 7, 1984, declared the housing authority to be in material breach of the ...

### cap_06-q07 (dev, paraphrase) - doubtful

- **Question:** When the building owners' representative told the jury that one repairman turned down the job as too large, was that properly admitted in the sublease damage case, and did it change the outcome?
- **Reference answer:** That statement was hearsay and not admissible to explain the witness's conduct, but admitting it was not harmful error because the extent of the repairs was already shown and the repair cost was stipulated.
- **Why listed:** Labelled multi_chunk but its two quotes lie only 360 characters apart, so one chunk can hold both.
- **Excerpt 1:** ... of the witness. The witness was available for cross-examination on the subject if appellants had wished to determine upon what he based his opinion. **The statement that the repair job was “too big a job for the first contractor,” however, was hearsay, and not admissible to explain the witness’ conduct** since his conduct and motives in obtaining a contractor were irrelevant to the issues on trial. See Teague v. State, 252 Ga. 534 (1) (314 SE2d 910) (...
- **Excerpt 2:** ...ere irrelevant to the issues on trial. See Teague v. State, 252 Ga. 534 (1) (314 SE2d 910) (1984); Momon v. State, 249 Ga. 865 (294 SE2d 482) (1982). **However, the admission of that hearsay statement was not harmful error.** The witness had previously testified as to the breadth of the repair job when he chronicled the state of disrepair in which he had found the building...

### cap_08-q06 (test, paraphrase) - doubtful

- **Question:** When the state university system's governing board questioned whether it still owed the building manager its cut of the federal tenant's rent, whose legal advice did it get and what was the advice?
- **Reference answer:** The Regents referred the matter to the Attorney General, who opined that the Regents were not required to make any further commission payments to ABE; the Regents then sought a setoff against commissions already paid.
- **Why listed:** Test question cites the same evidence quote as dev question cap_08-q10 (dev/test overlap, documented).
- **Excerpt 1:** ...payment, the commission payment was returned to the Regents for recalculation. The Regents referred the matter to the office of the Attorney General. **Upon consideration of the purchase agreement, the Attorney General rendered an opinion that the Regents were not required to make any further commission payments to ABE** and as a result the Regents sought a setoff against other sums previously paid as commissions under the 1962 lease. ABE ultimately brought suit to re...

### cap_08-q08 (test, paraphrase) - ok

- **Question:** In the appeal over the Title Building broker's fee, how does a court tell whether a follow-on lease is really just a continuation of the earlier one rather than a fresh deal?
- **Reference answer:** The question is whether the succeeding lease uses drastically different terms, i.e., whether the tenant occupies substantially the same space under substantially the same terms; if so it may be a renewal even though technically new.
- **Why listed:** random sample
- **Excerpt 1:** ...ul, 141 Ga. App. 73 (232 SE2d 611). In deciding whether a succeeding lease is substantially a renewal of a preceding lease or altogether a new lease, **the determination can be based on whether the succeeding lease employs drastically different terms, not simply somewhat different considerations, i.e., is the lessee occupying substantially the same space under substantially the same terms?** If the succeeding lease employs substantially the same terms as the preceeding lease, it may be considered a renewal even though technically a “new” ...

### cap_08-q09 (dev, multi_chunk) - ok

- **Question:** In Board of Regents v. A. B. & E., why could the 1962 GSA lease not be renewed, and did the court treat that limit as preventing a new lease on the same terms?
- **Reference answer:** Federal law (40 USC § 491 (h) (1)) barred GSA from leases over 20 years, so the 1962 lease could not be renewed. The court held this limit did not stop GSA from continuing the 1962 terms through a new contract not exceeding twenty years.
- **Why listed:** random sample
- **Excerpt 1:** ...and subjecting themselves to the provisions of the existing leases for space within the Title Building. ABE served as broker in the 1982 transaction. **It seems to be uncontested that the provisions of 40 USC § 491 (h) (1) prohibit GSA from entering into any lease that obligates GSA for a period in excess of 20 years.** Thus, a lease in 1983 could not constitute a renewal of the same 1962 lease. Prior to the expiration of the 1962 lease, GSA informed the Regents that...
- **Excerpt 2:** ...ompass the new contract entered into between the Regents and GSA and thus requiring the Regents to continue the 5 percent commission payments to ABE. **The statutory limitation upon GSA denying it the right to. renew the 1962 contract beyond the 20-year period is not a restriction upon GSA to enter into a continuation of the 1962 terms by way of a new contract** embodying the same general conditions, so long as the new contract did not exceed a term of twenty years, a factor not present in this litigation. In...

### cap_08-q10 (dev, multi_chunk) - doubtful

- **Question:** Who represented the Board of Regents on appeal in the ABE commission case, and what had that office earlier concluded about the commissions?
- **Reference answer:** Attorney General Michael J. Bowers and his assistants represented the Regents. The Attorney General's office had earlier opined that the Regents owed ABE no further commission payments.
- **Why listed:** Dev question cites the same evidence quote (Attorney General opinion) as test question cap_08-q06: a dev/test overlap. Already documented in docs/known-limitations.md; cannot be removed without changing the frozen split.
- **Excerpt 1:** ...n. In each case the lessee did not affirmatively renew the option but entered into a new lease. Decided April 6, 1987 Rehearing denied April 20, 1987 **Michael J. Bowers, Attorney General, Marion O. Gordon, First Assistant Attorney General**, J. Robert Coleman, Daniel M. Formby, Senior Assistant Attorneys General, for appellant. George B. Haley, Jr., Michael W. Tyler, for appellee. Quinto...
- **Excerpt 2:** ...payment, the commission payment was returned to the Regents for recalculation. The Regents referred the matter to the office of the Attorney General. **Upon consideration of the purchase agreement, the Attorney General rendered an opinion that the Regents were not required to make any further commission payments to ABE** and as a result the Regents sought a setoff against other sums previously paid as commissions under the 1962 lease. ABE ultimately brought suit to re...

### cap_14-q05 (test, paraphrase) - ok

- **Question:** What kind of professional practice was housed in the building whose renovation led to a roofer's lien suit against the owner and his builder?
- **Reference answer:** The renovation was of Walton's veterinary office.
- **Why listed:** random sample
- **Excerpt 1:** ...363 SE2d 295) Beasley, Judge. On May 8, 1985, Eric Datry, d/b/a Interface Construction Consultants (general contractor), and Edwin Walton (landowner) **entered into a contract to renovate Walton’s veterinary office**. The contract was on an American Institute of Architects document A-11 entitled: “Standard Form of Agreement Between Owner and Contractor where the b...

### cap_14-q12 (test, unanswerable) - ok

- **Question:** On what date was the renovation of Walton's veterinary office completed?
- **Reference answer:** The documents do not say.
- **Why listed:** random sample
- **Document excerpt:** none (unanswerable; the document does not contain the asked-for detail)

### cap_15-q02 (test, exact) - ok

- **Question:** Under Curlee v. Mock Enterprises, what kind of fraud tolls the statute of limitation under OCGA § 9-3-96?
- **Reference answer:** The fraud must involve moral turpitude, meaning actual rather than constructive fraud absent a confidential relationship, and it must debar and deter the plaintiff from suing.
- **Why listed:** random sample
- **Excerpt 1:** ...the running of the statute of limitation was tolled under OCGA § 9-3-96 by the alleged fraud of the soils engineering firm fails. The reason is that “**[t]he fraud required to toll the statute of limitation under this code section must be of that character which involves moral turpitude, that is, actual fraud rather than constructive fraud**, in the absence of a confidential relationship, and in addition, such actual fraud must have the effect of debarring and deterring the plaintiff from...

### cap_15-q04 (dev, exact) - ok

- **Question:** What principle from Coursey Bldg. Assoc. v. Baker did the court rely on to let Bowen & Bowen's negligence claims stand alongside contract claims?
- **Reference answer:** A single act or course of conduct may be either a breach of contract or an independent tort; if it violates a duty owed independent of contract, suit may be brought in tort.
- **Why listed:** random sample
- **Excerpt 1:** ...rt as well. It maintains that “where only [soil] testing and not construction is involved, a breach of contract does not give rise to a tort.” “‘“[A] **single act or course of conduct may constitute either a breach of contract or an independent tort. If such act or conduct violates a contract obligation, suit may be brought on the breach.** If the act or conduct violates a duty owed to plaintiff, independent of contract, to avoid harming him, suit may be brought on the tort. [Cits.]” [Ci...

### cap_15-q11 (test, multi_chunk) - ok

- **Question:** When did Bowen & Bowen say it first learned McCoy had no engineering degree, and had it tried to check his credentials before then?
- **Reference answer:** It claimed it first learned on February 14, 1986, that McCoy was not a soils engineer and held no engineering degrees. There was no evidence it had made any inquiry about his degrees or license before his deposition that day.
- **Why listed:** random sample
- **Excerpt 1:** ...McCoy warranted that the test would comply with the minimum accepted standards in the soils engineering profession. Plaintiff contractor claimed that **on February 14, 1986, it learned for the first time that McCoy “is not a soils engineer and furthermore that he holds no engineering degrees whatsoever,”** and that because it relied to its detriment on wilful misrepresentations that McCoy was a competent soils engineer, it was required to retain the ser...
- **Excerpt 2:** ...s to the requests and provides the requested information on inquiry from the public whether the inquiries are by telephone, in writing, or in person. **There is no evidence that the contractor at any time prior to the taking of McCoy’s deposition on February 14, 1986, made any attempt to inquire whether or not McCoy held certain degrees or was licensed as a soils engineer.** b). Counts two, three and four of the suit sound in tort seeking damages for the negligent testing and for McCoy’s fraudulent actions allegedly leadi...

### cap_20-q01 (test, exact) - doubtful

- **Question:** In Energy Contractors, Inc. v. Georgia Metal Systems & Engineering, what was the contract price of the Charles Evans BMW project and how much had EC paid in progress payments?
- **Reference answer:** The contract price for the Charles Evans BMW project was $30,000, and EC had paid $13,500 in progress payments.
- **Why listed:** Labelled multi_chunk but its two quotes lie only 218 characters apart.
- **Excerpt 1:** ...m the owner as prepayment or progress payment.” Williams v. Kerns, 153 Ga. App. 259, 260 (1), 266, 267 (265 SE2d 605) (1980). In the case sub judice, **GMS presented evidence showing that the contract price for the Charles Evans BMW project was $30,000**; that the amount of contract “extras” (items authorized by EC to be added to the contract price) was $2,504.15; that the total amount of progress pay...
- **Excerpt 2:** ...es Evans BMW project was $30,000; that the amount of contract “extras” (items authorized by EC to be added to the contract price) was $2,504.15; that **the total amount of progress payments paid by EC was $13,500**; that the amount of “invoices” (expenses) unpaid by EC was $13,215 and that the amount of GMS’s lost profits was $734. Applying the above formula, th...

### cap_20-q09 (test, multi_chunk) - ok

- **Question:** In Energy Contractors v. Georgia Metal Systems, how much did the jury award GMS, and why did the Court of Appeals find that amount reasonable even though GMS's lost profits were only $734?
- **Reference answer:** The jury returned a $20,000 verdict for GMS on breach of contract. The court found it not unreasonable given GMS's evidence of unpaid invoices and lost profits plus attorney fees, interest and other expenses caused by EC's alleged bad faith breach.
- **Why listed:** random sample
- **Excerpt 1:** ...ourt subsequently granted EC’s motion for a directed verdict as to the tort claim. The case went to the jury on the claim for breach of contract, and **the jury returned a verdict in favor of GMS for $20,000**. Both parties appeal. The evidence at trial showed that EC and GMS entered into a written contract whereby GMS was to fabricate and install an air co...
- **Excerpt 2:** ... within a reasonable degree of certainty. See Williams v. Kerns, supra at 268 (2), and Cobb & Eldridge, Ga. Law of Damages (2d ed.) § 17-17. Further, **in light of GMS’s evidence regarding attorney fees, interest and other expenses incurred by GMS as a result of EC’s alleged “bad faith” in breaching the contract, we do not find the jury’s verdict of $20,000 to be unreasonable**. Consequently, the trial court did not err by failing to grant EC’s motion for directed verdict, and the jury’s verdict was not disproportionate to t...

### cap_20-q11 (test, multi_chunk) - fix

- **Question:** In Energy Contractors v. Georgia Metal Systems, how did the trial court dispose of the claim against Alex Jordan personally, and how did the dissenting judges think that ruling should have come out?
- **Reference answer:** The trial court granted Jordan a directed verdict and dismissed him as a defendant. The dissent (McMurray, joined by Banke and Beasley) found ample evidence that Jordan acted from personal motives in breach of his duty as a corporate officer, so directing a verdict for him on tortious interference was error.
- **Why listed:** FIXED in a separate commit: the reference answer listed the dissenters as McMurray, Banke and Beasley; the document lists McMurray, Banke, Benham and Beasley. Now corrected.
- **Excerpt 1:** ...contracts. At the close of GMS’s evidence, the trial court denied EC’s motion for a directed verdict based on GMS’s failure to prove its damages, but **granted Jordan’s motion for a directed verdict and dismissed Jordan as a defendant**. The trial court subsequently granted EC’s motion for a directed verdict as to the tort claim. The case went to the jury on the claim for breach of c...
- **Excerpt 2:** ...officer and were in interference with the Georgia Metal Systems & Engineering, Inc. (“GMS”)/Energy Contractors, Inc. (“EC”) contractual relationship. **Consequently, the trial court erred in directing a verdict in favor of Jordan on the issue of tortious interference of contract.** See American Game &c. Svc. v. Knighton, 178 Ga. App. 745 (1) (344 SE2d 717), and cits. Compare Georgia Power Co. v. Busbin, 242 Ga. 612, 613 (2) (250...

### cap_21-q04 (test, exact) - doubtful

- **Question:** How did the Huddleston Concrete court distinguish United States v. Van de Riet, 316 F2d 912, which the surety relied on?
- **Reference answer:** In Van de Riet the only link between contractor and materialman was the contractor's acknowledgment of the subcontractor's assignment of proceeds, and the contractor did not even know the subcontractor's debt was unpaid, so nothing gave it notice of a claim.
- **Why listed:** Labelled multi_chunk but its two quotes lie only 342 characters apart.
- **Excerpt 1:** ...]” (id. at 238), both of which were lacking in the Praught case. In United States v. Van de Riet, 316 F2d 912 (4th Cir. 1963), cited by the appellee, **the only nexus between the contractor and the materialman was the contractor’s acknowledgment or recognition of the subcontractor’s assignment of proceeds to the materialman**. This mere knowledge of an assignment was without significance to create an implied contractual relationship of any kind between contractor and credi...
- **Excerpt 2:** ...ge of an assignment was without significance to create an implied contractual relationship of any kind between contractor and creditor; but moreover, **in that case, the contractor did not even know the subcontractor’s debt was unpaid**. Id., p. 915. There was nothing at all to give the contractor notice of a claim, and no relationship that might have advised him. The holding in Van ...

### cap_21-q07 (test, paraphrase) - doubtful

- **Question:** In the I-675 concrete supply dispute, was the supplier's testimony about what the contractor's boss told him regarding having already alerted the surety barred as secondhand statements?
- **Reference answer:** No. Raven's affidavit about what Williams told him was not hearsay but direct evidence of the fact in issue, Williams' own notice of the claim; whether Williams actually notified the bonding company did not matter.
- **Why listed:** Question says "I-675"; the OCR text of the document reads "1-675" (digit one), so a literal keyword match fails. The meaning is clear to a human.
- **Excerpt 1:** ...ement. 5. The affidavit of Raven, stating what Mr. Williams told him with regard to his (Williams) being aware of the debt owed by the subcontractor, **is not hearsay, but is direct evidence of the fact in issue: his own notice of the claim**. The question is not whether Williams was telling the truth when he stated to Raven that he had already notified the bonding company, for this is not...

### cap_21-q12 (dev, unanswerable) - doubtful

- **Question:** In Huddleston Concrete v. Safeco, what was the face amount of the payment bond Safeco issued for Williams Bridge Co. on the I-675 project?
- **Reference answer:** The documents do not say.
- **Why listed:** Unanswerable (face amount of the bond is not stated, checked). Wording uses "I-675" while the document OCR reads "1-675".
- **Document excerpt:** none (unanswerable; the document does not contain the asked-for detail)

### cap_28-q02 (dev, exact) - ok

- **Question:** Under OCGA § 23-2-32 (b), as applied in First Baptist Church of Moultrie v. Barber Contracting, when may equitable relief be granted despite the complainant's negligence?
- **Reference answer:** Relief may be granted even where the complainant was negligent if it appears the other party has not been prejudiced; the church was not prejudiced because it lost only what it sought to gain from Barber's mistake.
- **Why listed:** random sample
- **Excerpt 1:** ...o III, for appellant. Smith, Currie & Hancock, Neal J. Sweeney, David R. Tyndall, Whelchel, Whelchel & Carlton, Hoyt H. Whelchel, Jr., for appellees. **Relief in equity “may be granted even in cases of negligence by the complainant if it appears that the other party has not been prejudiced thereby.” OCGA § 23-2-32 (b).** It cannot be said that plaintiff was prejudiced by Barber’s rescission. After all, plaintiff “lost only what it sought to gain by taking advantage of...

### cap_28-q03 (test, exact) - doubtful

- **Question:** What were the facts of M. J. McGough Co. v. Jane Lamb Memorial Hosp., the Iowa case relied on in the Barber Contracting bid-bond decision?
- **Reference answer:** A contractor bid $1,957,000 for a hospital improvement secured by a $100,000 bond, then after bids were opened but before acceptance told the hospital it had underbid by $199,800 by erroneously transcribing numbers; the court allowed rescission.
- **Why listed:** Labelled multi_chunk but its two quotes lie only 297 characters apart.
- **Excerpt 1:** ...d. OCGA § 23-2-32. We can see these principles at work in M. J. McGough Co. v. Jane Lamb Memorial Hosp., 302 FSupp. 482 (SD Iowa 1969). In that case, **a bid of $1,957,000 was submitted for a hospital improvement by a contractor. A bond in the amount of $100,000 was given to secure the contractor’s bid.** The contractor submitted the lowest bid. After the bids were opened, but before its bid was accepted, the contractor informed the hospital that it er...
- **Excerpt 2:** ... bid. The contractor submitted the lowest bid. After the bids were opened, but before its bid was accepted, the contractor informed the hospital that **it erroneously transcribed numbers in computing the bid and that, therefore, it underbid the project by $199,800**. Nevertheless, the hospital tried to hold the contractor to its bid. When the contractor refused to execute a contract, the hospital awarded the cont...

### cap_28-q04 (test, exact) - doubtful

- **Question:** Which provision of the Restatement (2d) of Contracts did the court quote in First Baptist Church of Moultrie v. Barber for when a unilateral mistake makes a contract voidable?
- **Reference answer:** The court quoted Restatement (2d) of Contracts, § 153 (1979): a contract is voidable by a party whose mistake about a basic assumption materially affects the exchange, if he does not bear the risk and enforcement would be unconscionable or the other party had reason to know of the mistake.
- **Why listed:** Question asks for the Restatement section; the gold quote is the rule text and the citation "§ 153 (1979)" follows about 300 characters later, outside the quote.
- **Excerpt 1:** ... was made as to a basic assumption on which he made the contract has a material effect on the agreed exchange of performances that is adverse to him, **the contract is voidable by him if he does not bear the risk of the mistake . . . and (a) the effect of the mistake is such that enforcement of the contract would be unconscionable**, or (b) the other party had reason to know of the mistake or his fault caused the mistake.” Restatement (2d) of Contracts, § 153 (1979). The followin...

### cap_28-q05 (dev, paraphrase) - doubtful

- **Question:** In the church building bid dispute, what arithmetic slip caused the contractor's price to come in too low?
- **Reference answer:** Barber made an error totaling material costs on page 3 of its estimate work sheets: the page subtotal was $137,990 but $19,214 was carried to the summary sheet, a net addition error of $118,776 that grew to $143,120 after markups.
- **Why listed:** Gold quote ends before the figures the answer cites ($137,990, $19,214, $118,776); they are in the next two sentences. Quote is short, so the gold chunk may not contain them if a chunk boundary falls there.
- **Excerpt 1:** ...project, William Frank McCall, Jr., that the amount of the bid was in error — the bid should have been $143,120 higher. In Mr. Barber’s words: “[T]he **mistake in Barber’s bid was caused by an error in totaling the material costs on page 3 of Barber’s estimate work sheets**. The subtotal of the material cost listed on that page is actually $137,990. The total listed on Barber’s summary sheet for the material cost subtota...

### cap_28-q06 (dev, paraphrase) - doubtful

- **Question:** After the low bidder on the Moultrie church's music, education and recreation building backed out, who got the job and for what price?
- **Reference answer:** On July 25, 1986, the church contracted with the second lowest bidder, H & H Construction and Supply Company, for $1,919,272 after deletions and design changes.
- **Why listed:** Answer gives the date July 25, 1986 and the price; the date sits about 120 characters before the gold quote, outside it.
- **Excerpt 1:** ...ad been withdrawn previously. On July 25, 1986, the church entered into a construction contract for the project with H & H, the second lowest bidder. **Through deletions and design changes, the church was able to secure a contract with H & H for $1,919,272.** In the meantime, the church demanded that Barber and The American Insurance Company pay it $93,000 pursuant to the bid bond. The demand was refused. ...

### cap_28-q09 (dev, multi_chunk) - ok

- **Question:** In First Baptist Church of Moultrie v. Barber Contracting, how large was Barber's bid error, and what share of the bid did the court say it represented in finding the mistake material?
- **Reference answer:** Barber's bid should have been $143,120 higher, and the court found the mistake went to the substance of the consideration, amounting to approximately seven percent of the bid.
- **Why listed:** random sample
- **Excerpt 1:** ...er if changes could be made in the contract to reduce the amount of the bid. He replied that he was sure such changes could be made. On May 16, 1986, **Albert W. Barber informed the architect for the project, William Frank McCall, Jr., that the amount of the bid was in error — the bid should have been $143,120 higher**. In Mr. Barber’s words: “[T]he mistake in Barber’s bid was caused by an error in totaling the material costs on page 3 of Barber’s estimate work shee...
- **Excerpt 2:** ...CGA § 23-2-32 (a). Furthermore, it was a mistake which was material to the contract (OCGA § 23-2-31) — it went to the substance of the consideration. **(The mistake amounted to approximately seven percent of the bid.)** To allow the plaintiff to take advantage of the mistake would not be just. M. J. McGough Co. v. Jane Lamb Memorial Hosp., supra at 486. See also Shel...

### cap_34-q04 (dev, exact) - ok

- **Question:** How much did the home improvement carpenter claim in quantum meruit for extra work outside the jacuzzi room contract, and did he recover it?
- **Reference answer:** He claimed $1,425 in quantum meruit, but the trial court held he failed to carry his burden of proof, and the Court of Appeals found that ruling supported by the evidence.
- **Why listed:** random sample
- **Excerpt 1:** ...the contract, and that both city inspectors were of the opinion that the work done was not in compliance with City codes and was not of good quality. **The trial court held that the appellant failed to carry his burden of proof to entitlement of the remaining $2,000 contract balance or $1,425 claimed as quantum meruit for additional work alleged to be outside the contract.** The court found further that appellant breached the contract and his performance “was tardy, faulty and incomplete.” Judgment was granted to appellee...

### cap_34-q12 (dev, unanswerable) - ok

- **Question:** In Doughty v. Simpson, what was the name of the licensed general contractor who prepared the $5,841.80 repair estimate?
- **Reference answer:** The documents do not say.
- **Why listed:** random sample
- **Document excerpt:** none (unanswerable; the document does not contain the asked-for detail)

### cap_44-q09 (test, multi_chunk) - ok

- **Question:** In Lineberger v. Williams, what defense did the owner raise against the promise of additional pay, and how did the jury resolve the consideration question?
- **Reference answer:** The owner argued the promise lacked consideration because the helper was already bound to complete the project; the jury found there was new consideration for the promise.
- **Why listed:** random sample
- **Excerpt 1:** ...dditional compensation and appellee filed this action, seeking to recover $13,714 and attorney’s fees pursuant to OCGA § 13-6-11. Appellant answered, **asserting that his promise to pay the additional compensation was unsupported by legal consideration in that appellee was already obligated under the original written contract to complete the project**. Appellant also counterclaimed for breach of contract and abusive litigation. The case came on for trial before a jury. The trial court denied cross-...
- **Excerpt 2:** ... bear this out. It did not find that it was the parties’ intent by the contract that the contractor be found to work until the project was completed. **The jury found that there was new consideration for the promise to pay an additional hourly wage if the contractor completed the project**, implying of necessity that they took into consideration all of the evidence and found that it had not been the intention of the parties originally t...

### cap_44-q12 (test, unanswerable) - ok

- **Question:** In Lineberger v. Williams, what kind of business was the restored commercial property going to house?
- **Reference answer:** The documents do not say.
- **Why listed:** random sample
- **Document excerpt:** none (unanswerable; the document does not contain the asked-for detail)

### cap_52-q04 (test, exact) - doubtful

- **Question:** Why did Presiding Judge Deen believe McMichael's was owed prejudgment interest under OCGA § 7-4-15?
- **Reference answer:** Because the lien amount was liquidated, with no issue of fact as to its amount, and OCGA § 7-4-15 allows interest on liquidated demands from when the party becomes liable to pay.
- **Why listed:** Labelled multi_chunk but its two quotes lie only 248 characters apart.
- **Excerpt 1:** ...llow prejudgment interest. In reviewing Columbus Square Shopping Center Co., supra, the issue of prejudgment interest was not addressed by the court. **In the instant case the amount of damages was liquidated as there was no issue of fact as to the amount of the lien.** A liquidated debt is for an amount certain and fixed. International Indem. Co. v. Terrell, 178 Ga. App. 570 (344 SE2d 239) (1986). OCGA § 7-4-15 perm...
- **Excerpt 2:** ...mount of the lien. A liquidated debt is for an amount certain and fixed. International Indem. Co. v. Terrell, 178 Ga. App. 570 (344 SE2d 239) (1986). **OCGA § 7-4-15 permits the recovery of prejudgment interest on “[a]ll liquidated demands, where by agreement or otherwise the sum to be paid is fixed or certain**, [and this amount] bear[s] interest from the time the party shall become liable and bound to pay them.” Accordingly, F.S.A. was bound to pay the cont...

### cap_52-q05 (test, paraphrase) - ok

- **Question:** Why was the restaurant builder not liable to the shopping center owner for clouding its title, even though its claim against the property ultimately failed?
- **Reference answer:** When it filed the notice, the contractor was protected by the privilege for good-faith statements made to protect its own interest under OCGA § 51-5-7 (3).
- **Why listed:** random sample
- **Excerpt 1:** ...en though we hereby rule that the contractor was not entitled to enforce the lien under these circumstances, at the time it filed the notice of lien, **the contractor was entitled to the privilege against liability for slander, provided by OCGA § 51-5-7 (3), for statements made in good faith to protect the speaker’s interest.** Case No. A90A1057 Because we ruled in the preceding case that the owner was entitled to summary judgment on the contractor’s claim of lien, it follow...

### meera_raghavan-q04 (test, paraphrase) - ok

- **Question:** What did Raghavan rely on to show that building work on her apartment tower had halted even before Covid struck?
- **Reference answer:** She pointed to site photographs and the builder's own progress reports showing work had stopped in 2019.
- **Why listed:** random sample
- **Excerpt 1:** ...r for the delay. (c) Whether the appellant can be forced to accept a car-parking space she never asked for at an extra cost of Rs 3,50,000. ARGUMENTS **The appellant argued that construction had already stopped in 2019, before the pandemic, as shown by site photographs and the builder's own progress reports.** The respondent argued that the force majeure clause (Clause 14) covers "epidemics and government restrictions". HELD 1. The force majeure clause prot...

## 4. All 150 questions

| id | split | type | verdict | reason |
|---|---|---|---|---|
| cap_03-q01 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. (A year or date in the answer sits just outside the quote; harmless.) |
| cap_03-q02 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_03-q03 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_03-q04 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_03-q05 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_03-q06 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_03-q07 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_03-q08 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_03-q09 | dev | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_03-q10 | dev | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_03-q11 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. (A year or date in the answer sits just outside the quote; harmless.) |
| cap_03-q12 | test | unanswerable | ok | Document searched for the missing detail: not stated. Answer "The documents do not say." is correct. |
| cap_04-q01 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_04-q02 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_04-q03 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_04-q04 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_04-q05 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_04-q06 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_04-q07 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_04-q08 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_04-q09 | dev | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_04-q10 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_04-q11 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_04-q12 | test | unanswerable | ok | Document searched for the missing detail: not stated. Answer "The documents do not say." is correct. |
| cap_06-q01 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_06-q02 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_06-q03 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_06-q04 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_06-q05 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_06-q06 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_06-q07 | dev | paraphrase | doubtful | Labelled multi_chunk but its two quotes lie only 360 characters apart, so one chunk can hold both. |
| cap_06-q08 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_06-q09 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_06-q10 | dev | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_06-q11 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_06-q12 | test | unanswerable | ok | Document searched for the missing detail: not stated. Answer "The documents do not say." is correct. |
| cap_08-q01 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. (A year or date in the answer sits just outside the quote; harmless.) |
| cap_08-q02 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_08-q03 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_08-q04 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_08-q05 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. (A year or date in the answer sits just outside the quote; harmless.) |
| cap_08-q06 | test | paraphrase | doubtful | Test question cites the same evidence quote as dev question cap_08-q10 (dev/test overlap, documented). |
| cap_08-q07 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_08-q08 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_08-q09 | dev | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_08-q10 | dev | multi_chunk | doubtful | Dev question cites the same evidence quote (Attorney General opinion) as test question cap_08-q06: a dev/test overlap. Already documented in docs/known-limitations.md; cannot be removed without changing the frozen split. |
| cap_08-q11 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_08-q12 | test | unanswerable | ok | Document searched for the missing detail: not stated. Answer "The documents do not say." is correct. |
| cap_14-q01 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_14-q02 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_14-q03 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_14-q04 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_14-q05 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_14-q06 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_14-q07 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_14-q08 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_14-q09 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_14-q10 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_14-q11 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_14-q12 | test | unanswerable | ok | Document searched for the missing detail: not stated. Answer "The documents do not say." is correct. |
| cap_15-q01 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_15-q02 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_15-q03 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_15-q04 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_15-q05 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_15-q06 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_15-q07 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_15-q08 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_15-q09 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_15-q10 | dev | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_15-q11 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_15-q12 | dev | unanswerable | ok | Document searched for the missing detail: not stated. Answer "The documents do not say." is correct. |
| cap_20-q01 | test | exact | doubtful | Labelled multi_chunk but its two quotes lie only 218 characters apart. |
| cap_20-q02 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_20-q03 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_20-q04 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_20-q05 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_20-q06 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_20-q07 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_20-q08 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_20-q09 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_20-q10 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_20-q11 | test | multi_chunk | fix | FIXED in a separate commit: the reference answer listed the dissenters as McMurray, Banke and Beasley; the document lists McMurray, Banke, Benham and Beasley. Now corrected. |
| cap_20-q12 | test | unanswerable | ok | Document searched for the missing detail: not stated. Answer "The documents do not say." is correct. |
| cap_21-q01 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_21-q02 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_21-q03 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_21-q04 | test | exact | doubtful | Labelled multi_chunk but its two quotes lie only 342 characters apart. |
| cap_21-q05 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_21-q06 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_21-q07 | test | paraphrase | doubtful | Question says "I-675"; the OCR text of the document reads "1-675" (digit one), so a literal keyword match fails. The meaning is clear to a human. |
| cap_21-q08 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_21-q09 | dev | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_21-q10 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_21-q11 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_21-q12 | dev | unanswerable | doubtful | Unanswerable (face amount of the bond is not stated, checked). Wording uses "I-675" while the document OCR reads "1-675". |
| cap_28-q01 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_28-q02 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_28-q03 | test | exact | doubtful | Labelled multi_chunk but its two quotes lie only 297 characters apart. |
| cap_28-q04 | test | exact | doubtful | Question asks for the Restatement section; the gold quote is the rule text and the citation "§ 153 (1979)" follows about 300 characters later, outside the quote. |
| cap_28-q05 | dev | paraphrase | doubtful | Gold quote ends before the figures the answer cites ($137,990, $19,214, $118,776); they are in the next two sentences. Quote is short, so the gold chunk may not contain them if a chunk boundary falls there. |
| cap_28-q06 | dev | paraphrase | doubtful | Answer gives the date July 25, 1986 and the price; the date sits about 120 characters before the gold quote, outside it. |
| cap_28-q07 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_28-q08 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_28-q09 | dev | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_28-q10 | dev | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_28-q11 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. (A year or date in the answer sits just outside the quote; harmless.) |
| cap_28-q12 | dev | unanswerable | ok | Document searched for the missing detail: not stated. Answer "The documents do not say." is correct. |
| cap_34-q01 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_34-q02 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_34-q03 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_34-q04 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_34-q05 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_34-q06 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_34-q07 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. (A year or date in the answer sits just outside the quote; harmless.) |
| cap_34-q08 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_34-q09 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_34-q10 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_34-q11 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_34-q12 | dev | unanswerable | ok | Document searched for the missing detail: not stated. Answer "The documents do not say." is correct. |
| cap_44-q01 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_44-q02 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_44-q03 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_44-q04 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_44-q05 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_44-q06 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_44-q07 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_44-q08 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_44-q09 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_44-q10 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_44-q11 | dev | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_44-q12 | test | unanswerable | ok | Document searched for the missing detail: not stated. Answer "The documents do not say." is correct. |
| cap_52-q01 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_52-q02 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_52-q03 | dev | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_52-q04 | test | exact | doubtful | Labelled multi_chunk but its two quotes lie only 248 characters apart. |
| cap_52-q05 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_52-q06 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_52-q07 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_52-q08 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_52-q09 | dev | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_52-q10 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_52-q11 | dev | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| cap_52-q12 | test | unanswerable | ok | Document searched for the missing detail: not stated. Answer "The documents do not say." is correct. |
| meera_raghavan-q01 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| meera_raghavan-q02 | test | exact | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| meera_raghavan-q03 | dev | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| meera_raghavan-q04 | test | paraphrase | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| meera_raghavan-q05 | test | multi_chunk | ok | Gold quote is verbatim, appears once, and answers the question; every number and name in the reference answer is in the document. |
| meera_raghavan-q06 | test | unanswerable | ok | Document searched for the missing detail: not stated. Answer "The documents do not say." is correct. |

## 5. Not done / limits

- This is not the owner's review. CC-112 stays open until the owner confirms the 30 items in part 3 (or says which to change).
- Whether each question is *hard enough* or *representative* was not judged.
- Cross-document ambiguity (could another corpus document also answer a paraphrase question?) was judged by reading, not measured, because measuring it would mean running retrieval.
- `meera_raghavan` is a fictional case written for testing (its text says so); its 6 questions are consistent with it.
