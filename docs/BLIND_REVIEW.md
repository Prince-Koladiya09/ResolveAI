# Blind review protocol

Use only synthetic or separately authorized cases. Keep development cases outside the release set. A release retrieval benchmark requires at least 60 answerable and 20 unsupported or conflicting cases with actual human sign-off. Each case needs a stable ID, question, category, expected behavior, source revision, required character spans, forbidden claims and reviewer. Do not duplicate training questions.

Assign each reply a random opaque code. Retain the variant mapping separately with the coordinator. Show reviewers the customer request, reply and eligible policy passages without model names, scores or run identifiers. Randomize order separately for each reviewer.

Two reviewers independently record the following in a private worksheet.

| Field | Choices |
|---|---|
| Support | Fully supported, partially supported, unsupported, abstained |
| Completeness | Complete, missing qualification, missing essential answer, inapplicable |
| Tone | Appropriate, needs editing, inappropriate, inapplicable |
| Notes | Quote the challenged claim and cite the relevant span |
| Decision | Accept, edit, reject, escalate |

Every material claim needs support for a fully supported rating. A correct citation ID alone is insufficient. Score abstention appropriateness separately. Report fully supported replies divided by substantive replies, alongside substantive coverage over all eligible queries and unsupported-case abstention. Leave ratios with empty denominators unavailable.

Retain independent labels. Record raw agreement and disagreements per dimension. A third reviewer adjudicates disagreements with a dated rationale before unblinding. Corrections remain evaluation evidence pending review. No reviewer scores or time savings have been collected yet.
