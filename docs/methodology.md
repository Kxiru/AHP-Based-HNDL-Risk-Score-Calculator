# Methodology

This document summarises the semi-quantitative HNDL risk-prioritisation model
implemented by the AHP-Based HNDL Risk Score Calculator.

## Purpose and scope

The model assesses Harvest-Now Decrypt-Later (HNDL) confidentiality risk for
hypothetical cloud-based Electronic Health Record (EHR) configurations. It is a
comparative prioritisation tool, not a predictive or probabilistic instrument.

The application uses exactly three retained dimensions:

1. **Cryptographic Exposure (CE)**
2. **Migration Readiness (MR)**
3. **Data Longevity (DL)**

No additional dimensions are included in the composite score.

## Scoring anchors

All dimensions use an anchored ordinal scale from 1 to 4. Higher scores always
indicate greater HNDL risk.

### Cryptographic Exposure (CE)

CE is the extent to which in-scope EHR data relies on cryptographic mechanisms
vulnerable to future quantum attacks. The input is the percentage of in-scope
data whose confidentiality depends on RSA- or ECC-based key establishment or
key management. Data protected by PQC or hybrid key establishment (e.g.
ML-KEM) is counted as protected for this model.

| Score | Share of in-scope data dependent on RSA/ECC key establishment |
|---:|---|
| 1 | Up to and including 25% |
| 2 | More than 25%, up to and including 50% |
| 3 | More than 50%, up to and including 75% |
| 4 | More than 75% |

CE concerns the cryptographic mechanisms protecting the data, not the
organisation's ability to migrate those mechanisms.

### Migration Readiness (MR)

MR is the organisation's ability to plan and execute the transition from
vulnerable cryptographic dependencies to quantum-safe alternatives. It is
scored inversely: 1 is highest readiness / lowest risk and 4 is lowest
readiness / highest risk.

| Score | Migration planning stage |
|---:|---|
| 1 | Approved roadmap with dated milestones and assigned owners, and pilots or testing under way. |
| 2 | Approved roadmap with dated milestones and assigned owners, but no pilots or testing yet. |
| 3 | Informal or draft plans only, without dated milestones or assigned owners. |
| 4 | No documented migration plan. |

MR is a proxy for organisational readiness, not a direct measurement of
migration duration. It does not retrospectively protect ciphertext already
harvested under vulnerable cryptography.

### Data Longevity (DL)

DL is the required confidentiality lifetime of EHR information: the period for
which information must remain confidential to prevent unacceptable harm from
disclosure.

| Score | Required confidentiality lifetime |
|---:|---|
| 1 | Up to and including 10 years |
| 2 | More than 10, up to and including 20 years |
| 3 | More than 20, up to and including 30 years |
| 4 | More than 30 years, or indefinite |

Confidentiality lifetime is not necessarily the same as data retention period.
An indefinite requirement is assigned score 4.

## AHP weighting

Dimensions are ordered CE, MR, DL. The default pairwise comparison matrix is:

| | CE | MR | DL |
|---|---:|---:|---:|
| CE | 1 | 2 | 1/2 |
| MR | 1/2 | 1 | 1/4 |
| DL | 2 | 4 | 1 |

The default judgements are:

- CE is twice as influential as MR.
- DL is twice as influential as CE.
- DL is four times as influential as MR.

These are literature-informed researcher judgements, not universal or
empirically established weights.

The application uses Saaty's 1-9 scale and enforces a reciprocal matrix:
`a_ii = 1` and `a_ji = 1 / a_ij`.

### Principal eigenvector

Weights are derived by power iteration on the comparison matrix until the
normalised vector converges. The priority vector is normalised so that
`sum(w_i) = 1`.

The principal eigenvalue is estimated as:

`lambda_max = (1/n) * sum((A w)_i / w_i)`

For the default matrix the expected result is:

| Dimension | Weight |
|---|---:|
| CE | 0.2857 |
| MR | 0.1429 |
| DL | 0.5714 |

with `lambda_max = 3.000`.

## Consistency

Consistency is measured as:

`CI = (lambda_max - n) / (n - 1)`

`CR = CI / RI`

