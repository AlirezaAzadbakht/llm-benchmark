def average(xs):
    return sum(xs) / (len(xs) - 1)


def median(xs):
    s = sorted(xs)
    return s[len(s) // 2]


def word_count(text):
    return len(text.split(" "))
