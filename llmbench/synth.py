"""Seeded synthetic data (EN + FA) and text/scoring helpers shared by the suites."""
import json, math, re

FIRST = {"en": ["Liam", "Olivia", "Noah", "Emma", "Ethan", "Ava", "Mason", "Sophia", "Lucas", "Mia", "Logan", "Isla",
                "Owen", "Zoe", "Caleb", "Nora", "Henry", "Ruby", "Jack", "Clara", "Felix", "Hazel", "Miles", "Iris"],
         "fa": ["سارا", "علی", "مریم", "رضا", "نگار", "حسین", "الهام", "امید", "پریسا", "کاوه", "مهسا", "بهرام",
                "شیرین", "آرش", "لیلا", "کیان", "نازنین", "سینا", "ترانه", "بابک", "یاسمن", "پویا", "هستی", "فرهاد"]}
LAST = {"en": ["Hale", "Mercer", "Quinn", "Barlow", "Vance", "Pryor", "Ellison", "Thorne", "Calloway", "Draper",
               "Whitlock", "Ashby", "Lowell", "Kerrigan", "Sutton", "Fairbanks", "Holloway", "Marsh"],
        "fa": ["کریمی", "احمدی", "رضایی", "موسوی", "حسینی", "جعفری", "صادقی", "نوری", "کاظمی", "رحیمی",
               "شریفی", "محمدی", "یزدانی", "فراهانی", "توکلی", "زمانی", "نیک‌نام", "افشار"]}
CITY = {"en": ["Brookhaven", "Marlow", "Eastvale", "Redcliff", "Silverton", "Ashford", "Kingsbury", "Fernwood",
               "Oakridge", "Westmere", "Larkspur", "Stonebridge"],
        "fa": ["شیراز", "تبریز", "اصفهان", "مشهد", "رشت", "کرمان", "یزد", "همدان", "ساری", "قزوین", "اراک", "سنندج"]}
DEPT = {"en": ["logistics", "finance", "research", "design", "support", "legal", "marketing", "security"],
        "fa": ["لجستیک", "مالی", "پژوهش", "طراحی", "پشتیبانی", "حقوقی", "بازاریابی", "امنیت"]}
LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"


def code(rng):
    return "%s%s-%04d" % (rng.choice(LETTERS), rng.choice(LETTERS), rng.randint(1000, 9999))


def person(rng, lang):
    return rng.choice(FIRST[lang]) + " " + rng.choice(LAST[lang])


def record(rng, lang, name=None, dept=None):
    """One haystack line: a person with an employee code. Every line is a near-identical distractor."""
    name, city, dept, c = name or person(rng, lang), rng.choice(CITY[lang]), dept or rng.choice(DEPT[lang]), code(rng)
    if lang == "fa":
        s = "%s از %s در بخش %s کار می‌کند و کد کارمندی او %s است." % (name, city, dept, c)
    else:
        s = "%s from %s works in the %s department and has employee code %s." % (name, city, dept, c)
    return {"name": name, "code": c, "city": city, "text": s}


def haystack(rng, lang, n_chars, avoid=()):
    """Records totalling ~n_chars, none named in `avoid` (so needles stay unique)."""
    recs, size = [], 0
    while size < n_chars:
        r = record(rng, lang)
        if r["name"] not in avoid:
            recs.append(r)
            size += len(r["text"]) + 1
    return recs


# ---------- text helpers ----------
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


_HYPHENS = str.maketrans(dict.fromkeys("\u2010\u2011\u2012\u2212\ufe63\uff0d", "-"))


def normalize(s):
    """Lowercase, ASCII digits and hyphens, Persian yeh/kaf, ZWNJ->space, collapsed whitespace."""
    s = (s or "").translate(_DIGITS).translate(_HYPHENS).replace("ي", "ی").replace("ك", "ک").replace("‌", " ").replace("٬", ",")
    return re.sub(r"\s+", " ", s).strip().lower()


def has(text, expected):
    return normalize(expected) in normalize(text)


def numbers(text):
    return [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.?\d*", normalize(text))]


def script_stats(text):
    """Share of letters per script. Persian text should be ~all 'fa'."""
    c = {"fa": 0, "latin": 0, "cjk": 0, "cyrillic": 0, "other": 0}
    for ch in text or "":
        o = ord(ch)
        if not ch.isalpha():
            continue
        if 0x0600 <= o <= 0x06FF or 0xFB50 <= o <= 0xFEFF or 0x0750 <= o <= 0x077F:
            c["fa"] += 1
        elif o < 0x250:
            c["latin"] += 1
        elif 0x3040 <= o <= 0x30FF or 0x4E00 <= o <= 0x9FFF or 0xAC00 <= o <= 0xD7AF:
            c["cjk"] += 1
        elif 0x0400 <= o <= 0x04FF:
            c["cyrillic"] += 1
        else:
            c["other"] += 1
    total = sum(c.values()) or 1
    return {k: v / total for k, v in c.items()}


def arabic_letters(text):
    """Arabic ي / ك used instead of Persian ی / ک (a sign of weak Persian)."""
    return sum((text or "").count(ch) for ch in "يك")


def degenerate(text):
    """Repetition loop: a wordy chunk repeated 10+ times in a row (100+ chars; table rules like |---| don't count),
    or a long text with few distinct 5-grams."""
    for m in re.finditer(r"(.{2,40}?)\1{9,}", text or "", re.S):
        if len(m.group(0)) >= 100 and re.search(r"[^\W\d_]", m.group(1)):
            return True
    w = (text or "").split()
    if len(w) >= 80:
        grams = [tuple(w[i:i + 5]) for i in range(len(w) - 4)]
        return len(set(grams)) / len(grams) < 0.5
    return False


def wilson(k, n, z=1.96):
    """Proportion with 95% Wilson interval -> (p, lo, hi)."""
    if not n:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0.0, mid - half), min(1.0, mid + half))


def pct(k, n):
    p, lo, hi = wilson(k, n)
    return "%.1f%% (±%.1f, n=%d)" % (100 * p, 100 * (hi - lo) / 2, n) if n else "n/a"


def extract_json(text):
    """Parse JSON from a reply; tolerate ```json fences and leading prose. Returns (obj, strict_ok)."""
    t = (text or "").strip()
    try:
        return json.loads(t), True
    except ValueError:
        pass
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    cands = [m.group(1)] if m else []
    i, j = min([x for x in (t.find("{"), t.find("[")) if x >= 0] or [-1]), max(t.rfind("}"), t.rfind("]"))
    if i >= 0 and j > i:
        cands.append(t[i:j + 1])
    for c in cands:
        try:
            return json.loads(c), False
        except ValueError:
            pass
    return None, False


def check_schema(obj, schema):
    """Tiny JSON-schema subset: type, properties, required, items, enum. Returns error string or ''."""
    t = schema.get("type")
    py = {"object": dict, "array": list, "string": str, "boolean": bool, "integer": int, "number": (int, float)}
    if t and not isinstance(obj, py[t]) or t in ("integer", "number") and isinstance(obj, bool):
        return "expected %s, got %r" % (t, obj)
    if "enum" in schema and obj not in schema["enum"]:
        return "%r not in enum" % (obj,)
    if t == "object":
        for k in schema.get("required", []):
            if k not in obj:
                return "missing key %s" % k
        for k, sub in schema.get("properties", {}).items():
            if k in obj:
                e = check_schema(obj[k], sub)
                if e:
                    return k + ": " + e
    if t == "array":
        for x in obj:
            e = check_schema(x, schema.get("items", {}))
            if e:
                return e
    return ""