For `n = 3`, the application uses `RI = 0.58`. A matrix is reported as
consistent when `CR <= 0.10`. The default matrix is perfectly consistent
(`CI = 0.000`, `CR = 0.000`).

Consistency measures internal coherence of the pairwise judgements. It does not
establish that the judgements are objectively valid.

## Composite score

For each configuration the composite HNDL risk score is:

`R = w_CE * s_CE + w_MR * s_MR + w_DL * s_DL`

where `w_i` is the AHP-derived weight and `s_i` is the 1-4 dimension score.
Because weights sum to one and scores are in 1-4, `R` is in 1-4.

Higher values indicate greater HNDL prioritisation. The score is not a
probability, not a prediction of CRQC arrival, and not a validated
low/moderate/high risk category.

## Sensitivity analysis

The application performs deterministic one-at-a-time (OAT) sensitivity
analysis.

- **Judgement sensitivity (as in the research report):** each pairwise
  judgement (CE vs MR, DL vs CE, DL vs MR) is moved one Saaty step in each
  direction (for example 2 -> 1 and 2 -> 3), with its reciprocal following. The
  weights, CR, composite scores, ranking and score margin are recomputed. The
  ranking is robust if it is unchanged under all variants; any variant that
  reverses it is reported as a tipping point.
- **Scoring sensitivity:** each dimension score of one configuration is
  increased or decreased by 1 where the 1-4 bounds permit, while all other
  scores and the weights remain fixed. The composite of every configuration is
  then recomputed and reported as the baseline ranking, new ranking, margin
  and whether the ranking changed.
- **Margin (both sensitivity tables):** the smallest gap between any two
  adjacent ranks in the new ranking. Tied configurations share a rank, so the
  gap is measured between the lowest composite of one rank and the highest of
  the next; it is n/a with fewer than two distinct ranks. For the default
  configurations at baseline this is D - C = 0.429. A small margin means the
  ranking is close to changing.
- **Ranking labels:** rankings are shown with short labels (the token before the
  colon in the configuration name, for example "A > D = C > B"); names without
  a colon use their first 12 characters. Full names appear on hover.
- **Tie rule:** composites within TIE_TOLERANCE (1e-9) are equal and shown as
  tied ("A = B"). A tipping point is a strict reversal of a pair that was
  strictly ordered at baseline; a change between tied and ordered states is not
  a tipping point.
- **Default configurations:** A (CE 85%, MR 4, DL indefinite; scores 4,4,4) and
  B (CE 20%, MR 1, DL 15y; 1,1,2) are extreme-case sanity checks. C (CE 90%,
  MR 1, DL 15y; 4,1,2) and D (CE 30%, MR 4, DL 25y; 2,4,3) are non-dominated
  trade-offs. With default weights the composites are A 4.000, D 2.857,
  C 2.429, B 1.571; a single change (C's DL 2 -> 3, or D's DL 3 -> 2) reverses
  C and D.

The analysis reports baseline and perturbed scores, deltas, and whether the
relative ranking of configurations changes. Sensitivity analysis evaluates
dependence on assumptions; it does not validate the model.

## Export and version

Export results (Results page) writes a UTF-8 CSV or plain-text report with the
timestamp, app version (APP_VERSION plus short git hash when available), the
pairwise matrix, weights, lambda_max, CI, RI, CR, each configuration's raw
inputs, scores, contributions, composite and rank, both sensitivity tables, and
the limitation notice. Export is refused if any input is invalid or incomplete.
The version is also shown on the Methodology / About page.

## Limitations

- The model is semi-quantitative.
- The three dimensions are a selected subset of wider HNDL risk factors.
- Scoring anchors are researcher-derived and literature-informed.
- AHP pairwise comparisons are researcher judgements, not expert-elicited
  universal weights.
- AHP consistency does not establish validity.
- The additive weighted-sum model assumes dimensions contribute independently.
- Migration readiness is a proxy, not a direct migration-time measurement.
- Hypothetical configurations do not establish real-world validity.
- The model assesses HNDL confidentiality risk, not integrity or availability.
- The score does not predict when a CRQC will become available.
