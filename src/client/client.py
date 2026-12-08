import uuid


class Client:
    def __init__(self, name, age, last_name, patronymic, contacts, status="active", *, client_id=None):
        if not isinstance(age, int) or isinstance(age, bool) or age < 18:
            raise ValueError("client must be at least 18 years old")

        self.name = name
        self.last_name = last_name
        self.age = age
        self.patronymic = patronymic
        self.id = uuid.uuid4().hex if client_id is None else client_id
        self.status = status
        self.account_numbers = []
        self.contacts = contacts