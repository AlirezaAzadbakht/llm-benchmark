class Inventory:
    def __init__(self, items=None):
        """Create a new inventory.

        ``items`` is a mapping of SKU to quantity. Using ``None`` as the
        default avoids the mutable‑default‑argument pitfall, ensuring each
        ``Inventory`` instance starts with its own dictionary.
        """
        # Avoid shared mutable default
        self.items = {} if items is None else dict(items)

    def add(self, sku, qty):
        self.items[sku] = self.items.get(sku, 0) + qty

    def remove(self, sku, qty):
        if qty > self.items.get(sku, 0):
            raise ValueError("not enough " + sku)
        self.items[sku] -= qty

    def low_stock(self, threshold):
        """Return SKUs whose quantity is at *or below* ``threshold``.

        The original implementation used a strict ``<`` check, which omitted
        items that exactly matched the threshold. The test expects inclusive
        behaviour, so we use ``<=``.
        """
        return sorted(s for s, q in self.items.items() if q <= threshold)
