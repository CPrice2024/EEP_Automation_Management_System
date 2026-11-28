"""Prevent malformed scope links from matching missing MongoDB fields."""


def valid_ids(values):
    return [value for value in values if isinstance(value, str) and value.strip()]
