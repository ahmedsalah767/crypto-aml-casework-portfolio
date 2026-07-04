# Monitoring Methodology

## Purpose

This fictional exercise shows how explainable monitoring rules can create reviewable evidence. It deliberately avoids machine-learning claims and focuses on transparent logic that an analyst can challenge.

## Indicators

- **TM-001 High-risk counterparty:** a synthetic counterparty is marked high risk in the training dataset.
- **TM-002 Potential structuring:** three or more outgoing transactions between USD 8,000 and USD 9,999 occur within 24 hours.
- **TM-003 Rapid movement:** at least 80% of an incoming amount leaves within two hours.
- **TM-004 Volume deviation:** gross activity reaches at least three times the stated expected monthly volume.

Thresholds are scenario assumptions, not regulatory thresholds. A real institution would tune them using products, customer segments, regulatory obligations, historical alerts, false-positive analysis, and independent validation.

## Case scoring

Rule scores are combined and adjusted for limited customer-risk context. The score only prioritizes review; it does not determine whether activity is suspicious. PEP status is never treated as wrongdoing and does not create an alert by itself.

## Quality controls

- Customer and transaction identifiers must be unique.
- Transactions must reference a known customer.
- Amounts must be positive and directions valid.
- Every case preserves rule explanations and transaction IDs.
- Narratives state the limits of the automated decision.
