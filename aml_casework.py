from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Customer:
    customer_id: str
    customer_type: str
    country: str
    pep: bool
    account_status: str
    expected_monthly_volume: float
    source_of_funds_verified: bool
    risk_rating: str


@dataclass(frozen=True)
class Transaction:
    transaction_id: str
    customer_id: str
    timestamp: datetime
    direction: str
    amount_usd: float
    asset: str
    counterparty_id: str
    counterparty_risk: str
    channel: str
    country: str
    device_id: str


@dataclass(frozen=True)
class Alert:
    customer_id: str
    rule_id: str
    rule_name: str
    score: int
    transaction_ids: tuple[str, ...]
    evidence: str


def _bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized not in {"true", "false"}:
        raise ValueError(f"Expected true or false, received {value!r}")
    return normalized == "true"


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def load_customers(path: Path) -> dict[str, Customer]:
    customers: dict[str, Customer] = {}
    for row_number, row in enumerate(_rows(path), 2):
        try:
            customer = Customer(
                customer_id=row["customer_id"], customer_type=row["customer_type"], country=row["country"],
                pep=_bool(row["pep"]), account_status=row["account_status"],
                expected_monthly_volume=float(row["expected_monthly_volume"]),
                source_of_funds_verified=_bool(row["source_of_funds_verified"]), risk_rating=row["risk_rating"],
            )
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Invalid customer row {row_number}: {exc}") from exc
        if customer.customer_id in customers:
            raise ValueError(f"Duplicate customer ID: {customer.customer_id}")
        customers[customer.customer_id] = customer
    return customers


def load_transactions(path: Path, customers: dict[str, Customer]) -> list[Transaction]:
    transactions: list[Transaction] = []
    seen: set[str] = set()
    for row_number, row in enumerate(_rows(path), 2):
        try:
            transaction = Transaction(
                transaction_id=row["transaction_id"], customer_id=row["customer_id"],
                timestamp=datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00")),
                direction=row["direction"].lower(), amount_usd=float(row["amount_usd"]), asset=row["asset"],
                counterparty_id=row["counterparty_id"], counterparty_risk=row["counterparty_risk"].lower(),
                channel=row["channel"], country=row["country"], device_id=row["device_id"],
            )
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Invalid transaction row {row_number}: {exc}") from exc
        if transaction.transaction_id in seen:
            raise ValueError(f"Duplicate transaction ID: {transaction.transaction_id}")
        if transaction.customer_id not in customers:
            raise ValueError(f"Unknown customer {transaction.customer_id} on row {row_number}")
        if transaction.direction not in {"incoming", "outgoing"} or transaction.amount_usd <= 0:
            raise ValueError(f"Invalid transaction values on row {row_number}")
        seen.add(transaction.transaction_id)
        transactions.append(transaction)
    return sorted(transactions, key=lambda item: item.timestamp)


def detect_high_risk_counterparties(transactions: list[Transaction]) -> list[Alert]:
    return [
        Alert(tx.customer_id, "TM-001", "High-risk counterparty", 45, (tx.transaction_id,),
              f"Transaction {tx.transaction_id} involved counterparty {tx.counterparty_id}, marked high risk in the synthetic dataset.")
        for tx in transactions if tx.counterparty_risk == "high"
    ]


def detect_structuring(transactions: list[Transaction]) -> list[Alert]:
    alerts: list[Alert] = []
    grouped: dict[str, list[Transaction]] = defaultdict(list)
    for tx in transactions:
        if tx.direction == "outgoing" and 8000 <= tx.amount_usd < 10000:
            grouped[tx.customer_id].append(tx)
    for customer_id, candidates in grouped.items():
        for index, start in enumerate(candidates):
            window = [tx for tx in candidates[index:] if tx.timestamp - start.timestamp <= timedelta(hours=24)]
            if len(window) >= 3:
                ids = tuple(tx.transaction_id for tx in window)
                total = sum(tx.amount_usd for tx in window)
                alerts.append(Alert(customer_id, "TM-002", "Potential structuring pattern", 40, ids,
                                    f"{len(window)} outgoing transactions between USD 8,000 and 9,999 occurred within 24 hours; total USD {total:,.2f}."))
                break
    return alerts


