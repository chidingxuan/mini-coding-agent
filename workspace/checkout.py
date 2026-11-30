from pricing import calculate_discount


def checkout_total(subtotal: int) -> int:
    return subtotal - calculate_discount(subtotal)