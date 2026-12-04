import decimal


def _to_money(value, message):
    from errors import InvalidOperationError
    if isinstance(value, bool) or not isinstance(value, (int, float, decimal.Decimal)):
        raise InvalidOperationError(message)
    if isinstance(value, float):
        value = decimal.Decimal(str(value))
    elif not isinstance(value, decimal.Decimal):
        value = decimal.Decimal(value)
    if not value.is_finite():
        raise InvalidOperationError(message)
    return value
