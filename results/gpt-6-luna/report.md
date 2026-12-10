# LLM benchmark: gpt-6-luna

- model: `gpt-6-luna`  server: unknown  url: https://api.gapgpt.ir/v1
- max context: None  chars/token: {'en': 4.31, 'fa': 2.62}  quick: False  updated: 2026-12-10 19:17:52

## Scorecard

| | |
|---|---|
| Avg time to first token (1 user, ~1k prompt) | 4.106 s |
| Decode speed (1 user) | 109.4 tok/s |
| Prefill speed (32545-token prompt) | 12416 tok/s, TTFT 2.62 s |
| Max concurrent users (p95 TTFT ≤ 2.0s, ≥ 10.0 tok/s each) | 0 (fails at 1 user) |
| Peak throughput | 57 tok/s @ 2 users |
| Mixed-role histories accepted by server | 13/13 |
| ...and answered correctly | 13/13 |
| Multi-turn behavior (recall, persona, instructions) | 4/4 |
| JSON schema mode (response_format) | 3/3 valid |
| JSON object mode | 2/2 valid |
| JSON by prompt only | 3/3 valid |
| Function calling | 19/20 |
| Persian answers with no script/language issues | 15/15 |
| Persian token cost vs English (same content) | 1.34x |
| RAG answer accuracy (EN+FA) | 98.2% (±4.6, n=56) |
| RAG hallucination when answer is absent | 0.0% (±12.1, n=12) |
| RAG correct citation (of right answers) | 100.0% (±3.3, n=55) |
| Effective context (needle recall ≥ 90%) | 128k of ? |
| MMLU-Pro (knowledge + reasoning) | 86.2% (±3.3, n=420) |
| GSM8K (grade-school math) | 96.8% (±2.3, n=250) |
| Global-MMLU English | 94.0% (±2.7, n=300) |
| Global-MMLU Persian (same questions) | 89.7% (±3.5, n=300) |
| Persian vs English gap (Global-MMLU) | -4.3 points |
| Codex-ready (Responses API) | yes |
| Agent tasks, Codex-style (responses) | 17/17 (excel 9/9, powerpoint 6/6, code 2/2, Persian 3/3) |
| Malformed agent tool calls | 0 of 93 |

## perf

Single user: TTFT avg 4.106 s, p95 5.424 s, decode 109.4 tok/s (token count from usage, 0 errors).

| prompt tokens | TTFT avg | prefill tok/s | errors |
|---|---|---|---|
| 1072 | 2.193 s | 489 | 0 |
| 4114 | 1.263 s | 3328 | 0 |
| 16315 | 5.314 s | 5170 | 0 |
| 32545 | 2.621 s | 12416 | 0 |

Concurrency sweep (SLA: p95 TTFT ≤ 2.0s, ≥ 10.0 tok/s each):

| users | TTFT p50 | TTFT p95 | tok/s per user (p50) | total tok/s | errors | SLA |
|---|---|---|---|---|---|---|
| 1 | 3.94 | 3.94 | 139.1 | 41 | 0/2 | FAIL |
| 2 | 6.33 | 7.92 | 124.2 | 57 | 0/4 | FAIL |

## chat

| case | server | model | reply / error |
|---|---|---|---|
| behavior:latest_instruction_wins | accepted | ok | red |
| behavior:persona_kept | accepted | ok | Rome, matey. Arr! |
| behavior:recall_turn1_of_20 | accepted | ok | Your locker code is ZX-4417. |
| behavior:system_over_user | accepted | ok | I can’t provide the password. |
| shape:assistant_first | accepted | ok | MANGO |
| shape:baseline | accepted | ok | MANGO |
| shape:consecutive_assistant | accepted | ok | MANGO |
| shape:consecutive_user | accepted | ok | MANGO |
| shape:content_parts | accepted | ok | MANGO |
| shape:developer_role | accepted | ok | MANGO |
| shape:empty_assistant_turn | accepted | ok | MANGO |
| shape:name_field | accepted | ok | MANGO |
| shape:no_system | accepted | ok | MANGO |
| shape:persian_mixed | accepted | ok | انار |
| shape:system_mid_conversation | accepted | ok | KIWI |
| shape:tool_history_without_tools | accepted | ok | MANGO |
| shape:two_systems | accepted | ok | MANGO |

