"""Persian generation: answers kept in full for human review, plus objective script/quality checks."""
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


def run(ctx):
    def one(case):
        prompt, lang = case
        try:
            r = ctx.client.chat([{"role": "user", "content": prompt}], max_tokens=ctx.max_tokens)
        except APIError as e:
            return {"ok": False, "error": str(e)[:300], "prompt": prompt}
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
        return {"ok": not issues, "issues": issues, "prompt": prompt, "reply": t, "fa_ratio": st["fa"]}
    ctx.map("persian", [(i, (p, l)) for i, p, l in PROMPTS], one)


def summarize(items, meta):
    ok = sum(1 for i in items if i["ok"])
    tpr = meta.get("info", {}).get("tokens_per_record") or {}
    rows = [("persian.clean", "Persian answers with no script/language issues", "%d/%d" % (ok, len(items)), ok / max(1, len(items)))]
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
