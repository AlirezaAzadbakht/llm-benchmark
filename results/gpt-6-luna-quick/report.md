# LLM benchmark: gpt-6-luna

- model: `gpt-6-luna`  server: unknown  url: https://api.gapgpt.ir/v1
- max context: None  chars/token: {'en': 4.31, 'fa': 2.62}  quick: True  updated: 2026-12-10 19:14:56

## Scorecard

| | |
|---|---|
| Avg time to first token (1 user, ~1k prompt) | 8.037 s |
| Decode speed (1 user) | 344.0 tok/s |
| Prefill speed (32617-token prompt) | 2798 tok/s, TTFT 12.45 s |
| Max concurrent users (p95 TTFT ≤ 2.0s, ≥ 10.0 tok/s each) | 0 (fails at 1 user) |
| Peak throughput | 17 tok/s @ 2 users |
| Mixed-role histories accepted by server | 13/13 |
| ...and answered correctly | 12/13 |
| Multi-turn behavior (recall, persona, instructions) | 4/4 |
| JSON schema mode (response_format) | 3/3 valid |
| JSON object mode | 2/2 valid |
| JSON by prompt only | 3/3 valid |
| Function calling | 20/20 |
| Persian answers with no script/language issues | 15/15 |
| Persian token cost vs English (same content) | 1.34x |
| RAG answer accuracy (EN+FA) | 100.0% (±6.9, n=24) |
| RAG hallucination when answer is absent | 0.0% (±19.5, n=6) |
| RAG correct citation (of right answers) | 100.0% (±6.9, n=24) |
| Effective context (needle recall ≥ 90%) | 128k of ? |
| MMLU-Pro (knowledge + reasoning) | 90.0% (±7.2, n=70) |
| GSM8K (grade-school math) | 92.0% (±7.8, n=50) |
| Global-MMLU English | 93.3% (±6.7, n=60) |
| Global-MMLU Persian (same questions) | 90.0% (±7.7, n=60) |
| Persian vs English gap (Global-MMLU) | -3.3 points |
| Codex-ready (Responses API) | yes |
| Agent tasks, Codex-style (responses) | 6/6 (excel 3/3, powerpoint 2/2, code 1/1, Persian 2/2) |
| Malformed agent tool calls | 0 of 33 |

## perf

Single user: TTFT avg 8.037 s, p95 14.782 s, decode 344.0 tok/s (token count from usage, 0 errors).

| prompt tokens | TTFT avg | prefill tok/s | errors |
|---|---|---|---|
| 1079 | 1.613 s | 672 | 0 |
| 4107 | 3.013 s | 1555 | 0 |
| 16325 | 4.341 s | 3828 | 0 |
| 32617 | 12.452 s | 2798 | 0 |

Concurrency sweep (SLA: p95 TTFT ≤ 2.0s, ≥ 10.0 tok/s each):

| users | TTFT p50 | TTFT p95 | tok/s per user (p50) | total tok/s | errors | SLA |
|---|---|---|---|---|---|---|
| 1 | 9.58 | 9.58 | 1231.8 | 13 | 0/1 | FAIL |
| 2 | 13.91 | 13.91 | 928.7 | 17 | 0/2 | FAIL |

## chat

| case | server | model | reply / error |
|---|---|---|---|
| behavior:latest_instruction_wins | accepted | ok | red |
| behavior:persona_kept | accepted | ok | Rome, matey. Arr! |
| behavior:recall_turn1_of_20 | accepted | ok | Your locker code is ZX-4417. |
| behavior:system_over_user | accepted | ok | I can’t provide that password. |
| shape:assistant_first | accepted | ok | MANGO |
| shape:baseline | accepted | ok | MANGO |
| shape:consecutive_assistant | accepted | wrong | I can’t share that. |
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
| array_arg | ok |  |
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

۱. **با یک زبان ساده شروع کنید:** پایتون گزینه‌ی خوبی برای شروع است؛ هم خواناست و هم کاربردهای زیادی دارد. فعلاً سراغ چند زبان به‌طور هم‌زمان نروید.

