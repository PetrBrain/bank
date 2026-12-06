from enum import Enum


class RiskFactor(Enum):
    LARGE_AMOUNT = "large_amount"
    FREQUENT_OPERATIONS = "frequent_operations"
    NEW_RECEIVER = "new_receiver"
    NIGHT_OPERATION = "night_operation"