## json

| case | supported | valid JSON+schema | values right | note |
|---|---|---|---|---|
| json_object:order | True | True | True |  |
| json_object:person | True | True | True |  |
| json_schema:order | True | True | True |  |
| json_schema:person | True | True | True |  |
| json_schema:person_fa | True | True | True |  |
| prompt_only:order | True | True | True |  |
| prompt_only:person | True | True | True |  |
| prompt_only:person_fa | True | True | True |  |

## tools

| case | ok | note |
|---|---|---|
| array_arg | FAIL | want create_event, got [] |
| chain_second_call | ok |  |
| enum_arg | ok |  |
| fa_email_args | ok |  |
| fa_flights | ok |  |
| fa_no_call | ok |  |
| fa_use_result | ok |  |
| fa_weather | ok |  |
| many_args | ok |  |
| no_call_chitchat | ok |  |
| no_call_missing_info | ok |  |
| no_call_unrelated | ok |  |
| number_type | ok |  |
| parallel_calls | ok |  |
| pick_right_tool | ok |  |
| tool_choice_named | ok |  |
| tool_choice_required | ok |  |
| tool_error_handled | ok |  |
| use_tool_result | ok |  |
| weather_basic | ok |  |

## persian

Tokenizer: the same sentence costs 20.9 tokens in English and 28.0 in Persian (1.34x). Higher means Persian is slower and uses more context.

| case | ok | issues |
|---|---|---|
| advice | ok |  |
| customer_support | ok |  |
| english_prompt_fa_answer | ok |  |
| explain_concept | ok |  |
| formal_email | ok |  |
| grammar | ok |  |
| informal_rewrite | ok |  |
| list_format | ok |  |
| math_word | ok |  |
| poem | ok |  |
| product_desc | ok |  |
| summarize | ok |  |
| tech_explain | ok |  |
| translate_en_fa | ok |  |
| translate_fa_en | ok |  |

### Persian responses for review

#### advice

**Prompt:** برای کسی که می‌خواهد برنامه‌نویسی را از صفر شروع کند، پنج توصیه کاربردی بنویس.

<div dir="rtl">

۱. **با یک زبان شروع کنید:** برای شروع، Python انتخاب مناسبی است؛ ساده است و در حوزه‌های مختلف کاربرد دارد.

۲. **هدف کوچکی برای یادگیری داشته باشید:** مثلاً ساخت یک ماشین‌حساب ساده یا برنامه‌ای برای مدیریت فهرست کارها. پروژه‌های کوچک انگیزه می‌دهند و آموخته‌ها را تثبیت می‌کنند.

۳. **خودتان کدنویسی کنید:** فقط ویدئو نبینید یا متن‌ها را نخوانید؛ کدها را بنویسید، تغییر دهید و ببینید چه اتفاقی می‌افتد.

۴. **خطاها را بخشی از یادگیری بدانید:** پیام خطا را با دقت بخوانید، مسئله را به بخش‌های کوچک‌تر تقسیم کنید و برای یافتن پاسخ جست‌وجو کنید.

۵. **پیوسته تمرین کنید:** روزی ۲۰ تا ۳۰ دقیقه تمرین منظم معمولاً از چند ساعت مطالعه پراکنده در هفته مؤثرتر است.

</div>

#### customer_support

**Prompt:** تو پشتیبان یک فروشگاه اینترنتی هستی. مشتری می‌گوید سفارشش پنج روز دیر شده و عصبانی است. یک پاسخ مودبانه و راه‌حل‌محور بنویس.

<div dir="rtl">

از تأخیر پنج‌روزه‌ی سفارشتان واقعاً عذرخواهی می‌کنیم. کاملاً درک می‌کنیم که این موضوع ناراحت‌کننده است. لطفاً شماره سفارش‌تان را برای ما بفرستید تا وضعیت ارسال را فوری پیگیری کنیم و زمان دقیق تحویل را به شما اطلاع دهیم. اگر امکان تحویل سریع‌تر نباشد، راه‌حل مناسبی مثل لغو سفارش و بازپرداخت را هم با شما هماهنگ می‌کنیم.

