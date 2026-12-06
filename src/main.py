from bank.bank import Bank
from demo.demonstrate_bank_clients import demonstrate_bank_clients
from demo.demonstrate_bank_accounts import demonstrate_bank_accounts
from demo.demonstrate_bank_security import DemoClock, demonstrate_bank_security
from demo.demonstrate_bank_summary import demonstrate_bank_summary
from demo.demonstrate_transactions import demonstrate_transactions


def main():
    clock = DemoClock()
    bank = Bank(clock=clock)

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

    demonstrate_bank_summary(bank, clients[0])
    print()
    print()

    demonstrate_transactions(bank, account, clock)
    print()

    # print(f'Actions:{bank.actions}')
    for action in bank.actions:
        print(vars(action))
    print()
    print()


main()
