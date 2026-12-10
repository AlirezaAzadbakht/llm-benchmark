def average(xs):
    return sum(xs) / len(xs)


def median(xs):
    s = sorted(xs)
    middle = len(s) // 2
    if len(s) % 2:
        return s[middle]
    return (s[middle - 1] + s[middle]) / 2


def word_count(text):
    return len(text.split())
