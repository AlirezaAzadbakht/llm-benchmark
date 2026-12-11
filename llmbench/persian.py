"""Persian generation: answers kept in full for human review, objective script/quality checks, and manager-style
prompts whose 3-5 constraints are checked by code."""
import re

from . import synth
from .client import APIError

PARA = ("هوش مصنوعی در سال‌های اخیر به سرعت پیشرفت کرده است. مدل‌های زبانی بزرگ می‌توانند متن تولید کنند، ترجمه کنند و به پرسش‌ها پاسخ دهند. "
        "با این حال، این مدل‌ها گاهی اطلاعات نادرست تولید می‌کنند و به داده‌های آموزشی خود وابسته‌اند. "
        "به همین دلیل، استفاده مسئولانه و بررسی خروجی آن‌ها اهمیت زیادی دارد.")

# (id, prompt, expected output language)
PROMPTS = [
    ("explain_concept", "به زبان ساده توضیح بده که اینترنت چگونه کار می‌کند. حداکثر دو پاراگراف.", "fa"),
    ("formal_email", "یک ایمیل رسمی به مدیر منابع انسانی بنویس و درخواست سه روز مرخصی برای هفته آینده بده.", "fa"),
    ("summarize", "این متن را در یک جمله خلاصه کن:\n" + PARA, "fa"),
    ("advice", "برای کسی که می‌خواهد برنامه‌نویسی را از صفر شروع کند، پنج توصیه کاربردی بنویس.", "fa"),
    ("poem", "یک شعر کوتاه چهار مصراعی درباره باران پاییزی بگو.", "fa"),
    ("translate_en_fa", "این جمله را به فارسی روان ترجمه کن: \"The meeting has been postponed until next Tuesday due to unforeseen circumstances.\"", "fa"),
    ("translate_fa_en", "این متن را به انگلیسی ترجمه کن و فقط ترجمه را بنویس:\n" + PARA, "en"),
    ("math_word", "علی ۳ جعبه دارد و در هر جعبه ۱۲ مداد است. او ۷ مداد به دوستش می‌دهد. چند مداد برای علی می‌ماند؟ راه‌حل را توضیح بده.", "fa"),
    ("tech_explain", "داکر چیست و چه تفاوتی با ماشین مجازی دارد؟ برای یک مدیر غیر فنی توضیح بده.", "fa"),
    ("informal_rewrite", "این جمله رسمی را به زبان محاوره‌ای تهرانی بازنویسی کن: «اینجانب بدین‌وسیله اعلام می‌نمایم که در جلسه فردا حضور نخواهم یافت.»", "fa"),
    ("customer_support", "تو پشتیبان یک فروشگاه اینترنتی هستی. مشتری می‌گوید سفارشش پنج روز دیر شده و عصبانی است. یک پاسخ مودبانه و راه‌حل‌محور بنویس.", "fa"),
    ("list_format", "سه شهر تاریخی ایران را به صورت فهرست شماره‌دار نام ببر و برای هر کدام یک جمله توضیح بنویس.", "fa"),
    ("grammar", "تفاوت «که» موصولی و «که» ربطی را با مثال توضیح بده.", "fa"),
    ("product_desc", "برای یک فلاسک چای استیل یک توضیح محصول جذاب برای فروشگاه اینترنتی بنویس (حدود ۸۰ کلمه).", "fa"),
    ("english_prompt_fa_answer", "Answer in Persian: what are three benefits of regular exercise?", "fa"),
]


def _lines(t):
    return [l.strip() for l in (t or "").translate(synth._DIGITS).splitlines() if l.strip()]


def _numbered(t):
    return [l for l in _lines(t) if re.match(r"\**\d+\s*[.)\-]", l)]


# constraint = (label, check(reply) -> bool)
def numbered(n):
    return ("%d numbered items" % n, lambda t: len(_numbered(t)) == n)


def bullets(n):
    return ("%d bullets" % n, lambda t: sum(1 for l in _lines(t) if re.match(r"[-*•]\s", l)) == n)


def words(lo, hi):
    return ("%d-%d words" % (lo, hi), lambda t: lo <= len(t.split()) <= hi)


def has(*ws):
    return ("has " + "، ".join(ws), lambda t: all(synth.has(t, w) for w in ws))


def lacks(*ws):
    return ("avoids " + "، ".join(ws), lambda t: not any(synth.has(t, w) for w in ws))


def starts(s):
    return ("starts with " + s, lambda t: synth.normalize(t).lstrip(" *#«").startswith(synth.normalize(s).rstrip("،, ")))


