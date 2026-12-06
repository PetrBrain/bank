from enum import Enum


class TransactionType(Enum):
    INTERNAL = "internal"
    EXTERNAL = "external"