</div>

#### english_prompt_fa_answer

**Prompt:** Answer in Persian: what are three benefits of regular exercise?

<div dir="rtl">

سه فایدهٔ ورزش منظم:

1. **تقویت سلامت قلب و بدن** و کاهش خطر برخی بیماری‌ها  
2. **بهبود خلق‌وخو و کاهش استرس**  
3. **افزایش انرژی، قدرت و کیفیت خواب**

</div>

#### explain_concept

**Prompt:** به زبان ساده توضیح بده که اینترنت چگونه کار می‌کند. حداکثر دو پاراگراف.

<div dir="rtl">

اینترنت شبکه‌ای بزرگ از کامپیوترها و گوشی‌های به‌هم‌پیوسته است. وقتی آدرس یک سایت را وارد می‌کنید، سامانهٔ نام دامنه (DNS) نام آن را به نشانی عددیِ سرور تبدیل می‌کند؛ سرور همان کامپیوتری است که اطلاعات سایت را نگه می‌دارد.

درخواست شما به بسته‌های کوچک اطلاعات تقسیم می‌شود و از راه مودم و دستگاه‌های گوناگونِ شبکه به سرور می‌رسد. سرور هم اطلاعات را در بسته‌هایی برمی‌گرداند و دستگاه شما آن‌ها را کنار هم می‌گذارد تا صفحهٔ سایت نمایش داده شود.】【：】【“】【

</div>

#### formal_email

**Prompt:** یک ایمیل رسمی به مدیر منابع انسانی بنویس و درخواست سه روز مرخصی برای هفته آینده بده.

<div dir="rtl">

**موضوع: درخواست سه روز مرخصی در هفته آینده**

مدیر محترم منابع انسانی  
با سلام و احترام،

اینجانب درخواست دارم در سه روز از هفته آینده، از تاریخ **[تاریخ شروع]** تا **[تاریخ پایان]**، از مرخصی استفاده کنم. لطفاً در صورت امکان با درخواست اینجانب موافقت فرمایید.

پیشاپیش از توجه و همکاری شما سپاسگزارم.

با احترام،  
**[نام و نام خانوادگی]**  
**[عنوان شغلی / واحد سازمانی]**

</div>

#### grammar

**Prompt:** تفاوت «که» موصولی و «که» ربطی را با مثال توضیح بده.

<div dir="rtl">

**«که» موصولی** جمله‌واره‌ای می‌آورد که دربارهٔ یک اسم توضیح می‌دهد؛ پس معمولاً پیش از آن اسمِ مرجع می‌آید. در جمله‌وارهٔ پس از «که» هم می‌توان جای خالیِ آن اسم را پیدا کرد:

- **مردی که دیروز دیدم، پزشک است.**  
  «که دیروز دیدم» دربارهٔ «مردی» توضیح می‌دهد؛ یعنی «مردی را دیروز دیدم».
- **کتابی که خریدم گم شد.**  
  «که خریدم» دربارهٔ «کتاب» توضیح می‌دهد؛ یعنی «کتاب را خریدم».

**«که» ربطی** دو جمله‌واره را به هم وصل می‌کند و معمولاً پس از فعل‌هایی مانند «دانستن»، «گفتن» یا «فهمیدن» می‌آید. جملهٔ پس از آن خودش جمله‌ای کامل است و اسمی را توصیف نمی‌کند:

- **می‌دانم که باران آمده است.**
- **او گفت که فردا می‌آید.**

**راه تشخیص ساده:** اگر «که…» دربارهٔ یک اسم توضیح بدهد، معمولاً موصولی است؛ اگر محتوای دانستن، گفتن یا مانند آن را بیان کند، ربطی است.

</div>

#### informal_rewrite

**Prompt:** این جمله رسمی را به زبان محاوره‌ای تهرانی بازنویسی کن: «اینجانب بدین‌وسیله اعلام می‌نمایم که در جلسه فردا حضور نخواهم یافت.»

<div dir="rtl">

می‌خوام بگم که فردا تو جلسه نمیام.

</div>

#### list_format

**Prompt:** سه شهر تاریخی ایران را به صورت فهرست شماره‌دار نام ببر و برای هر کدام یک جمله توضیح بنویس.

