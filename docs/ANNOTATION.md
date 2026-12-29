# English support annotation

Use the action requested in the latest customer message. For multiple requests, mark the primary action and record secondary tags separately for error analysis. Escalate ambiguous cases for a second review. Do not treat agent decisions or proposed corrections as verified ground truth.

| Intent | Include |
|---|---|
| billing | Disputed charge, invoice or payment method. A duplicate payment investigation is billing. |
| refund | Explicit return, refund status or refund eligibility, including an express request to return an item after a charge. |
| delivery | Transit status, delivery estimate or shipping address. |
| account | Password recovery and account management. |
| technical | A broken user flow, including registration failure. |
| other | In-domain needs outside those categories, including an agent handoff. |

Record unsupported requests separately from the intent label. Unknown language or insufficient context requires human review. Never infer sentiment from intent or escalation from negative tone. Use independent sentiment annotation and verify the 24-hour outcome window for escalation.

Keep conversation IDs, source template IDs and paraphrases in one split. Keep synthetic demo tickets and retrieval benchmark queries outside the training set. Store no direct customer identifiers. Review redaction before admitting a new source.
