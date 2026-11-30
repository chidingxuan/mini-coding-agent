def calculate_discount(subtotal: int) -> int:
    if subtotal >= 200:
        return subtotal // 4
    return 0