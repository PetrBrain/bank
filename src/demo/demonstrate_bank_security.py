from datetime import datetime

from errors import AccountFrozenError, InvalidOperationError


class DemoClock:
    def __init__(
            self,
    ):
        self.time = datetime(2026, 1, 1, 12)

    def __call__(self):
        return self.time


def demonstrate_bank_security(bank, client, account, clock):
    print("Bank security:")
    print(f"Successful login: {bank.authenticate_client(client.id, 'secret')}")
    for attempt in range(1, 4):
        print(f"Wrong password, attempt {attempt}: {bank.authenticate_client(client.id, 'wrong')}")
    print(f"Client status: {client.status}")
    print(f"Login after blocking: {bank.authenticate_client(client.id, 'secret')}")
    print("Suspicious actions:")
    for action in bank.actions:
        if action.suspicious:
            print(f"{action.timestamp}: {action.action}")

    bank.freeze_account(account.acc)
    print(f"Frozen account: {account}")
    try:
        account.deposit(100)
    except AccountFrozenError as error:
        print(f"Deposit rejected: {error}")
    bank.unfreeze_account(account.acc)
    print(f"Unfrozen account: {account}")

    clock.time = datetime(2026, 1, 1, 2)
    try:
        bank.freeze_account(account.acc)
    except InvalidOperationError as error:
        print(f"Night operation rejected: {error}")
    finally:
        clock.time = datetime(2026, 1, 1, 12)