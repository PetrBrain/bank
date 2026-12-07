import tempfile

from audit.audit_log import AuditLog
from bank.bank import Bank
from demo.demonstrate_audit import demonstrate_audit
from demo.demonstrate_bank_clients import demonstrate_bank_clients
from demo.demonstrate_bank_accounts import demonstrate_bank_accounts
from demo.demonstrate_bank_security import DemoClock, demonstrate_bank_security
from demo.demonstrate_bank_summary import demonstrate_bank_summary
from demo.demonstrate_transactions import demonstrate_transactions


def main():
    clock = DemoClock()
    with tempfile.NamedTemporaryFile(prefix="bank_audit_", suffix=".jsonl", delete=False) as file:
        audit_path = file.name
    bank = Bank(clock=clock, audit_log=AuditLog(audit_path, clock=clock))

    print()
    clients = demonstrate_bank_clients(bank)
    print()
    print()

    account = demonstrate_bank_accounts(bank, clients)
    print()
    print()

    demonstrate_bank_security(bank, clients[1], account, clock)
    print()
    print()

    demonstrate_transactions(bank, account, clock)
    print()
    print()

    demonstrate_audit(bank, clock)
    print()
    print("Transaction log:")
    for transaction in bank.transactions:
        print(f"{transaction.ID}: {transaction.status.value}, "
              f"amount={transaction.summ}, fee={transaction.fee}, "
              f"from={transaction.sender_acc}, to={transaction.receiver_acc}, "
              f"reject reason={transaction.rejected_reason}")
    print()
    print()

    demonstrate_bank_summary(bank, clients[0])
    print()
    print()

    # print(f'Actions:{bank.actions}')
    # for action in bank.actions:
    #     print(vars(action))
    # print()
    # print()


main()
