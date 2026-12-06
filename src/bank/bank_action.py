class BankAction:
    def __init__(
            self,
            action,
            timestamp,
            client_id=None,
            account_number=None,
    ):
        self.action = action
        self.timestamp = timestamp
        self.client_id = client_id
        self.account_number = account_number
        self.success = False
        self.suspicious = False

    def set_suspicious(self, suspicious):
        if not isinstance(suspicious, bool):
            raise ValueError("suspicious must be a boolean")
        self.suspicious = suspicious