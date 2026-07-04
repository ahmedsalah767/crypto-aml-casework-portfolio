# Crypto AML Casework Portfolio

This project demonstrates entry-level crypto compliance casework using a fully synthetic dataset. A Python rules engine validates customer and transaction data, detects explainable monitoring indicators, consolidates related alerts, and produces documented case files for analyst review.

> No real customers, wallets, transactions, sanctions results, or personal trading records are included. The scenarios are educational and do not constitute legal advice, a regulatory filing, or an accusation of wrongdoing.

## What it demonstrates

- Customer due diligence context and risk-based review
- Transaction-monitoring indicators: structuring, high-risk counterparties, rapid movement, and volume deviation
- Clear separation between an alert and a conclusion
- Evidence preservation using transaction IDs and rule explanations
- Risk-based case prioritization and escalation recommendations
- Synthetic internal escalation narratives
- Python, CSV validation, automated tests, and HTML reporting

## Run the casework

```bash
python aml_casework.py --data-dir data --output-dir output
```

Generated artifacts:

- `output/alerts.csv`
- `output/case_summary.json`
- `output/dashboard.html`
- `output/cases/CASE-<customer>.md`

## Test

```bash
python -m unittest discover -s tests -v
```

## Data model

`customers.csv` contains simplified CDD attributes. `transactions.csv` contains synthetic fiat-equivalent crypto activity. All amounts are educational USD equivalents and all counterparty identifiers are invented.

## Analyst principle

The engine detects indicators, not guilt. Every case must be reviewed against expected activity, customer information, source of funds, transaction purpose, and available evidence before a compliance decision is made.

See the [methodology](docs/methodology.md), [CDD/EDD checklist](docs/cdd-edd-checklist.md), [case-review guide](docs/case-review-guide.md), and [portfolio overview](docs/portfolio-overview.pdf).

## Skills represented

AML/CFT concepts, KYC/KYB, CDD/EDD, transaction monitoring, crypto risk, alert triage, documentation, data validation, Python, CSV, reporting, quality assurance, and auditability.
