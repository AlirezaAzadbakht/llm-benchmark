class Inventory:
    def __init__(self, items=None):
        self.items = dict(items) if items is not None else {}

    def add(self, sku, qty):
        self.items[sku] = self.items.get(sku, 0) + qty

    def remove(self, sku, qty):
        if qty > self.items.get(sku, 0):
            raise ValueError("not enough " + sku)
        self.items[sku] -= qty

    def low_stock(self, threshold):
        """SKUs whose quantity is at or below threshold, sorted."""
        return sorted(s for s, q in self.items.items() if q <= threshold)
