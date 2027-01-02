# AHP-Based HNDL Risk Score Calculator

A standalone Tkinter desktop application implementing a reproducible,
semi-quantitative risk-prioritisation model for Harvest-Now Decrypt-Later
(HNDL) confidentiality risk in hypothetical cloud-based Electronic Health
Record (EHR) configurations.

## Research context

- **Research project:** *A Computational Model for Evaluating Harvest-Now Decrypt-Later (HNDL) Risk in Cloud-based EHR Systems Using AHP-Weighted Risk Scoring*
- **Researcher:** Nkeiruka Whenu
- **Module:** COM00151M
- **Supervisor:** Piyush Dhawankar
- **Institution:** University of York, MSc Computer Science with Cyber Security Independent Research Project

HNDL describes an adversary harvesting encrypted data now and decrypting it
later when a cryptographically relevant quantum computer (CRQC) becomes
available. This application assesses three retained dimensions:

1. **Cryptographic exposure (CE)** - reliance on RSA/ECC-based key establishment.
2. **Migration readiness (MR)** - organisational PQC migration planning stage, a proxy for migration planning readiness.
3. **Data longevity (DL)** - required confidentiality lifetime of the records.

Each dimension is scored on an anchored ordinal scale from 1 to 4, with a
higher score always indicating greater HNDL risk. No additional dimensions are
included in the composite score.

Scoring anchors (as implemented):

| Score | CE (RSA/ECC-dependent share) | MR (migration planning stage) | DL (required confidentiality lifetime) |
|---:|---|---|---|
| 1 | CE <= 25% | Approved roadmap with dated milestones and assigned owners, and pilots or testing under way | DL <= 10 years |
| 2 | 25% < CE <= 50% | Approved roadmap with dated milestones and assigned owners, but no pilots or testing yet | 10 < DL <= 20 years |
| 3 | 50% < CE <= 75% | Informal or draft plans only, without dated milestones or assigned owners | 20 < DL <= 30 years |
| 4 | CE > 75% | No documented migration plan | DL > 30 years, or indefinite |

Judgement labels ("CE vs MR", "DL vs CE", "DL vs MR") give a_ij: the comparison
of the row dimension over the column dimension.

This is an academic research artefact, not a commercial cybersecurity product
or a validated real-world risk assessment instrument.

## Intended use and limitations

The composite score R is a relative prioritisation index for comparing
configurations, not an absolute measure of risk or a probability; it is
semi-quantitative.
It is **not** a probability of attack or breach, **not** a prediction of when a
CRQC will become available, and **not** an absolute measure of real-world risk.
The configurations supplied with the application are hypothetical
demonstrations. The full set of limitations is documented below and in the
application's Methodology / About view.

## Features

- Anchored scoring for CE, MR and DL, including an indefinite DL option.
- Editable, user-named hypothetical configurations (four included by default: A
  and B are extreme-case sanity checks, where A dominates B; C and D are
  trade-off cases where neither dominates, so their order depends on the
  weights).
- AHP pairwise comparisons on Saaty's scale with enforced reciprocity.
- Priority weights from the normalised principal eigenvector (power iteration).
- Maximum eigenvalue, Consistency Index (CI), Random Consistency Index (RI)
  and Consistency Ratio (CR) with a CR <= 0.10 acceptance check.
- Weighted composite score R with per-dimension contributions.
- Side-by-side configuration comparison with score difference and ranking.
- Deterministic OAT judgement perturbation (each pairwise judgement moved one
  Saaty step; weights, CR, scores, ranking and tipping points reported).
- Deterministic one-at-a-time (OAT) score perturbation: each dimension score of
  each configuration is moved by one level, one at a time, with all other
  scores and the weights held constant (only feasible changes within 1-4);
  every perturbation re-ranks all configurations
  and reports the baseline ranking, new ranking, margin (smallest gap between
  adjacent ranks; D - C = 0.429 at baseline) and whether the ranking changed (tipping point).
- Judgement sweep: each judgement is set in turn to all 17 Saaty values
  (1/9 ... 9) with the other two held at baseline. The Sensitivity page shows a
  three-row summary (range where the ranking holds, first reversal in each
  direction with its CR, and whether any reversal has CR <= 0.10); the export
  contains the full 51-row sweep. Because only one judgement varies at a time,
  CR rises as it moves from baseline; this is not a test of every consistent
  matrix.
- All analyses are one-at-a-time; no joint changes are tested.
- Tie rule: composites within TIE_TOLERANCE (1e-9) are treated as equal and
  shown as tied ("A = B"). A tipping point is only a strict reversal of a
  pair that was strictly ordered at baseline; moving between tied and ordered
  is not a tipping point.
- Export results (Results page): a UTF-8 CSV or plain-text report with
  timestamp, app version, matrix, weights, lambda_max, CI, RI, CR,
  configuration inputs, scores, contributions, composite, rank, both
  sensitivity tables and the limitation notice. Export is refused, naming the
  problem, if any input is invalid or incomplete.
- Version (APP_VERSION in app/__init__.py) and the short git hash (when
  available) are shown on the Methodology / About page and written into
  exports.
- Input validation with user-friendly error messages and completeness status.

## Command-line interface

`main.py` opens the GUI when run with no arguments. With a subcommand it runs
the command-line interface instead (no display or Tk needed). Both use the same
analysis pipeline (`app/pipeline.py`), so results are identical.

```bash
python3 main.py analyse                                   # weights, CR, ranking (built-in defaults)
python3 main.py analyse --config-file configs/example.json
python3 main.py sensitivity --config-file my.json         # perturbations, tipping points, sweep summary
python3 main.py export --config-file my.json -o out.csv   # CSV; use out.txt or --format txt for text
python3 main.py interactive                               # prompt-driven menu
python3 main.py version
```

