def average(xs):
    """Return the arithmetic mean of a non‑empty sequence.

    The original implementation incorrectly divided by ``len(xs) - 1``
    which produced a wrong result for normal input (e.g. ``[2, 4, 6]``
    yielded ``6`` instead of ``4``).  The correct denominator is the
    number of elements.
    """
    if not xs:
        raise ValueError("average of empty sequence")
    return sum(xs) / len(xs)


def median(xs):
    """Return the median of a sequence of numbers.

    For an odd number of elements the middle value is returned.
    For an even number of elements the average of the two middle
    values is returned (e.g. ``[1,2,3,4]`` → ``2.5``).
    """
    if not xs:
        raise ValueError("median of empty sequence")
    s = sorted(xs)
    n = len(s)
    mid = n // 2
    if n % 2:
        return s[mid]
    # even length: average the two central values
    return (s[mid - 1] + s[mid]) / 2


def word_count(text):
    """Count words in *text* separated by any whitespace.

    Using ``str.split()`` without an explicit separator collapses
    consecutive whitespace and ignores leading/trailing spaces, which
    matches typical word‑count expectations and satisfies the test.
    """
    return len(text.split())
