import uuid

from models.owner import Owner


class Client(Owner):
    def __init__(self, name, age, balance, last_name, patronymic, contacts, status="active"):
        if not isinstance(age, int) or isinstance(age, bool) or age < 18:
            raise ValueError("client must be at least 18 years old")

        super().__init__(name, last_name)
        self.age = age
        self.balance = balance
        self.patronymic = patronymic
        self.id = uuid.uuid4().hex
        self.status = status
        self.account_numbers = []
        self.contacts = contacts