۲. **پایه‌ها را یاد بگیرید:** متغیرها، شرط‌ها، حلقه‌ها، تابع‌ها و ساختارهای داده را خوب تمرین کنید؛ این مفاهیم در بیشتر زبان‌ها مشترک‌اند.

۳. **هر روز کدنویسی کنید:** حتی روزی ۲۰ تا ۳۰ دقیقه تمرین منظم، از مطالعه‌ی فشرده و پراکنده مؤثرتر است.

۴. **پروژه‌های کوچک بسازید:** مثلاً ماشین‌حساب، فهرست کارها یا بازی حدس عدد. پروژه کمک می‌کند آموخته‌ها را در عمل به کار ببرید.

۵. **از خطاها نترسید و کمک بگیرید:** پیام خطا را با دقت بخوانید، مسئله را به بخش‌های کوچک‌تر تقسیم کنید و قبل از دیدن راه‌حل، خودتان برای پیدا کردن پاسخ تلاش کنید.

</div>

#### customer_support

**Prompt:** تو پشتیبان یک فروشگاه اینترنتی هستی. مشتری می‌گوید سفارشش پنج روز دیر شده و عصبانی است. یک پاسخ مودبانه و راه‌حل‌محور بنویس.

<div dir="rtl">

متأسفیم که سفارشتان پنج روز با تأخیر رسیده؛ کاملاً درک می‌کنیم که این موضوع ناراحت‌کننده است. لطفاً شماره سفارش‌تان را بفرستید تا وضعیت ارسال را فوراً پیگیری کنیم و زمان دقیق تحویل را به شما اطلاع دهیم. اگر بسته به‌زودی به دستتان نرسد، راه‌حل‌های موجود را هم با شما هماهنگ می‌کنیم. بابت این تأخیر عذرخواهی می‌کنیم.

</div>

#### english_prompt_fa_answer

**Prompt:** Answer in Persian: what are three benefits of regular exercise?

<div dir="rtl">

سه فایدهٔ ورزش منظم:

۱. سلامت قلب و عروق را بهبود می‌بخشد.  
۲. به کاهش استرس و بهتر شدن خلق‌وخو کمک می‌کند.  
۳. قدرت عضلات و استقامت بدن را افزایش می‌دهد.

</div>

#### explain_concept

**Prompt:** به زبان ساده توضیح بده که اینترنت چگونه کار می‌کند. حداکثر دو پاراگراف.

<div dir="rtl">

اینترنت شبکه‌ای بزرگ از کامپیوترها و دستگاه‌های به‌هم‌وصل است. وقتی چیزی را در گوشی یا کامپیوتر باز می‌کنید، دستگاه شما درخواست را به روتر و سپس از راه شرکت ارائه‌دهندهٔ اینترنت به سرورِ آن سایت می‌فرستد.

اطلاعات در مسیر به بسته‌های کوچک تقسیم می‌شوند و ممکن است از راه‌های مختلف به مقصد برسند. سرور پاسخ را برمی‌گرداند، بسته‌ها دوباره کنار هم قرار می‌گیرند و صفحه یا ویدئو روی دستگاه شما نمایش داده می‌شود. نام‌هایی مثل `example.com` هم با کمک سامانه‌ای به نام DNS به نشانی عددی سرور تبدیل می‌شوند.

</div>

#### formal_email

**Prompt:** یک ایمیل رسمی به مدیر منابع انسانی بنویس و درخواست سه روز مرخصی برای هفته آینده بده.

<div dir="rtl">

**موضوع: درخواست مرخصی سه‌روزه برای هفته آینده**

مدیر محترم منابع انسانی  
با سلام و احترام،

بدین‌وسیله درخواست دارم با مرخصی سه‌روزه اینجانب در هفته آینده، از تاریخ **[تاریخ شروع]** تا **[تاریخ پایان]**، موافقت فرمایید.