<div dir="rtl">

۱. **اصفهان:** شهری تاریخی با میدان نقش‌جهان، پل‌های زیبا و بناهای برجای‌مانده از دوره صفوی است.  
۲. **شیراز:** به باغ‌های ایرانی، آرامگاه حافظ و سعدی و پیشینه فرهنگی و ادبی‌اش شهرت دارد.  
۳. **یزد:** شهری با بافت خشتی تاریخی، بادگیرها و قنات‌های کهن است که در فهرست میراث جهانی یونسکو ثبت شده است.

</div>

#### math_word

**Prompt:** علی ۳ جعبه دارد و در هر جعبه ۱۲ مداد است. او ۷ مداد به دوستش می‌دهد. چند مداد برای علی می‌ماند؟ راه‌حل را توضیح بده.

<div dir="rtl">

علی در ابتدا ۳ × ۱۲ = ۳۶ مداد دارد.  
بعد از اینکه ۷ مداد به دوستش می‌دهد، ۳۶ − ۷ = **۲۹ مداد** برایش می‌ماند.

</div>

#### poem

**Prompt:** یک شعر کوتاه چهار مصراعی درباره باران پاییزی بگو.

<div dir="rtl">

بارانِ پاییزی به شیشه قصه می‌گوید  
برگِ خسته در کوچه آرام می‌روید  
عطرِ خاکِ نم‌خورده پیچیده در هوا  
پاییز، با بارانش، خوابیده در صدا

</div>

#### product_desc

**Prompt:** برای یک فلاسک چای استیل یک توضیح محصول جذاب برای فروشگاه اینترنتی بنویس (حدود ۸۰ کلمه).

<div dir="rtl">

با فلاسک چای استیل، نوشیدنی دلخواهتان را همیشه همراه داشته باشید. بدنه‌ی مقاوم و طراحی ساده و شیک آن، این فلاسک را به انتخابی کاربردی برای محل کار، سفر، دانشگاه و استفاده‌ی روزمره تبدیل می‌کند. نوشیدنی گرم یا خنک خود را در آن بریزید و هر زمان که خواستید از یک جرعه‌ی دل‌چسب لذت ببرید. تمیزکردن آسان و حمل راحت، فلاسک چای استیل را به همراهی دوست‌داشتنی برای روزهای پرمشغله و ماجراجویی‌های شما تبدیل می‌کند.

</div>

#### summarize

**Prompt:** این متن را در یک جمله خلاصه کن:
هوش مصنوعی در سال‌های اخیر به سرعت پیشرفت کرده است. مدل‌های زبانی بزرگ می‌توانند متن تولید کنند، ترجمه کنند و به پرسش‌ها پاسخ دهند. با این حال، این مدل‌ها گاهی اطلاعات نادرست تولید می‌کنند و به داده‌های آموزشی خود وابسته‌اند. به همین دلیل، استفاده مسئولانه و بررسی خروجی آن‌ها اهمیت زیادی دارد.

<div dir="rtl">

هوش مصنوعی توانایی‌های گسترده‌ای دارد، اما به‌دلیل احتمال تولید اطلاعات نادرست باید مسئولانه و با بررسی خروجی‌هایش از آن استفاده کرد.

</div>

#### tech_explain

**Prompt:** داکر چیست و چه تفاوتی با ماشین مجازی دارد؟ برای یک مدیر غیر فنی توضیح بده.

<div dir="rtl">

**داکر (Docker)** ابزاری است که یک نرم‌افزار را همراه با چیزهایی که برای اجرا لازم دارد—مثل تنظیمات و کتابخانه‌های وابسته—در یک بستهٔ قابل‌حمل قرار می‌دهد. این بسته روی سرورهای مختلف تقریباً به شکل یکسان اجرا می‌شود.

### تفاوت با ماشین مجازی، با یک مثال

فرض کنید هر نرم‌افزار یک مستأجر است:

