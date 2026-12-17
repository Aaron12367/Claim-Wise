CONTEXT HANDOFF — AI Claim Fighter (PBL project)

WHO I AM
Aaron, B.Tech CS & Data Science (SJEC Mangaluru). Final PBL eval: Dec 18. 
Today is Dec 17 — the day before eval.

PROJECT IN ONE SENTENCE
Checks whether a rejected insurance claim was actually lawful under IRDAI 
(Indian insurance regulator) rules, and tells the user whether to accept 
the rejection or appeal it — citing the real regulation text, not a guess.

TWO REPOS EXIST
1. Team repo (5-person group project) — full original design, built 
   manually, still early stage (RAG extraction working, rest not built).
2. Backup repo (solo, built via OpenCode + ChatGPT guidance) — further 
   along, currently the more likely actual submission. This handoff is 
   about the backup repo.

PIPELINE (full design — nothing has been scope-cut)
1. Claim intake (frontend)
2. FastAPI endpoint validates the request
3. Naive Bayes — fast first-pass classification
4. Decision Tree / XGBoost — risk/fraud score
5. LangGraph routing node — decides if RAG check is needed or can skip
6. RAG retrieval — searches real IRDAI regulation text for the relevant rule
7. LangGraph decision agent — combines ML score + RAG result into final verdict
8. RL feedback — human reviewer confirms/overturns, feeds back into routing
9. Response returned to frontend

OUTPUT (four possible verdicts, not three)
APPROVE / REJECT (rejection was lawful) / ESCALATE_FOR_APPEAL (rejection 
was not lawful, cites the clause) / INSUFFICIENT_INFO (not enough detail 
to judge — this is intentional, not a bug; forcing a verdict on vague 
input is worse than admitting uncertainty).

CRITICAL DATA DECISION (just resolved — do not revert this)
No public dataset anywhere labels real claims as approve/reject/escalate — 
confirmed this does not exist; every dataset with that exact label is 
explicitly synthetic. So:
- ML's real job is narrower than "predict the verdict": it predicts 
  FRAUD/RISK likelihood only, using Kaggle's real "auto-insurance-claims-data" 
  (buntyshah) — 1,000 real claims, genuine fraud_reported label, NOT synthetic.
- The actual approve/reject/escalate decision is made by the agent layer, 
  combining this risk score with the RAG-retrieved IRDAI clause — not by 
  a dataset-trained classifier alone.
- CONTRACTS.md input fields need to match this real dataset's actual 
  columns (months_as_customer, policy_annual_premium, incident_severity, 
  number_of_vehicles_involved, total_claim_amount, witnesses, 
  police_report_available) — NOT invented fields like network_status/
  claim_history that don't exist in any real dataset.
- RAG corpus is separately real and correct: IRDAI Master Circular on 
  Health Insurance Business (29 May 2024) + policyholder.gov.in — this 
  part was never the problem.

CURRENT STATUS (backup repo, as of this morning)
- FastAPI backend: reported built, verification/testing in progress today
- ML: needs retraining on the real dataset above (was on wrong 
  data/wrong fields until this morning)
- RAG: real IRDAI corpus, pipeline mostly built
- Frontend: working, redesigned twice — now has a deliberate "legal 
  case-file/dossier" visual identity (ink/paper/brass palette, custom 
  icons, rubber-stamp verdict treatment, 3D sun/moon day-night toggle) 
  instead of generic SaaS look
- Today's plan: finish backend/ML verification by ~2pm, then remaining polish

IMMEDIATE NEXT STEPS
1. Retrain ml/train.py on buntyshah/auto-insurance-claims-data (real, 
   not synthetic)
2. Update CONTRACTS.md and the Submit Claim form to match that dataset's 
   real field names
3. Verify backend end-to-end: submit a real test claim, confirm ML score 
   varies by input, confirm RAG returns a real clause (checkable against 
   the actual IRDAI PDF), confirm INSUFFICIENT_INFO triggers correctly 
   on vague input
4. Only after that works — remaining frontend polish

DO NOT
- Do not switch back to a synthetic or invented-field dataset
- Do not cut LangGraph/RL from this repo — that was a past miscommunication, 
  already corrected; full design stands
- Do not invent a fabricated IRDAI clause ID under any circumstance — if 
  retrieval confidence is low, return INSUFFICIENT_INFO instead 

what i want : 
 proper working of everything 
  main priority should be ml and rag agents 
  connect backend and frontend proeperly 
  only health insurance related we are doing 
  for evaluation i need judeges to be impressed explaination parts we can handle cleanly 
  i need is top class ui proper intro icons should never look like ai has done this site fully realistic feel like a human touch and add what is needed 
  when u change anyything make sure it doesnt break anything 
  continue the project from here 
  important:ask if any doubts   clarify then build 
  do not follow any spec or requirements just follow this 
  use all the skills avaliable while building agents etc
  for frontend refer 3d ui 