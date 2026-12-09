import csv
import json
from pathlib import Path
from urllib.parse import quote

from bank.bank import Bank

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

    def _path(self, name, suffix):
        self.export_dir.mkdir(parents=True, exist_ok=True)
        return self.export_dir / f"{quote(str(name), safe='')}{suffix}"