A configuration file is JSON. `judgements` is optional (unlisted judgements keep
their defaults) and takes Saaty values such as `3` or `"1/3"`. `mr` is the
stage 1-4 and `dl` is years or `"indefinite"`:

```json
{
  "judgements": {"CE vs MR": 3},
  "configurations": [
    {"name": "Configuration A: Example", "ce": 85, "mr": 4, "dl": "indefinite"}
  ]
}
```

`configs/example.json` holds the four default configurations and judgements.
Invalid or incomplete input is reported on standard error, naming each problem,
and the command exits with status 2. Nothing is exported in that case.

## Methodology overview

The three dimensions are ordered CE, MR, DL. The initial researcher-derived
pairwise comparison matrix is:

| | CE | MR | DL |
|---|---:|---:|---:|
| CE | 1 | 2 | 1/2 |
| MR | 1/2 | 1 | 1/4 |
| DL | 2 | 4 | 1 |

These judgements mean CE is twice as influential as MR, DL is twice as
influential as CE, and DL is four times as influential as MR. They are
literature-informed researcher judgements, not universal or empirically
established weights.

Using the normalised principal eigenvector method, the expected results are:

| Measure | Expected result |
|---|---:|
| CE weight | 0.2857 |
| MR weight | 0.1429 |
| DL weight | 0.5714 |
| Lambda max | 3.000 |
| CI | 0.000 |
| RI | 0.58 |
| CR | 0.000 |

The composite score is `R = w_CE * s_CE + w_MR * s_MR + w_DL * s_DL`. Because
the weights sum to one and each score lies in 1-4, R also lies in 1-4. There
are no validated low/moderate/high risk bands.

## Requirements

- Python 3.9 or newer.
- Tkinter with ttk. On Ubuntu/Debian this is the `python3-tk` system package;
  on Windows it ships with the official Python installer ("tcl/tk and IDLE").
- No third-party Python packages: `requirements.txt` is intentionally
  comment-only. It cannot install tkinter; tkinter must exist in the Python
  installation that creates the virtual environment.

## Installation and reproduction

### Ubuntu / Debian

Automatic setup (installs system packages, creates `.venv`, verifies tkinter
and runs the tests):

```bash
bash scripts/setup-ubuntu.sh
```

Manual setup:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-tk git

git clone <repository-url>
cd AHP-Based-HNDL-Risk-Score-Calculator

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

python main.py
```

### Windows (PowerShell)

Automatic setup:

```powershell
.\scripts\setup-windows.ps1
```

Manual setup:

```powershell
git clone <repository-url>
cd AHP-Based-HNDL-Risk-Score-Calculator

py -m venv .venv
.venv\Scripts\Activate.ps1

pip install -r requirements.txt

py main.py
```

If `py` is unavailable, use `python` in its place.

## Running the tests

```bash
python -m unittest discover -s tests -v
```

The suite covers CE/MR/DL scoring boundaries, AHP eigenvector/consistency
behaviour, invalid-matrix detection, composite score bounds, and OAT scoring
and weight sensitivity constraints.

## Project structure

```text
AHP-Based-HNDL-Risk-Score-Calculator/
├── main.py                 # Entry point: python main.py
├── README.md
├── requirements.txt        # Comment-only; no third-party dependencies
├── .gitignore
├── app/
│   ├── __init__.py
│   ├── models.py           # Scoring anchors, AHP constants, data models
│   ├── scoring.py          # CE/MR/DL scoring and weighted composite score
│   ├── ahp.py              # Pairwise matrix, eigenvector, CI/RI/CR
│   ├── validation.py       # User-facing input parsing and checks
│   ├── sensitivity.py      # OAT judgement and scoring sensitivity analysis
│   ├── export.py           # CSV / text report builders (no Tk)
│   ├── pipeline.py         # Shared analysis pipeline for GUI and CLI (no Tk)
│   ├── cli.py              # Command-line interface (no Tk)
│   ├── theme.py            # Colour palette and fonts
│   ├── widgets.py          # Scrollable frame, tooltips, table hover text
│   └── gui.py              # Tkinter/ttk interface and presentation
├── configs/
│   └── example.json        # Example CLI input (default configurations)
├── tests/
│   └── test_*.py           # Unit tests (python3 -m unittest discover -s tests)
├── docs/
│   └── methodology.md      # Method summary and limitations
└── scripts/
    ├── setup-ubuntu.sh     # Ubuntu venv + tkinter check + tests
    └── setup-windows.ps1   # Windows venv + tkinter check + tests
```

## Limitations

- The model is semi-quantitative.
- The three dimensions are a selected subset of wider HNDL risk factors.
- The scoring anchors are researcher-derived and literature-informed.
- The AHP pairwise comparisons are researcher judgements, not expert-elicited
  universal weights.
- AHP consistency measures internal coherence, not objective validity.
- The additive weighted-sum model assumes dimensions contribute independently.
- Migration readiness is a proxy for migration planning readiness, not a direct
  measure of migration time.
- Hypothetical configurations do not establish real-world validity.
- The model assesses HNDL confidentiality risk, not integrity or availability.
- The score does not predict when a CRQC will become available.
- Sensitivity analysis shows dependence on assumptions; it does not validate
  the model.

## Academic context and attribution

This repository contains the computational artefact for an MSc Computer
Science with Cyber Security Independent Research Project at the University of
York. No external validation or citations are claimed here.