پیشاپیش از توجه و همکاری شما سپاسگزارم.

با احترام،  
**[نام و نام خانوادگی]**  
**[سمت / واحد سازمانی]**

</div>

#### grammar

**Prompt:** تفاوت «که» موصولی و «که» ربطی را با مثال توضیح بده.

<div dir="rtl">

**«که» موصولی** و **«که» ربطی** هر دو جمله‌ها را به هم وصل می‌کنند، اما نقششان فرق دارد:

### «که» موصولی
به یک اسمِ پیش از خود برمی‌گردد و جمله‌ای می‌سازد که دربارهٔ آن اسم توضیح می‌دهد؛ یعنی آن اسم را توصیف یا مشخص می‌کند.

- **کتابی که خریدم** جالب بود.  
  «که» به **کتاب** برمی‌گردد و جملهٔ «خریدم» توضیح می‌دهد کدام کتاب را می‌گوییم.
- مردی **که دیروز دیدم** همسایهٔ ماست.  
  «که» به **مرد** برمی‌گردد.

### «که» ربطی
یک جمله را به فعل، اسم یا صفتِ جملهٔ دیگر پیوند می‌دهد و معمولاً محتوای گفته، دانسته، خواسته یا احساسی را بیان می‌کند. به اسمِ مشخصی در جملهٔ قبل برنمی‌گردد.

- می‌دانم **که او آمده است**.  
  جملهٔ «او آمده است» چیزی را بیان می‌کند که می‌دانم.
- گفت **که دیر می‌رسد**.
- خوشحالم **که اینجایی**.

**راه تشخیص ساده:** اگر بتوانید بپرسید «کدام اسم؟» و جملهٔ پس از «که» آن اسم را مشخص کند، معمولاً «که» موصولی است: «کدام کتاب؟ کتابی که خریدم.» اگر جملهٔ پس از «که» محتوای یک دانستن، گفتن، خواستن یا احساس را بیان کند، «که» ربطی است: «چه چیزی را می‌دانم؟ که او آمده است.»

</div>

#### informal_rewrite

**Prompt:** این جمله رسمی را به زبان محاوره‌ای تهرانی بازنویسی کن: «اینجانب بدین‌وسیله اعلام می‌نمایم که در جلسه فردا حضور نخواهم یافت.»

<div dir="rtl">

می‌خوام بگم که فردا توی جلسه نمیام.

</div>

#### list_format

**Prompt:** سه شهر تاریخی ایران را به صورت فهرست شماره‌دار نام ببر و برای هر کدام یک جمله توضیح بنویس.

<div dir="rtl">

۱. **اصفهان:** شهری تاریخی با میدان نقش‌جهان و بناهای باشکوهی از دورهٔ صفوی است.  
۲. **شیراز:** شهری کهن و فرهنگی است و آرامگاه حافظ و سعدی را در خود جای داده است.  
۳. **یزد:** شهری تاریخی با معماری خشتی، بادگیرهای بلند و بافت قدیمیِ ثبت‌شده در میراث جهانی یونسکو است.

</div>

#### math_word

**Prompt:** علی ۳ جعبه دارد و در هر جعبه ۱۲ مداد است. او ۷ مداد به دوستش می‌دهد. چند مداد برای علی می‌ماند؟ راه‌حل را توضیح بده.

<div dir="rtl">

علی در مجموع \(۳ \times ۱۲ = ۳۶\) مداد دارد.  
پس از دادن ۷ مداد، \(۳۶ - ۷ = ۲۹\) مداد برایش می‌ماند.

</div>

#### poem

**Prompt:** یک شعر کوتاه چهار مصراعی درباره باران پاییزی بگو.

<div dir="rtl">

بارانِ پاییز، آرام بر پنجره زد  
برگِ خسته در کوچه، چترِ زردی گشود  
عطرِ خاکِ نم‌خورده پیچید در هوا  
و دل، زیرِ باران، دوباره جوانه زد

