from decimal import Decimal, ROUND_HALF_UP

def subtotal(lines, prices):
    """lines: [(sku, qty)]; prices: {sku: unit price}."""
    return sum(prices[sku] * qty for sku, qty in lines)

def _round_half_up(val):
    return float(Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

def total(lines, prices, coupon=0, tax_pct=0):
    sub = subtotal(lines, prices)
    after_coupon = sub - coupon
    with_tax = after_coupon * (1 + tax_pct / 100)
    return _round_half_up(with_tax)