def detect_rapid_movement(transactions: list[Transaction]) -> list[Alert]:
    alerts: list[Alert] = []
    grouped: dict[str, list[Transaction]] = defaultdict(list)
    for tx in transactions:
        grouped[tx.customer_id].append(tx)
    for customer_id, customer_transactions in grouped.items():
        incoming = [tx for tx in customer_transactions if tx.direction == "incoming"]
        outgoing = [tx for tx in customer_transactions if tx.direction == "outgoing"]
        for credit in incoming:
            matches = [debit for debit in outgoing if timedelta(0) <= debit.timestamp - credit.timestamp <= timedelta(hours=2)
                       and debit.amount_usd >= credit.amount_usd * 0.8]
            if matches:
                debit = matches[0]
                alerts.append(Alert(customer_id, "TM-003", "Rapid movement of funds", 35,
                                    (credit.transaction_id, debit.transaction_id),
                                    f"USD {credit.amount_usd:,.2f} arrived and USD {debit.amount_usd:,.2f} left within two hours."))
                break
    return alerts


def detect_volume_deviation(customers: dict[str, Customer], transactions: list[Transaction]) -> list[Alert]:
    totals: dict[str, float] = defaultdict(float)
    ids: dict[str, list[str]] = defaultdict(list)
    for tx in transactions:
        totals[tx.customer_id] += tx.amount_usd
        ids[tx.customer_id].append(tx.transaction_id)
    alerts: list[Alert] = []
    for customer_id, total in totals.items():
        expected = customers[customer_id].expected_monthly_volume
        if expected > 0 and total >= expected * 3:
            alerts.append(Alert(customer_id, "TM-004", "Expected-volume deviation", 25, tuple(ids[customer_id]),
                                f"Observed gross activity of USD {total:,.2f} is {total / expected:.1f}x the stated expected monthly volume."))
    return alerts


def detect_alerts(customers: dict[str, Customer], transactions: list[Transaction]) -> list[Alert]:
    alerts = []
    alerts.extend(detect_high_risk_counterparties(transactions))
    alerts.extend(detect_structuring(transactions))
    alerts.extend(detect_rapid_movement(transactions))
    alerts.extend(detect_volume_deviation(customers, transactions))
    return sorted(alerts, key=lambda item: (item.customer_id, item.rule_id))


def consolidate_cases(customers: dict[str, Customer], alerts: list[Alert]) -> list[dict]:
    grouped: dict[str, list[Alert]] = defaultdict(list)
    for alert in alerts:
        grouped[alert.customer_id].append(alert)
    cases: list[dict] = []
    for customer_id, customer_alerts in sorted(grouped.items()):
        customer = customers[customer_id]
        score = sum(alert.score for alert in customer_alerts)
        if customer.risk_rating.lower() == "high":
            score += 10
        if customer.pep:
            score += 5
        if not customer.source_of_funds_verified:
            score += 10
        score = min(score, 100)
        priority = "High" if score >= 70 else "Medium" if score >= 40 else "Low"
        recommendation = "Escalate for enhanced due diligence and senior review" if priority == "High" else "Complete analyst review and obtain supporting context"
        cases.append({
            "case_id": f"CASE-{customer_id}",
            "customer": asdict(customer),
            "score": score,
            "priority": priority,
            "recommendation": recommendation,
            "alerts": [asdict(alert) for alert in customer_alerts],
        })
    return sorted(cases, key=lambda item: item["score"], reverse=True)


def write_alerts(path: Path, alerts: list[Alert]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["customer_id", "rule_id", "rule_name", "score", "transaction_ids", "evidence"])
        for alert in alerts:
            writer.writerow([alert.customer_id, alert.rule_id, alert.rule_name, alert.score, ";".join(alert.transaction_ids), alert.evidence])