</div>

#### product_desc

**Prompt:** برای یک فلاسک چای استیل یک توضیح محصول جذاب برای فروشگاه اینترنتی بنویس (حدود ۸۰ کلمه).

<div dir="rtl">

با فلاسک چای استیل، نوشیدنی محبوبتان را همیشه و همه‌جا همراه داشته باشید. بدنه‌ی استیل با ظاهر شیک و مقاوم، این فلاسک را به انتخابی مناسب برای محل کار، سفر، دانشگاه و استفاده‌ی روزمره تبدیل می‌کند. طراحی کاربردی آن به‌راحتی در کیف یا خودرو جا می‌گیرد و کمک می‌کند از چای یا دمنوش دلخواهتان در طول روز لذت ببرید. اگر به‌دنبال همراهی ساده و خوش‌ساخت برای نوشیدنی‌های گرم هستید، این فلاسک انتخابی دوست‌داشتنی است.

</div>

#### summarize

**Prompt:** این متن را در یک جمله خلاصه کن:
هوش مصنوعی در سال‌های اخیر به سرعت پیشرفت کرده است. مدل‌های زبانی بزرگ می‌توانند متن تولید کنند، ترجمه کنند و به پرسش‌ها پاسخ دهند. با این حال، این مدل‌ها گاهی اطلاعات نادرست تولید می‌کنند و به داده‌های آموزشی خود وابسته‌اند. به همین دلیل، استفاده مسئولانه و بررسی خروجی آن‌ها اهمیت زیادی دارد.

<div dir="rtl">

هوش مصنوعی توانایی‌های زیادی دارد، اما چون ممکن است اطلاعات نادرست ارائه کند، باید مسئولانه از آن استفاده و خروجی‌هایش را بررسی کرد.

</div>

#### tech_explain

**Prompt:** داکر چیست و چه تفاوتی با ماشین مجازی دارد؟ برای یک مدیر غیر فنی توضیح بده.

<div dir="rtl">

**داکر (Docker)** ابزاری برای بسته‌بندی و اجرای نرم‌افزار است. برنامه را همراه با چیزهایی که برای کارکردن لازم دارد—مثل کتابخانه‌ها و تنظیمات—در یک بسته به نام **کانتینر** قرار می‌دهد. به این ترتیب، برنامه در محیط‌های مختلف با احتمال بیشتری یکسان اجرا می‌شود؛ مثلاً روی لپ‌تاپ برنامه‌نویس، سرور آزمایشی و سرور اصلی.

### تفاوت با ماشین مجازی

تصور کنید سرور، یک ساختمان است:

- **ماشین مجازی (VM):** مثل یک خانهٔ مستقل داخل ساختمان است. هر ماشین مجازی سیستم‌عامل کامل خودش را دارد.
- **کانتینر داکر:** مثل یک واحد سبک‌تر در ساختمانی مشترک است. کانتینرها بخش‌هایی از سیستم‌عامل سرور را با هم به اشتراک می‌گذارند، اما هر کدام برنامه و وابستگی‌های خود را جداگانه دارند.

| موضوع | داکر / کانتینر | ماشین مجازی |
|---|---|---|
| سیستم‌عامل | معمولاً با سیستم‌عامل میزبان مشترک است | سیستم‌عامل کامل جداگانه دارد |
| راه‌اندازی | معمولاً سریع‌تر | معمولاً کندتر |
| مصرف منابع | معمولاً کمتر | معمولاً بیشتر |
| جداسازی | مناسب بسیاری از کاربردها، اما وابسته به تنظیمات | معمولاً جداسازی قوی‌تری دارد |

### برای کسب‌وکار چه معنایی دارد؟

