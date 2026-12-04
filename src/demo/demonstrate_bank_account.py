from account.bank_account import BankAccount
from models.account_status import AccountStatus
from models.currency import Currency
from errors import AccountClosedError, AccountFrozenError


def demonstrate_bank_account(owner):
    account = BankAccount(
        owner,
        10000,
        AccountStatus.ACTIVE,
        Currency.USD
    )
    print(account)

    account.deposit(900)
    account.withdraw(100)
    print(account)

    frozen = BankAccount(
        owner,
        500,
        AccountStatus.FROZEN,
        Currency.EUR
    )

    try:
        frozen.deposit(100)
    except AccountFrozenError as error:
        print(error)

    closed = BankAccount(owner, 500, AccountStatus.CLOSED, Currency.USD)
    try:
        closed.withdraw(100)
    except AccountClosedError as error:
        print(error)