def render_case(case: dict) -> str:
    customer = case["customer"]
    lines = [
        f"# {case['case_id']} - Synthetic Internal Review",
        "",
        "> Educational scenario. This is not a SAR/STR, regulatory filing, or allegation of wrongdoing.",
        "",
        "## Customer context",
        "",
        f"- Customer type: {customer['customer_type']}",
        f"- Country: {customer['country']}",
        f"- CDD risk rating: {customer['risk_rating']}",
        f"- PEP flag: {customer['pep']}",
        f"- Source of funds verified: {customer['source_of_funds_verified']}",
        f"- Expected monthly volume: USD {customer['expected_monthly_volume']:,.2f}",
        "",
        "## Alert evidence",
        "",
    ]
    for alert in case["alerts"]:
        lines.extend([f"### {alert['rule_id']} - {alert['rule_name']}", "", alert["evidence"], "",
                      f"Transactions: {', '.join(alert['transaction_ids'])}", ""])
    lines.extend([
        "## Preliminary assessment",
        "",
        f"Priority: **{case['priority']}** (score {case['score']}/100). {case['recommendation']}.",
        "",
        "The indicators require contextual review. They do not independently establish suspicious or illegal activity.",
        "",
        "## Information to request",
        "",
        "- Purpose and economic rationale for the transactions",
        "- Current source-of-funds and source-of-wealth evidence where applicable",
        "- Relationship with the identified counterparties",
        "- Explanation for activity that differs from the expected profile",
        "",
        "## Synthetic escalation narrative",
        "",
        f"Automated monitoring generated {len(case['alerts'])} explainable indicator(s) for {customer['customer_id']}. "
        "The review should preserve the listed transaction evidence, compare the activity with the customer profile, and document whether the activity is reasonably explained or requires escalation under the organization's procedures.",
        "",
    ])
    return "\n".join(lines)


def render_dashboard(path: Path, cases: list[dict], transaction_count: int) -> None:
    high = sum(case["priority"] == "High" for case in cases)
    rows = "".join(
        f"<tr><td>{escape(case['case_id'])}</td><td>{escape(case['customer']['customer_id'])}</td><td>{case['score']}</td>"
        f"<td><b>{escape(case['priority'])}</b></td><td>{len(case['alerts'])}</td><td>{escape(case['recommendation'])}</td></tr>"
        for case in cases
    ) or "<tr><td colspan='6'>No cases generated</td></tr>"
    html = f"""<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Crypto AML Casework</title>
<style>body{{font-family:Arial;background:#f4f6f8;color:#17202a;margin:0}}main{{max-width:1100px;margin:32px auto;padding:0 20px}}.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}}.card,section{{background:white;border:1px solid #dce3ea;border-radius:10px;padding:16px}}.card span{{display:block;color:#68758a}}.card strong{{font-size:26px}}section{{margin-top:18px}}table{{width:100%;border-collapse:collapse}}th,td{{padding:10px;text-align:left;border-bottom:1px solid #e9edf2;font-size:13px}}.notice{{color:#68758a}}</style></head>
<body><main><h1>Crypto AML Casework Dashboard</h1><p class='notice'>Synthetic educational data only. Alerts are not conclusions.</p><div class='grid'><div class='card'><span>Transactions reviewed</span><strong>{transaction_count}</strong></div><div class='card'><span>Cases generated</span><strong>{len(cases)}</strong></div><div class='card'><span>High-priority cases</span><strong>{high}</strong></div></div>
<section><h2>Case queue</h2><table><thead><tr><th>Case</th><th>Customer</th><th>Score</th><th>Priority</th><th>Alerts</th><th>Recommendation</th></tr></thead><tbody>{rows}</tbody></table></section></main></body></html>"""
    path.write_text(html, encoding="utf-8")


def execute(data_dir: Path, output_dir: Path) -> dict:
    customers = load_customers(data_dir / "customers.csv")
    transactions = load_transactions(data_dir / "transactions.csv", customers)
    alerts = detect_alerts(customers, transactions)
    cases = consolidate_cases(customers, alerts)
    cases_dir = output_dir / "cases"
    cases_dir.mkdir(parents=True, exist_ok=True)
    write_alerts(output_dir / "alerts.csv", alerts)
    for case in cases:
        (cases_dir / f"{case['case_id']}.md").write_text(render_case(case), encoding="utf-8")
    summary = {
        "synthetic": True,
        "customer_count": len(customers),
        "transaction_count": len(transactions),
        "alert_count": len(alerts),
        "case_count": len(cases),
        "high_priority_cases": sum(case["priority"] == "High" for case in cases),
        "cases": cases,
    }
    (output_dir / "case_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    render_dashboard(output_dir / "dashboard.html", cases, len(transactions))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze synthetic crypto transactions for explainable AML indicators.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    args = parser.parse_args()
    summary = execute(args.data_dir, args.output_dir)
    print(json.dumps({key: summary[key] for key in ("customer_count", "transaction_count", "alert_count", "case_count", "high_priority_cases")}, indent=2))


if __name__ == "__main__":
    main()
