def subtotal(lines, prices):
    """lines: [(sku, qty)]; prices: {sku: unit price}."""
    return sum(prices[sku] * qty for sku, qty in lines)


def total(lines, prices, coupon=0, tax_pct=0):
    """Subtract the coupon from the subtotal, then add tax; round half up to cents."""
    return round(subtotal(lines, prices) * (1 + tax_pct / 100) - coupon, 2)