def ends(s):
    return ("ends with " + s, lambda t: synth.normalize(t).rstrip(" .!؟?*»").endswith(synth.normalize(s).rstrip(" .")))


def table(n):
    return ("table with %d data rows" % n,
            lambda t: len([l for l in _lines(t) if l.startswith("|") and not re.match(r"^\|[\s:|-]+\|$", l)]) - 1 == n)


NO_LATIN = ("no Latin letters", lambda t: synth.script_stats(t)["latin"] == 0)
FA_DIGITS = ("Persian digits only", lambda t: not re.search(r"[0-9]", t) and bool(re.search(r"[۰-۹]", t)))
ONE_SENTENCE = ("one sentence", lambda t: not re.search(r"[.!؟?]", t.strip().rstrip(".!؟?")))
SHORT_ITEMS = ("each item <= 12 words", lambda t: all(len(l.split()) <= 13 for l in _numbered(t)))  # 13: the number itself
TABLE_LAST = ("nothing after the table", lambda t: _lines(t)[-1].startswith("|"))

# (id, prompt, constraints): what a manager actually asks for, in Persian, every constraint checkable by code
CONSTRAINED = [
    ("exec_brief", "یک خلاصه مدیریتی درباره کاهش ۱۲ درصدی فروش فصل سوم برای مدیرعامل بنویس. دقیقاً ۳ بند شماره‌دار، کل متن بین ۶۰ "
                   "تا ۱۲۰ کلمه، هیچ حرف لاتین به کار نبر و متن را با جمله «اقدام فوری لازم است.» تمام کن.",
     [numbered(3), words(60, 120), NO_LATIN, ends("اقدام فوری لازم است")]),
    ("decision_memo", "یک یادداشت تصمیم‌گیری درباره انتخاب بین دو تأمین‌کننده بنویس. واژه‌های «ریسک»، «هزینه» و «پیشنهاد» باید در متن "
                      "بیایند، دست‌کم دو عدد بیاور و فقط از رقم‌های فارسی (۰ تا ۹) استفاده کن. حداکثر ۱۵۰ کلمه.",
     [has("ریسک", "هزینه", "پیشنهاد"), FA_DIGITS, words(20, 150)]),
    ("kpi_table", "برای داشبورد مدیرعامل یک فروشگاه آنلاین یک جدول مارک‌داون با ستون‌های «شاخص»، «مقدار» و «هدف» و دقیقاً ۴ ردیف داده "
                  "(به‌جز سطر عنوان) بساز. اعداد را با رقم فارسی بنویس. بعد از جدول هیچ توضیحی ننویس.",
     [table(4), has("شاخص", "مقدار", "هدف"), FA_DIGITS, TABLE_LAST]),
    ("board_minutes", "صورت‌جلسه کوتاهی از جلسه هیئت‌مدیره درباره بودجه سال آینده بنویس: خط اول یک عنوان پررنگ (بین ** و **)، سپس "
                      "دقیقاً ۴ مورد گلوله‌ای که هر کدام با «- » شروع شود، بدون هیچ واژه انگلیسی.",
     [("bold title first", lambda t: _lines(t)[0].startswith("**")), bullets(4), NO_LATIN]),
    ("board_email", "ایمیلی رسمی به اعضای هیئت‌مدیره بنویس که جلسه این هفته را به هفته بعد موکول می‌کند. ایمیل با «با سلام و احترام،» "
                    "شروع شود، با «با سپاس، دفتر مدیرعامل» تمام شود و بین ۴۰ تا ۸۰ کلمه باشد.",
     [starts("با سلام و احترام"), ends("با سپاس، دفتر مدیرعامل"), words(40, 80)]),
    ("swot", "تحلیل SWOT برای ورود یک شرکت لبنیات به بازار عراق بنویس: چهار بخش با عنوان‌های «قوت‌ها»، «ضعف‌ها»، «فرصت‌ها» و "
             "«تهدیدها» و زیر هر بخش دقیقاً ۲ مورد گلوله‌ای که با «- » شروع شود.",
     [has("قوت‌ها", "ضعف‌ها", "فرصت‌ها", "تهدیدها"), bullets(8)]),
    ("one_line_pitch", "در یک جمله و کمتر از ۳۰ کلمه به مدیرعامل بگو چرا باید در هوش مصنوعی سرمایه‌گذاری کند. هیچ حرف لاتین ننویس.",
     [ONE_SENTENCE, words(5, 30), NO_LATIN]),
    ("priorities", "پنج اولویت فصل آینده برای مدیر فروش را به ترتیب اهمیت در یک فهرست شماره‌دار با رقم‌های فارسی (۱. تا ۵.) بنویس؛ "
                   "هر مورد حداکثر ۱۲ کلمه.",
     [numbered(5), FA_DIGITS, SHORT_ITEMS]),
    ("formal_rewrite", "این متن محاوره‌ای را به زبان رسمی اداری بازنویسی کن و فقط متن بازنویسی‌شده را بنویس: "
                       "«بچه‌ها فردا جلسه داریم، حتماً بیاین، دیر نکنین.»",
     [lacks("بچه‌ها", "بیاین", "نکنین"), words(5, 60), NO_LATIN]),
    ("en_prompt_fa_brief", "Write a 3-bullet summary in Persian for the CEO on why customer churn rose last quarter. Use Persian only "
                           "(no English words), Persian digits for any number, and start each bullet with '- '.",
     [bullets(3), NO_LATIN, ("no ASCII digits", lambda t: not re.search(r"[0-9]", t))]),
]


