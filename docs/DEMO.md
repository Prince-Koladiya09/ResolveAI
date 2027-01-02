# Three-minute local walkthrough

1. Start the stack with the README instructions. Run the doctor command in the worker to check local inference connectivity. A clean setup starts with extractive replies until the optional artifacts and model are installed.
2. Sign in with the synthetic agent account. Create a ticket titled “Duplicate card payment” with “My card was charged twice. Both charges are posted.” Claim the ticket. Inspect priority reasons and the unavailable escalation probability.
3. Request a draft. Check the mode, open Card payments and verify the current passage. Ask the viewer to compare the proposed reply against the policy. The model cannot decide or send a reply.
4. In a synthetic demonstration only, edit the reply to ask whether both entries have posted, confirm evidence, approve locally and refresh. Check the recorded actor and edited decision.
5. Open a second ticket asking for a lifetime guarantee. Show the lack of supporting policy. Record an escalation reason if the human operator chooses to escalate.
6. As administrator, open Evaluation and inspect the intent confusion matrix. Distinguish classifier accuracy, retrieval coverage, and human judgment of reply quality. No user study or human grounding score is available.

The [review screen](demo/review.png) and [source inspection](demo/evidence.png) show a synthetic ticket before approval.
