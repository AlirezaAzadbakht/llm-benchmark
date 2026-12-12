def subtotal(lines, prices):
    """lines: [(sku, qty)]; prices: {sku: unit price}."""
    return sum(prices[sku] * qty for sku, qty in lines)


def total(lines, prices, coupon=0, tax_pct=0):
    """Calculate the total price.

    The calculation order is:
    1. Compute the subtotal of all line items.
    2. Apply any ``coupon`` *before* tax is added.
    3. Apply tax (``tax_pct`` percent of the amount after the coupon).
    4. Round the final amount to two decimal places using **half‑up** rounding.

    Python's built‑in ``round`` uses bankers rounding, which does not satisfy
    the test expectations for values like ``0.125``.  We therefore use the
    ``Decimal`` class with ``ROUND_HALF_UP`` to get the correct behaviour.
    """
    from decimal import Decimal, ROUND_HALF_UP

    # Step 1: subtotal
    sub = Decimal(str(subtotal(lines, prices)))
    # Step 2: apply coupon before tax
    after_coupon = sub - Decimal(str(coupon))
    # Step 3: tax
    tax_multiplier = Decimal('1') + Decimal(str(tax_pct)) / Decimal('100')
    taxed = after_coupon * tax_multiplier
    # Step 4: round half up to two decimal places
    total_amount = taxed.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return float(total_amount)