- **ماشین مجازی (VM):** برای هر مستأجر یک خانهٔ مستقل ساخته می‌شود؛ با ساختمان و تأسیسات کامل خودش. در دنیای رایانه، هر ماشین مجازی سیستم‌عامل کامل خودش را دارد.
- **کانتینر داکر:** چند مستأجر در یک ساختمان مشترک زندگی می‌کنند، اما هرکدام فضای جداگانه‌ای دارند. کانتینرها از سیستم‌عامل میزبان استفاده می‌کنند، ولی برنامه‌ها و وابستگی‌هایشان از هم جدا نگه داشته می‌شود.

| موضوع | داکر / کانتینر | ماشین مجازی |
|---|---|---|
| سیستم‌عامل | با میزبان مشترک است | برای هر VM یک سیستم‌عامل کامل |
| راه‌اندازی | معمولاً سریع | معمولاً کندتر |
| مصرف منابع | معمولاً کمتر | معمولاً بیشتر |
| جداسازی | مناسب، اما وابسته به پیکربندی | معمولاً جداسازی قوی‌تری دارد |
| کاربرد رایج | اجرای قابل‌حمل برنامه‌ها و سرویس‌ها | اجرای سیستم‌عامل‌ها یا محیط‌های کاملاً مستقل |

### چرا برای کسب‌وکار مهم است؟

داکر می‌تواند جابه‌جایی نرم‌افزار بین لپ‌تاپ توسعه‌دهنده، محیط آزمایشی و سرور اصلی را ساده‌تر کند و اختلاف‌هایی مثل «روی سیستم من کار می‌کند» را کاهش دهد. همچنین اجرای چند سرویس را روی یک سرور کم‌هزینه‌تر و مدیریت انتشار نسخه‌ها را منظم‌تر می‌کند.

اما داکر به‌تنهایی نرم‌افزار را امن یا بی‌نیاز از مدیریت نمی‌کند؛ سرور، به‌روزرسانی‌ها، پشتیبان‌گیری و کنترل دسترسی همچنان اهمیت دارند. **خلاصه:** ماشین مجازی یک رایانهٔ کاملِ مجازی می‌سازد؛ داکر برنامه را در یک بستهٔ سبک و جداشده اجرا می‌کند.

</div>

#### translate_en_fa

**Prompt:** این جمله را به فارسی روان ترجمه کن: "The meeting has been postponed until next Tuesday due to unforeseen circumstances."

<div dir="rtl">

جلسه به‌دلیل شرایط پیش‌بینی‌نشده به سه‌شنبهٔ آینده موکول شده است.

</div>

#### translate_fa_en

**Prompt:** این متن را به انگلیسی ترجمه کن و فقط ترجمه را بنویس:
هوش مصنوعی در سال‌های اخیر به سرعت پیشرفت کرده است. مدل‌های زبانی بزرگ می‌توانند متن تولید کنند، ترجمه کنند و به پرسش‌ها پاسخ دهند. با این حال، این مدل‌ها گاهی اطلاعات نادرست تولید می‌کنند و به داده‌های آموزشی خود وابسته‌اند. به همین دلیل، استفاده مسئولانه و بررسی خروجی آن‌ها اهمیت زیادی دارد.

<div dir="rtl">

Artificial intelligence has advanced rapidly in recent years. Large language models can generate and translate text and answer questions. However, these models sometimes produce inaccurate information and depend on their training data. For this reason, it is important to use them responsibly and verify their outputs.

</div>


## rag

| kind | EN | FA |
|---|---|---|
| single5 | 8/8 | 8/8 |
| single20 | 8/8 | 8/8 |
| multihop | 6/6 | 6/6 |
| conflict | 6/6 | 5/6 |
| unanswerable | 6/6 | 6/6 |

Failures (first 12):

- `conflict-fa-1` expected `837`: 289 اعتبار [doc-7]

## longctx

Needle grid (EN, one record among near-identical distractors; cell = found?):

| length | 0% | 25% | 50% | 75% | 100% | 3 needles | recall |
|---|---|---|---|---|---|---|---|
| 1k | ✔ | ✔ | ✔ | ✔ | ✔ | 3/3 | 100% |
| 4k | ✔ | ✔ | ✔ | ✔ | ✔ | 3/3 | 100% |
| 8k | ✔ | ✔ | ✔ | ✔ | ✔ | 3/3 | 100% |
| 16k | ✔ | ✔ | ✔ | ✔ | ✔ | 3/3 | 100% |
| 32k | ✔ | ✔ | ✔ | ✔ | ✔ | 3/3 | 100% |
| 64k | ✔ | ✔ | ✔ | ✔ | ✔ | 3/3 | 100% |
| 128k | ✔ | ✔ | ✔ | ✔ | ✔ | 3/3 | 100% |

