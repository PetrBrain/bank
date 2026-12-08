import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from account.bank_account import BankAccount
from account.investment import InvestmentAccount
from account.premium import PremiumAccount
from account.savings import SavingsAccount
from audit.audit_log import AuditLog
from audit.audit_report import AuditReport
from audit.risk_analyzer import RiskAnalyzer
from bank.bank import Bank
from client.client import Client
from errors import AccountClosedError, AccountFrozenError, InsufficientFundsError, InvalidOperationError
from models.currency import Currency
from models.transaction_status import TransactionStatus
from models.transaction_type import TransactionType
from transaction.transaction import Transaction
from transaction.transaction_processor import TransactionProcessor
from transaction.transaction_queue import TransactionQueue

DATA_DIR = Path(__file__).resolve().parent / "data"

ACCOUNT_TYPES = {
    "bank": BankAccount,
    "savings": SavingsAccount,
    "premium": PremiumAccount,
    "investment": InvestmentAccount,
}

OPERATION_ERRORS = (AccountClosedError, AccountFrozenError, InsufficientFundsError, InvalidOperationError)


class BankDemo:
    def __init__(self, data_dir=DATA_DIR, audit_path=None):
        self.data_dir = Path(data_dir)
        self.audit_path = audit_path
        self.create_bank()

    def create_bank(self):
        self.scenario = self._read("scenario.json")
        self.now = datetime.fromisoformat(self.scenario["start"])
        clock = lambda: self.now
        self.audit_log = AuditLog(self.audit_path, clock=clock)
        self.bank = Bank(clock=clock, audit_log=self.audit_log)
        self.queue = TransactionQueue()
        self.processor = TransactionProcessor(self.bank.accounts, max_retries=1, clock=clock,
                                              risk_analyzer=RiskAnalyzer(clock=clock), audit_log=self.audit_log)
        self.clients = {}
        self.rejected_clients = []
        self.accounts = {}
        self.action_log = []
        self.queue_log = []

    def fill(self):
        self.add_clients()
        self.open_accounts()
        self.run_scenario()

    def add_clients(self):
        for item in self._read("clients.json"):
            try:
                client = Client(item["name"], item["age"], item["last_name"], item["patronymic"],
                                item.get("contacts", {}), client_id=item.get("id"))
            except ValueError as error:
                self.rejected_clients.append((item, str(error)))
                continue
            self.bank.add_client(client, item["password"])
            self.clients[item["key"]] = client

    def open_accounts(self):
        for item in self._read("accounts.json"):
            self.accounts[item["key"]] = self.bank.open_account(
                self.clients[item["client"]].id, Currency(item["currency"]), Decimal(item["balance"]),
                account_type=ACCOUNT_TYPES[item["type"]], **item.get("options", {}),
            )

    def run_scenario(self):
        for step in self.scenario["steps"]:
            if "at" in step:
                self.now = datetime.fromisoformat(step["at"])
            if step["action"] == "transfers":
                self.run_transfers(step["transfers"])
            else:
                self.run_action(step)

    def run_action(self, step):
        target = step.get("account", step.get("client"))
        try:
            result = self._perform(step)
        except OPERATION_ERRORS as error:
            outcome = f"rejected: {error}"
        else:
            outcome = "ok" if result is None else str(result)
        self.action_log.append((self.now, step["action"], target, outcome))

    def run_transfers(self, transfers):
        for item in transfers:
            transaction = self._transaction(item)
            priority = item.get("priority", 0)
            self.bank.transactions.append(transaction)
            self.queue.add(transaction, priority=priority)
            self.queue_log.append((self.now, transaction.ID, "queued",
                                   f"priority={priority}, amount={transaction.summ}"))
        while (transaction := self.queue.pop_ready(self.now)) is not None:
            self.processor.process(transaction)
            details = (transaction.rejected_reason if transaction.status == TransactionStatus.REJECTED
                       else f"fee={transaction.fee}")
            self.queue_log.append((self.now, transaction.ID, transaction.status.value,
                                   f"{details}, failed attempts={transaction.failed_attempts}"))

    def _perform(self, step):
        if step["action"] == "login":
            return self.bank.authenticate_client(self.clients[step["client"]].id, step["password"])
        account = self.accounts[step["account"]]
        operations = {
            "deposit": lambda: account.deposit(Decimal(step["amount"])),
            "withdraw": lambda: account.withdraw(Decimal(step["amount"])),
            "apply_interest": lambda: account.apply_monthly_interest(),
            "invest": lambda: account.invest(step["asset"], Decimal(step["amount"])),
            "freeze": lambda: self.bank.freeze_account(account.acc),
            "unfreeze": lambda: self.bank.unfreeze_account(account.acc),
            "close": lambda: self.bank.close_account(account.acc),
        }
        return operations[step["action"]]()

    def _transaction(self, item):
        sender = self.accounts[item["from"]]
        if "to_external" in item:
            transaction_type, receiver = TransactionType.EXTERNAL, item["to_external"]
        else:
            transaction_type, receiver = TransactionType.INTERNAL, self.accounts[item["to"]].acc
        return Transaction(str(item["id"]), transaction_type, Decimal(item["amount"]), sender.currency,
                           sender.acc, receiver)

    def _read(self, name):
        with open(self.data_dir / name, encoding="utf-8") as file:
            return json.load(file, parse_float=Decimal)

    def print_all(self, client_key=None):
        client_key = client_key or self.scenario["featured_client"]
        sections = (
            self.print_clients,
            self.print_accounts,
            self.print_actions,
            self.print_queue,
            lambda: self.print_client_accounts(client_key),
            lambda: self.print_client_history(client_key),
            lambda: self.print_suspicious_operations(client_key),
            self.print_suspicious_actions,
            self.print_top_clients,
            self.print_transaction_statistics,
            self.print_total_balance,
        )
        for section in sections:
            section()
            print()

    def print_clients(self):
        print("Clients:")
        for client in self.clients.values():
            print(f"{self._name(client)}: {client.id}, age: {client.age}, status: {client.status}")
        for item, reason in self.rejected_clients:
            print(f"Rejected {item['name']} {item['last_name']}, age {item['age']}: {reason}")

    def print_accounts(self):
        print("Accounts:")
        for key, account in self.accounts.items():
            print(f"{key}: {account}")

    def print_actions(self):
        print("Account and security actions:")
        for moment, action, target, outcome in self.action_log:
            print(f"{moment:%Y-%m-%d %H:%M} {action} {target}: {outcome}")

    def print_queue(self):
        print("Transaction queue:")
        for moment, transaction_id, stage, details in self.queue_log:
            print(f"{moment:%Y-%m-%d %H:%M} {transaction_id}: {stage}, {details}")

    def print_client_accounts(self, client_key):
        client = self.clients[client_key]
        print(f"Accounts of {self._name(client)}:")
        for account in self.bank.search_accounts(client_id=client.id):
            print(account)

    def print_client_history(self, client_key):
        client = self.clients[client_key]
        account_numbers = set(client.account_numbers)
        print(f"Transaction history of {self._name(client)}:")
        for transaction in self.bank.transactions:
            if transaction.sender_acc in account_numbers or transaction.receiver_acc in account_numbers:
                print(f"{transaction.ID}: {transaction.status.value}, "
                      f"{transaction.summ} {transaction.currency.value}, fee={transaction.fee}, "
                      f"from={self._account_name(transaction.sender_acc)}, "
                      f"to={self._account_name(transaction.receiver_acc)}")

    def print_suspicious_operations(self, client_key=None):
        client = self.clients[client_key] if client_key is not None else None
        print(f"Suspicious operations of {self._name(client)}:" if client else "Suspicious operations:")
        for entry in AuditReport(self.audit_log).suspicious_operations():
            if client is None or entry.client_id == client.id:
                factors = ", ".join(factor.value for factor in entry.details["factors"])
                print(f"{entry.timestamp:%Y-%m-%d %H:%M} {entry.transaction_id}: "
                      f"risk={entry.details['risk_level'].value}, blocked={entry.details['blocked']}, "
                      f"factors=[{factors}]")

    def print_suspicious_actions(self):
        print("Suspicious bank actions:")
        clients = {client.id: client for client in self.clients.values()}
        for entry in AuditReport(self.audit_log).suspicious_actions():
            print(f"{entry.timestamp:%Y-%m-%d %H:%M} {entry.event}: {self._name(clients[entry.client_id])}")

    def print_top_clients(self, currency=Currency.RUB, count=3):
        print(f"Top-{count} clients in {currency.value}:")
        for client, balance in self.bank.get_clients_ranking(currency)[:count]:
            print(f"{self._name(client)}: {balance}")

    def print_transaction_statistics(self):
        transactions = self.bank.transactions
        statuses = Counter(transaction.status for transaction in transactions)
        amounts = {}
        fees = {}
        for transaction in transactions:
            if transaction.status == TransactionStatus.COMPLETED:
                amounts[transaction.currency] = amounts.get(transaction.currency, Decimal("0")) + transaction.summ
                fees[transaction.currency] = fees.get(transaction.currency, Decimal("0")) + transaction.fee
        print("Transaction statistics:")
        print(f"Total: {len(transactions)}")
        print("By status: " + ", ".join(f"{status.value}={statuses[status]}" for status in TransactionStatus))
        for currency, amount in amounts.items():
            print(f"Completed in {currency.value}: {amount}, fees: {fees[currency]}")

    def print_total_balance(self, currency=Currency.RUB):
        print(f"Total balance in {currency.value}: {self.bank.get_total_balance(currency)}")

    def _account_name(self, account_number):
        for key, account in self.accounts.items():
            if account.acc == account_number:
                return key
        return account_number

    @staticmethod
    def _name(client):
        return f"{client.name} {client.last_name}"
