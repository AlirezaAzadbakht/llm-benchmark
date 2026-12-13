from decimal import Decimal, ROUND_HALF_UP


def subtotal(lines, prices):
    """lines: [(sku, qty)]; prices: {sku: unit price}."""
    return sum(prices[sku] * qty for sku, qty in lines)


def total(lines, prices, coupon=0, tax_pct=0):
    """Subtract the coupon from the subtotal, then add tax; round half up to cents."""
    amount = (subtotal(lines, prices) - coupon) * (1 + tax_pct / 100)
    return float(Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