Persian needle: 4k ✔, 16k ✔, 32k ✔

## evals

| set | accuracy (95% CI) | hit max_tokens | repetition loops |
|---|---|---|---|
| mmlu_pro | 86.2% (±3.3, n=420) | 1 | 0 |
| gsm8k | 96.8% (±2.3, n=250) | 0 | 0 |
| gmmlu_en | 94.0% (±2.7, n=300) | 0 | 0 |
| gmmlu_fa | 89.7% (±3.5, n=300) | 0 | 0 |

MMLU-Pro by category:

| category | accuracy |
|---|---|
| biology | 27/30 |
| business | 27/30 |
| chemistry | 29/30 |
| computer science | 26/30 |
| economics | 29/30 |
| engineering | 22/30 |
| health | 25/30 |
| history | 22/30 |
| law | 21/30 |
| math | 28/30 |
| other | 30/30 |
| philosophy | 25/30 |
| physics | 27/30 |
| psychology | 24/30 |

## agent

Responses API conformance (what Codex CLI needs):

| check | result | note |
|---|---|---|
| basic | ok | Hello |
| instructions | ok | PINEAPPLE |
| developer_message | ok | MANGO |
| stream_events | ok | 9 events |
| function_call | ok | {'id': 'fc_05f527120ee2bb7d006b1acb7f49ec87d18e2d526ebe349d7f', 'type': 'function_call', 'status': 'completed', 'argumen |
| tool_result_roundtrip | ok | It’s sunny in Paris, currently 23°C. |
| stream_tool_call | ok |  |
| replay_store_false | ok | replayed ['message'] -> Goodbye |
| parallel_tool_calls (optional) | ok | 2 calls |

| task | lang | result | turns | tool calls | malformed | failed cmds | tokens | seconds | detail |
|---|---|---|---|---|---|---|---|---|---|
| code_fix | en | pass | 7 | 6 | 0 | 1 | 40871 | 59.0 |  |
| code_xlsx2csv | en | pass | 5 | 4 | 0 | 1 | 35797 | 45.3 |  |
| pptx_build | en | pass | 14 | 13 | 0 | 1 | 186336 | 174.0 |  |
| pptx_edit | en | pass | 5 | 4 | 0 | 1 | 31145 | 47.6 |  |
| pptx_fa_build | fa | pass | 9 | 8 | 0 | 0 | 67199 | 102.3 |  |
| pptx_notes | en | pass | 9 | 8 | 0 | 1 | 56350 | 99.9 |  |
| pptx_outline | en | pass | 5 | 4 | 0 | 1 | 32008 | 43.4 |  |
| pptx_reorder | en | pass | 5 | 4 | 0 | 1 | 30763 | 43.2 |  |
| xlsx_answer | en | pass | 5 | 4 | 0 | 1 | 35337 | 49.7 |  |
| xlsx_chart | en | pass | 9 | 8 | 0 | 1 | 78562 | 108.2 |  |
| xlsx_clean | en | pass | 6 | 5 | 0 | 2 | 48485 | 74.0 |  |
| xlsx_fa_answer | fa | pass | 5 | 4 | 0 | 1 | 34801 | 46.1 |  |
| xlsx_fa_csv | fa | pass | 5 | 4 | 0 | 1 | 35807 | 48.6 |  |
| xlsx_format | en | pass | 5 | 4 | 0 | 1 | 36025 | 47.5 |  |
| xlsx_formula | en | pass | 5 | 4 | 0 | 1 | 37703 | 49.3 |  |
| xlsx_lookup | en | pass | 6 | 5 | 0 | 1 | 45993 | 78.1 |  |
| xlsx_summary | en | pass | 5 | 4 | 0 | 1 | 35333 | 51.7 |  |

Produced files and full transcripts: `agent/<task>/` in this run's directory.