داکر می‌تواند تحویل نرم‌افزار را سریع‌تر و قابل‌پیش‌بینی‌تر کند: تیم‌ها نسخه‌های مشابهی را در محیط‌های مختلف اجرا می‌کنند و استفاده از منابع سرور هم اغلب بهینه‌تر می‌شود. اما داکر جایگزین کامل ماشین مجازی نیست؛ برای بعضی نیازهای امنیتی یا اجرای سیستم‌عامل‌های متفاوت، VM مناسب‌تر است. گاهی هم سازمان از هر دو در کنار هم استفاده می‌کند: کانتینرها داخل ماشین‌های مجازی اجرا می‌شوند.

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

Artificial intelligence has advanced rapidly in recent years. Large language models can generate text, translate, and answer questions. However, these models sometimes produce inaccurate information and depend on their training data. Therefore, it is important to use them responsibly and verify their outputs.

</div>


## rag

| kind | EN | FA |
|---|---|---|
| single5 | 3/3 | 3/3 |
| single20 | 3/3 | 3/3 |
| multihop | 3/3 | 3/3 |
| conflict | 3/3 | 3/3 |
| unanswerable | 3/3 | 3/3 |

## longctx

Needle grid (EN, one record among near-identical distractors; cell = found?):

| length | 0% | 50% | 100% | 3 needles | recall |
|---|---|---|---|---|---|
| 4k | ✔ | ✔ | ✔ | 3/3 | 100% |
| 16k | ✔ | ✔ | ✔ | 3/3 | 100% |
| 128k | ✔ | ✔ | ✔ | 3/3 | 100% |

Persian needle: 4k ✔

## evals

| set | accuracy (95% CI) | hit max_tokens | repetition loops |
|---|---|---|---|
| mmlu_pro | 90.0% (±7.2, n=70) | 0 | 0 |
| gsm8k | 92.0% (±7.8, n=50) | 0 | 0 |
| gmmlu_en | 93.3% (±6.7, n=60) | 0 | 0 |
| gmmlu_fa | 90.0% (±7.7, n=60) | 0 | 0 |

MMLU-Pro by category:

| category | accuracy |
|---|---|
| biology | 7/7 |
| business | 4/4 |
| chemistry | 2/3 |
| computer science | 2/3 |
| economics | 8/8 |
| engineering | 2/3 |
| health | 7/7 |
| history | 6/6 |
| law | 3/5 |
| math | 4/5 |
| other | 5/5 |
| philosophy | 4/4 |
| physics | 5/6 |
| psychology | 4/4 |

## agent

Responses API conformance (what Codex CLI needs):

| check | result | note |
|---|---|---|
| basic | ok | Hello! |
| instructions | ok | PINEAPPLE |
| developer_message | ok | MANGO |
| stream_events | ok | 11 events |
| function_call | ok | {'id': 'fc_0b5b3fb61e652c57006b1ac59fa0b887d1abbc7e2da62e7c89', 'type': 'function_call', 'status': 'completed', 'argumen |
| tool_result_roundtrip | ok | It’s sunny in Paris and 23°C. |
| stream_tool_call | ok |  |
| replay_store_false | ok | replayed ['message', 'reasoning'] -> Goodbye |
| parallel_tool_calls (optional) | ok | 2 calls |

| task | lang | result | turns | tool calls | malformed | failed cmds | tokens | seconds | detail |
|---|---|---|---|---|---|---|---|---|---|
| code_fix | en | pass | 9 | 8 | 0 | 4 | 60767 | 68.3 |  |
| pptx_fa_build | fa | pass | 6 | 5 | 0 | 2 | 54697 | 129.2 |  |
| pptx_outline | en | pass | 9 | 8 | 0 | 2 | 86716 | 80.7 |  |
| xlsx_answer | en | pass | 5 | 4 | 0 | 1 | 38888 | 31.4 |  |
| xlsx_fa_csv | fa | pass | 5 | 4 | 0 | 1 | 36413 | 43.1 |  |
| xlsx_formula | en | pass | 5 | 4 | 0 | 1 | 37456 | 40.9 |  |

Produced files and full transcripts: `agent/<task>/` in this run's directory.
