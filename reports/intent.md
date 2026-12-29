# Intent baseline

Run 4f3cbe5e-0520-49d7-961b-5b2ff9628566 used the [Bitext split](bitext.md) with 18,810 training and 4,031 validation examples. A CPU run took 16.39 seconds with one numerical thread on the local Windows host. The reserved test split was excluded. See [per-class support, confusion matrices and thresholds](intent-validation.json).

| Classifier | Mean grouped three-fold macro F1 | Validation macro F1 |
|---|---:|---:|
| MultinomialNB | 0.9912 | 0.9958 |
| LogisticRegression | 0.9919 | 0.9967 |
| LinearSVC | 0.9937 | 0.9964 |

Vocabulary and inverse document frequencies are fitted on each training fold. The search compares regularization strengths 0.25 and 1 and balanced versus unweighted classes where applicable. The highest validation macro F1 selected logistic regression. All exported classifier decisions matched the library predictions on validation. Model outputs use uncalibrated class scores with null confidence.

An initial threshold of zero admitted nearly every example and failed to defer several out-of-domain queries. The revised choice minimizes validation error among thresholds retaining at least 90% coverage, breaking ties toward coverage. A top-two gap of 1.93904 retained 94.99% with zero observed errors on accepted validation cases. Selection and reporting use the same validation set. These figures are optimistic given synthetic language and related templates.

On the separate 31-case demo probe the model alone misclassified the reference complaint. The application shows an explicit billing rule for duplicate-charge investigations and preserves the underlying prediction in its reasons. The rule is excluded from the table. All five unsupported questions were deferred, but so were many valid requests. An unauthorized login was predicted as other. The model requires agent oversight and wider independently annotated checkout, security and returns coverage before use on live cases.
