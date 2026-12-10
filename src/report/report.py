import csv
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote

from matplotlib.figure import Figure

from audit.audit_report import AuditReport
from bank.bank import Bank
from models.currency import Currency

EXPORT_DIR = Path(__file__).resolve().parents[2] / "exports"

CLIENT_FIELDS = ("id", "name", "last_name", "patronymic", "age", "status", "contacts", "account_numbers")


class ReportBuilder:
    def __init__(self, bank: Bank, export_dir=EXPORT_DIR):
        self.bank = bank
        self.export_dir = Path(export_dir)

    def client_report(self, client_id):
        client = self.bank.clients[client_id]
        return {
            "client": [{field: getattr(client, field) for field in CLIENT_FIELDS}],
            "balance_history": [record.to_dict() for record in self.bank.get_balance_history(client_id=client_id)],
        }

    def bank_report(self, currency=Currency.RUB, top_count=3):
        if not isinstance(top_count, int) or isinstance(top_count, bool) or top_count < 0:
            raise ValueError("top_count must be a non-negative integer")
        accounts = list(self.bank.accounts.values())
        currencies = [item for item in Currency if any(account.currency == item for account in accounts)]
        return {
            "totals": [{"currency": item.value,
                        "accounts": sum(1 for account in accounts if account.currency == item),
                        "total_balance": str(self.bank.calculate_total_balance(item))} for item in currencies],
            "accounts": [{"account_number": account.acc, "client_id": account.owner.id,
                          "type": type(account).__name__, "currency": account.currency.value,
                          "status": account.status.value, "balance": str(account.total_balance)}
                         for account in accounts],
            "transactions": self._transaction_statistics(),
            "top_clients": [{"client_id": client.id, "name": f"{client.name} {client.last_name}",
                             "currency": currency.value, "balance": str(balance)}
                            for client, balance in self.bank.calculate_clients_ranking(currency)[:top_count]],
        }

    def risk_report(self):
        audit = AuditReport(self.bank.audit_log)
        return {
            "suspicious_operations": [{
                "timestamp": entry.timestamp.isoformat(), "transaction_id": entry.transaction_id,
                "client_id": entry.client_id, "risk_level": entry.details["risk_level"].value,
                "blocked": entry.details["blocked"],
                "factors": [factor.value for factor in entry.details["factors"]],
            } for entry in audit.suspicious_operations()],
            "suspicious_actions": [{
                "timestamp": entry.timestamp.isoformat(), "event": entry.event, "client_id": entry.client_id,
            } for entry in audit.suspicious_actions()],
            "client_risk": [{
                "client_id": profile["client_id"], "operations": profile["operations"],
                "risk_level": profile["risk_level"].value, "blocked": profile["blocked"],
                "suspicious_actions": profile["suspicious_actions"],
                "factors": {factor.value: count for factor, count in profile["factors"].items()},
            } for profile in map(audit.client_risk_profile, self.bank.clients)],
            "errors": [{"error_type": error_type, "count": count}
                       for error_type, count in audit.error_statistics()["by_type"].items()],
        }

    def _transaction_statistics(self):
        groups = {}
        for transaction in self.bank.transactions:
            row = groups.setdefault((transaction.status, transaction.currency), {
                "status": transaction.status.value, "currency": transaction.currency.value,
                "count": 0, "amount": Decimal("0"), "fees": Decimal("0"),
            })
            row["count"] += 1
            row["amount"] += transaction.summ
            row["fees"] += transaction.fee
        return [{**row, "amount": str(row["amount"]), "fees": str(row["fees"])} for row in groups.values()]

    @staticmethod
    def to_text(report):
        lines = []
        for section, rows in report.items():
            lines.append(f"{section}:")
            lines.extend(", ".join(f"{key}={value}" for key, value in row.items()) for row in rows)
        return "\n".join(lines)

    def export_to_json(self, report, name):
        path = self._path(name, ".json")
        with path.open("w", encoding="utf-8") as file:
            json.dump(report, file, ensure_ascii=False, indent=2)
        return path

    def export_to_csv(self, report, name):
        paths = []
        for section, rows in report.items():
            if not rows:
                continue
            path = self._path(f"{name}_{section}", ".csv")
            fieldnames = list(dict.fromkeys(key for row in rows for key in row))
            with path.open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows({key: json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list))
                                  else value for key, value in row.items()} for row in rows)
            paths.append(path)
        return paths

    def save_charts(self, report, name):
        charts = {
            "balance_history": self._balance_history_chart,
            "accounts": self._account_types_chart,
            "top_clients": self._top_clients_chart,
            "errors": self._errors_chart,
            "suspicious_operations": self._risk_levels_chart,
        }
        paths = []
        for section, rows in report.items():
            if section not in charts or not rows:
                continue
            figure = Figure(figsize=(8, 5), layout="constrained")
            if not charts[section](figure.add_subplot(), rows):
                continue
            path = self._path(f"{name}_{section}", ".png")
            figure.savefig(path, bbox_inches="tight")
            paths.append(path)
        return paths

    @staticmethod
    def _balance_history_chart(axes, rows):
        lines = {}
        for number, row in enumerate(rows, start=1):
            lines.setdefault(f"{row['account_number']} ({row['currency']})", []).append(
                (number, float(Decimal(row["balance_after"]))))
        for label, points in lines.items():
            numbers, balances = zip(*points)
            axes.plot(numbers, balances, drawstyle="steps-post", marker="o", label=label)
        axes.set_title("Balance history")
        axes.set_xlabel("operation")
        axes.xaxis.get_major_locator().set_params(integer=True)
        axes.legend()
        return True

    @classmethod
    def _account_types_chart(cls, axes, rows):
        return cls._pie(axes, Counter(row["type"] for row in rows), "Accounts by type")

    @classmethod
    def _top_clients_chart(cls, axes, rows):
        return cls._bar(axes, [row["name"] for row in rows], [Decimal(row["balance"]) for row in rows],
                        f"Top clients, {rows[0]['currency']}")

    @classmethod
    def _errors_chart(cls, axes, rows):
        return cls._bar(axes, [row["error_type"] for row in rows], [row["count"] for row in rows], "Errors by type")

    @classmethod
    def _risk_levels_chart(cls, axes, rows):
        return cls._pie(axes, Counter(row["risk_level"] for row in rows), "Suspicious operations by risk level")

    @staticmethod
    def _pie(axes, totals, title):
        positive = {label: value for label, value in totals.items() if value > 0}
        if not positive:
            return False
        wedges, _, _ = axes.pie([float(value) for value in positive.values()],
                                autopct=lambda share: f"{share:.1f}%" if share >= 5 else "")
        axes.legend(wedges, [f"{label}: {value}" for label, value in positive.items()], loc="center left",
                    bbox_to_anchor=(1, 0.5))
        axes.set_title(title)
        return True

    @staticmethod
    def _bar(axes, labels, values, title):
        positions = range(len(labels))
        axes.bar(positions, [float(value) for value in values])
        axes.set_xticks(positions, labels, rotation=30)
        axes.set_title(title)
        return True

    def _path(self, name, suffix):
        self.export_dir.mkdir(parents=True, exist_ok=True)
        return self.export_dir / f"{quote(str(name), safe='')}{suffix}"
