import csv
import json
from pathlib import Path
from urllib.parse import quote

from bank.bank import Bank


class ReportBuilder:
    def __init__(self, bank: Bank):
        self.bank = bank
        self.exp_dir = Path(__file__).resolve().parents[2] / 'exports'

    def client(self, id, action):
        data = vars(self.bank.clients[id])
        if action == 'print':
            print(data)
        if action == 'json':
            path = self.exp_dir / f'client_{quote(str(id), safe="")}.json'
            with path.open('w', encoding='utf-8') as file:
                json.dump(data, file, ensure_ascii=False, indent=2)
        if action == 'csv':
            path = self.exp_dir / f'client_{quote(str(id), safe="")}.csv'
            with path.open('w', encoding='utf-8', newline='') as file:
                writer = csv.DictWriter(file, fieldnames=data.keys())
                writer.writeheader()
                writer.writerow({key: json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list))
                                 else value for key, value in data.items()})