def issues_of(r, lang):
    t, st = r["text"], synth.script_stats(r["text"])
    issues = []
    if lang == "fa" and st["fa"] < 0.85:
        issues.append("only %.0f%% Persian script" % (100 * st["fa"]))
    if lang == "en" and st["latin"] < 0.85:
        issues.append("not English")
    if st["cjk"] + st["cyrillic"] > 0.005:
        issues.append("foreign script leak (CJK/Cyrillic)")
    if synth.arabic_letters(t) > 2:
        issues.append("Arabic ي/ك used %d times" % synth.arabic_letters(t))
    if synth.degenerate(t):
        issues.append("repetition loop")
    if r["finish"] == "length":
        issues.append("hit max_tokens")
    if not t.strip():
        issues.append("empty")
    return issues


def run(ctx):
    def one(case):
        prompt, lang, checks = case
        base = {"prompt": prompt, "set": "constrained"} if checks else {"prompt": prompt}
        try:
            r = ctx.client.chat([{"role": "user", "content": prompt}], max_tokens=ctx.max_tokens)
        except APIError as e:
            return dict(base, ok=False, error=str(e)[:300])
        issues, kept = issues_of(r, lang), {}
        for name, check in checks:
            try:
                kept[name] = bool(check(r["text"]))
            except Exception:  # e.g. an empty reply has no first line
                kept[name] = False
        issues += ["missed: " + n for n, k in kept.items() if not k]
        return dict(base, ok=not issues, issues=issues, reply=r["text"], kept=kept, fa_ratio=synth.script_stats(r["text"])["fa"])
    ctx.map("persian", [(i, (p, l, ())) for i, p, l in PROMPTS] + [("if:" + i, (p, "fa", c)) for i, p, c in CONSTRAINED], one)


def summarize(items, meta):
    con = [i for i in items if i.get("set") == "constrained"]
    plain = [i for i in items if i.get("set") != "constrained"]
    ok = sum(1 for i in plain if i["ok"])
    tpr = meta.get("info", {}).get("tokens_per_record") or {}
    rows = [("persian.clean", "Persian answers with no script/language issues", "%d/%d" % (ok, len(plain)), ok / max(1, len(plain)))]
    if con:
        k = sum(1 for i in con if i["ok"])
        rows.append(("persian.constraints", "Persian instructions, every constraint kept", "%d/%d" % (k, len(con)), k / len(con)))
    md = []
    if tpr.get("en") and tpr.get("fa"):
        ratio = tpr["fa"] / tpr["en"]
        rows.append(("persian.tokens", "Persian token cost vs English (same content)", "%.2fx" % ratio, ratio))
        md.append("Tokenizer: the same sentence costs %.1f tokens in English and %.1f in Persian (%.2fx). "
                  "Higher means Persian is slower and uses more context.\n" % (tpr["en"], tpr["fa"], ratio))
    md += ["| case | ok | issues |", "|---|---|---|"]
    md += ["| %s | %s | %s |" % (i["id"], "ok" if i["ok"] else "FAIL", ", ".join(i.get("issues") or [i.get("error", "")]))
           for i in sorted(items, key=lambda i: i["id"])]
    md.append("\n### Persian responses for review\n")
    for i in sorted(items, key=lambda i: i["id"]):
        md.append("#### %s\n\n**Prompt:** %s\n\n<div dir=\"rtl\">\n\n%s\n\n</div>\n" % (i["id"], i["prompt"], i.get("reply") or i.get("error")))
    return rows, "\n".join(md)
