import csv
import json
from pathlib import Path
from urllib.parse import quote

from bank.bank import Bank


class ReportBuilder:
    def __init__(self, bank: Bank):
        self.bank = bank
        self.exp_dir = Path(__file__).resolve().parents[2] / 'exports'
        self.client_balance_data = {}
        self.client_main_data = []



    def client(self, id, action):
        self.client_main_data = vars(self.bank.clients[id])
        self.client_balance_data = self.bank.get_balance_history(id)
        if action == 'print':
            print(self.client_main_data)
        if action == 'json':
            path = self.exp_dir / f'client_{quote(str(id), safe="")}.json'
            with path.open('w', encoding='utf-8') as file:
                json.dump(self.client_main_data, file, ensure_ascii=False, indent=2)
        if action == 'csv':
            path = self.exp_dir / f'client_{quote(str(id), safe="")}.csv'
            with path.open('w', encoding='utf-8', newline='') as file:
                writer = csv.DictWriter(file, fieldnames=self.client_main_data.keys())
                writer.writeheader()
                writer.writerow({key: json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list))
                                 else value for key, value in self.client_main_data.items()})

        if action == 'balance_move_print':
            for balance_change_req in self.client_balance_data:
                print(balance_change_req.to_dict())