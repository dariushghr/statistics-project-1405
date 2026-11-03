"""Build reports/phase1.pdf from the outputs of notebooks/01_phase1_descriptive.ipynb.

Run the notebook first, then:  python src/build_phase1_report.py
Writes reports/phase1/phase1.html and prints it to PDF with headless Google Chrome.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P1 = ROOT / "reports" / "phase1"
TABLES = P1 / "tables"
CHROME_CANDIDATES = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                     "google-chrome", "chromium", "chromium-browser"]
COLS_GROUP = {"n": "n", "mean_SBP": "Mean SBP", "sd_SBP": "SD", "median_SBP": "Median",
              "IQR_SBP": "IQR", "weighted_mean_SBP": "Weighted mean", "mean_DBP": "Mean DBP",
              "pct_high_bp": "% ≥130/80", "mean_age": "Mean age"}
COLS_FREQ = {"n": "n", "percent": "Sample %", "weighted_percent": "Weighted %"}


def table(name: str, headers: dict[str, str], caption: str) -> str:
    df = pd.read_csv(TABLES / f"{name}.csv")[list(headers)]
    head = "".join(f"<th>{h}</th>" for h in headers.values())
    body = "".join("<tr>" + "".join(f"<td>{_fmt(v)}</td>" for v in row) + "</tr>"
                   for row in df.itertuples(index=False))
    return f"<table><caption>{caption}</caption><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def _fmt(v) -> str:
    if isinstance(v, float):
        if pd.isna(v):
            return "—"
        return f"{v:,.0f}" if v.is_integer() and abs(v) > 99 else f"{v:,.2f}".rstrip("0").rstrip(".")
    return f"{v:,}" if isinstance(v, int) else str(v)


def fig(name: str, caption: str) -> str:
    return f'<figure><img src="../../figures/{name}"><figcaption>{caption}</figcaption></figure>'


def build_html(r: dict) -> str:
    q, t, n = r["quality"], r["tables"], r["n_analysis"]
    rv = {row["quantity"]: row for row in t["raw_vs_weighted"]}
    b = {row["bmi_cat"]: row for row in t["sbp_by_bmi"]}
    bnm = {row["bmi_cat"]: row for row in t["sbp_by_bmi_no_meds"]}
    sx = {row["sex"]: row for row in t["sbp_by_sex"]}
    bs = {(row["sex"], row["bmi_cat"]): row for row in t["sbp_by_bmi_sex"]}
    num = {row["variable"]: row for row in t["numeric_summary"]}
    fb = {row["level"]: row for row in t["freq_bmi_cat"]}
    mp = {row["missing_bmi_or_sbp"]: row for row in t["missing_profile"]}
    bmi, sbp = num["BMI (kg/m2)"], num["Systolic BP (mmHg)"]
    flow = t["flow"]

    return f"""<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<title>گزارش فاز اول</title>
<link href="https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;700&display=swap" rel="stylesheet">
<style>
@page {{ size: A4; margin: 18mm 16mm; }}
body {{ font-family: Vazirmatn, Damascus, Tahoma, sans-serif; font-size: 10.5pt; line-height: 1.75; color:#1a1a1a; }}
h1 {{ font-size: 18pt; text-align:center; margin-bottom:2px; }}
.sub {{ text-align:center; color:#555; margin-top:0; }}
h2 {{ break-after: avoid; font-size: 13pt; border-bottom: 1px solid #999; padding-bottom: 2px; margin-top: 22px; }}
table {{ border-collapse: collapse; margin: 8px auto 14px; font-size: 9pt; direction:ltr; page-break-inside: avoid; }}
caption {{ caption-side: top; font-weight:700; padding-bottom:4px; direction: rtl; }}
th, td {{ border-bottom: 1px solid #ccc; padding: 3px 8px; text-align: center; }}
thead th {{ border-bottom: 1.5px solid #333; border-top: 1.5px solid #333; }}
figure {{ text-align:center; margin: 10px 0 16px; page-break-inside: avoid; }}
figure img {{ width: 82%; }}
figcaption {{ font-size: 9pt; color:#444; }}
code {{ direction:ltr; unicode-bidi: embed; font-family: Menlo, monospace; font-size: 9pt; }}
.box {{ background:#f4f6f8; border:1px solid #d5dbe1; border-radius:6px; padding: 8px 12px; }}
ul, ol {{ padding-right: 20px; }}
</style></head><body>

<h1>گزارش فاز اول: شناخت مطالعه، داده و آمار توصیفی</h1>
<p class="sub">شاخص توده‌ی بدنی و فشارخون سیستولیک در بزرگسالان آمریکایی — NHANES 2021–2023 (مسیر الف)</p>

<div class="box"><b>خلاصه.</b> چهار فایل عمومی NHANES دوره‌ی ۲۰۲۱–۲۰۲۳ با شناسه‌ی <code>SEQN</code> ادغام شد و جمعیت تحلیلی شامل
<b>{n:,}</b> بزرگسال ۲۰ سال به بالای معاینه‌شده و غیرباردار با BMI و فشار سیستولیک معتبر تعریف شد. میانه‌ی BMI {bmi['median']} kg/m²
است و {fb['Obese']['percent']}٪ نمونه چاق‌اند (BMI ≥ 30). میانگین فشار سیستولیک {sbp['mean']} mmHg (انحراف معیار {sbp['sd']}) است.
در مقایسه‌ی توصیفی، میانگین فشار سیستولیک از گروه کم‌وزن ({b['Underweight']['mean_SBP']}) به گروه نرمال ({b['Normal']['mean_SBP']})
و اضافه‌وزن ({b['Overweight']['mean_SBP']}) بالا می‌رود ولی بین اضافه‌وزن و چاق ({b['Obese']['mean_SBP']}) تقریباً ثابت است. در مقابل، درصد فشار
اندازه‌گیری‌شده‌ی ≥130/80 به‌طور پیوسته از {b['Underweight']['pct_high_bp']}٪ به {b['Obese']['pct_high_bp']}٪ می‌رسد. مردان در هر گروه BMI به‌جز
کم‌وزن فشار سیستولیک بالاتری دارند. وزن‌دهی سهم افراد ۶۰ سال به بالا را از {rv['% aged 60-80']['unweighted']}٪ به {rv['% aged 60-80']['weighted']}٪ تغییر می‌دهد.</div>

<h2>۱. منشأ داده و سازوکار جمع‌آوری</h2>
<p>NHANES (National Health and Nutrition Examination Survey) پیمایش ملی سلامت و تغذیه‌ی ایالات متحده است که توسط CDC/NCHS اجرا
می‌شود. دوره‌ی مورد استفاده اوت ۲۰۲۱ تا اوت ۲۰۲۳ است (پسوند فایل <code>_L</code>). داده‌ها از دو بخش می‌آیند: <b>مصاحبه‌ی خانگی</b>
(جمعیت‌شناختی و سابقه‌ی فشار خون) و <b>معاینه در مرکز معاینه‌ی سیار (MEC)</b> (قد، وزن و فشار خون). BMI از قد و وزن اندازه‌گیری‌شده
محاسبه شده و خوداظهاری نیست. فشار خون با دستگاه اسیلومتریک و سه بار پشت‌سرهم اندازه‌گیری شده است. داده حاصل یک
<b>پیمایش مقطعی با نمونه‌گیری احتمالی</b> است؛ هیچ مداخله‌ای روی BMI انجام نشده، پس مطالعه‌ی ما <b>مشاهده‌ای</b> است. همه‌ی
فایل‌ها عمومی‌اند و محدودیت دسترسی ندارند.</p>

<h2>۲. واحد مشاهده و ساختار داده (الف۱)</h2>
<p>در همه‌ی فایل‌ها هر ردیف یک <b>شرکت‌کننده</b> است و <code>SEQN</code> شناسه‌ی یکتای اوست ({q['duplicate_SEQN']} شناسه‌ی تکراری). تنها
تکرار در سطح فرد، سه قرائت فشار خون است که در ستون‌های جداگانه ذخیره شده‌اند؛ میانگین قرائت‌های موجود به‌عنوان فشار فرد
به کار رفت. افراد در سطح بالاتر داخل خانوار و واحدهای نمونه‌گیری (PSU) قرار دارند که برای برآورد واریانس در فاز سوم مهم است.
فایل‌ها با <i>left join</i> یک‌به‌یک روی <code>DEMO_L</code> ادغام شدند:</p>
{table("merge_log", {"step": "Step", "rows": "Rows after merge", "file_rows": "Rows in file", "matched_in_DEMO": "Matched in DEMO"}, "جدول ۱. ادغام فایل‌ها با کلید SEQN")}
<p>تعداد ردیف‌ها پس از هر ادغام ثابت ماند و همه‌ی ردیف‌های هر فایل در <code>DEMO_L</code> پیدا شدند. BMI و فشار خون فقط برای
افراد معاینه‌شده و پرسش‌نامه‌ی فشار خون فقط برای افراد ۱۶ سال به بالا وجود دارد؛ به همین دلیل فایل‌ها ردیف کمتری دارند.</p>

<h2>۳. نمونه‌گیری، انتخاب و قابلیت تعمیم (الف۲)</h2>
<p>NHANES از <b>نمونه‌گیری احتمالی چندمرحله‌ای</b> استفاده می‌کند: شهرستان‌ها (PSU)، بخش‌هایی از آن‌ها، خانوارها و در نهایت افراد.
برخی گروه‌ها (سالمندان، سیاه‌پوستان، آسیایی‌تبارها و هیسپانیک‌ها) عمداً <b>بیش‌نمونه‌گیری</b> می‌شوند. پس احتمال انتخاب افراد یکسان
نیست و <b>نمونه‌ی خام نماینده‌ی جمعیت نیست</b>.</p>
<ul>
<li><code>WTMEC2YR</code>: وزن معاینه‌ی MEC. چون BMI و فشار خون هر دو در MEC اندازه‌گیری شده‌اند، این وزن مناسب است. وزن هر فرد
تقریباً تعداد افراد جمعیت را نشان می‌دهد که او نماینده‌شان است؛ معکوس احتمال انتخاب، تعدیل‌شده برای عدم پاسخ و هم‌خوانی
با سرشماری. فردی از گروه بیش‌نمونه‌گیری‌شده وزن کمتری دارد.</li>
<li><code>SDMVSTRA</code> و <code>SDMVPSU</code>: طبقه و PSU مجازی برای برآورد درست خطای معیار (فاز سوم).</li>
</ul>
<p>هیچ فردی در جمعیت تحلیلی وزن صفر ندارد ({q['zero_mec_weight_in_pop']} مورد). با وزن‌دهی، نتایج قابل تعمیم به بزرگسالان غیرنهادی
آمریکا در ۲۰۲۱–۲۰۲۳ هستند، ولی فقط برای <b>توصیف و ارتباط</b>، نه برای ادعای علّی.</p>

<h2>۴. تعریف جمعیت تحلیلی (الف۴)</h2>
{table("flow", {"criterion": "Inclusion criterion", "remaining": "Remaining", "excluded": "Excluded"}, "جدول ۲. جریان انتخاب نمونه")}
<p>سؤال درباره‌ی بزرگسالان است (۲۰ سال به بالا، که برای آن‌ها دسته‌بندی بزرگسالان BMI معتبر است). BMI و فشار خون فقط برای
افراد معاینه‌شده موجود است. زنان باردار ({q['pregnant_excluded']} نفر) حذف شدند چون بارداری هم وزن و هم فشار خون را به‌طور فیزیولوژیک
تغییر می‌دهد. مصرف داروی فشار خون معیار حذف <b>نیست</b>؛ مقایسه‌ها یک بار هم بدون مصرف‌کنندگان دارو گزارش شده‌اند.
بزرگ‌ترین حذف ({flow[2]['excluded']:,} نفر، {100*flow[2]['excluded']/flow[1]['remaining']:.1f}٪ بزرگسالان) مربوط به افرادی است که مصاحبه شده ولی
معاینه نشده‌اند؛ وزن MEC تا حدی این عدم پاسخ را جبران می‌کند.</p>

<h2>۵. طبقه‌بندی متغیرها</h2>
<table><caption>جدول ۳. متغیرهای اصلی، نوع و نقش</caption>
<thead><tr><th>Variable</th><th>NHANES name</th><th>Type</th><th>Role</th><th>Summary / plot</th></tr></thead><tbody>
<tr><td>Systolic BP (mmHg)</td><td>BPXOSY1–3</td><td>Quantitative, continuous</td><td>Response</td><td>Mean, SD, median, IQR; histogram, boxplot</td></tr>
<tr><td>BMI (kg/m²)</td><td>BMXBMI</td><td>Quantitative, continuous</td><td>Main explanatory</td><td>Median, IQR; histogram</td></tr>
<tr><td>BMI category</td><td>derived (18.5 / 25 / 30)</td><td>Ordinal (4 levels)</td><td>Grouping</td><td>Frequency table, boxplot</td></tr>
<tr><td>Sex</td><td>RIAGENDR</td><td>Nominal (binary)</td><td>Effect modifier</td><td>Frequency table</td></tr>
<tr><td>Age (y)</td><td>RIDAGEYR</td><td>Quantitative (top-coded at 80)</td><td>Confounder</td><td>Mean, SD</td></tr>
<tr><td>Age group</td><td>derived</td><td>Ordinal</td><td>Grouping</td><td>Frequency table</td></tr>
<tr><td>Race/ethnicity</td><td>RIDRETH3</td><td>Nominal</td><td>Covariate</td><td>Frequency table</td></tr>
<tr><td>Diastolic BP (mmHg)</td><td>BPXODI1–3</td><td>Quantitative, continuous</td><td>Secondary</td><td>Mean</td></tr>
<tr><td>Measured BP ≥ 130/80</td><td>derived</td><td>Binary</td><td>Secondary response</td><td>Proportion</td></tr>
<tr><td>BP medication</td><td>BPQ150 / BPQ020</td><td>Binary</td><td>Confounder / stratifier</td><td>Frequency table</td></tr>
</tbody></table>
<p>نوع متغیر روش‌های بعدی را تعیین می‌کند. BMI و فشار سیستولیک کمی پیوسته و چوله به راست‌اند، پس هم میانگین و هم میانه گزارش
می‌شوند و برای نمایش توزیع هیستوگرام به کار رفت. دسته‌ی BMI ترتیبی است و فقط فراوانی و مقایسه‌ی گروهی برایش معنا دارد.
برای متغیرهای اسمی (جنس، نژاد) فقط فراوانی و درصد گزارش می‌شود.</p>

<h2>۶. ممیزی کیفیت داده</h2>
{table("missing", {"variable": "Variable", "missing": "Missing", "percent": "%", "of_n": "of n"}, "جدول ۴. داده‌ی گمشده در بزرگسالان معاینه‌شده‌ی غیرباردار")}
{table("missing_profile", {"missing_bmi_or_sbp": "Missing BMI or SBP", "n": "n", "mean_age": "Mean age", "pct_female": "% female"}, "جدول ۵. مقایسه‌ی افراد با و بدون داده‌ی گمشده")}
<ol>
<li><b>داده‌ی گمشده:</b> {flow[4]['excluded'] + flow[5]['excluded']} نفر (۴٫۳٪) BMI یا فشار سیستولیک ندارند. سن آن‌ها با بقیه تقریباً یکسان است
({mp[True]['mean_age']} در برابر {mp[False]['mean_age']}) ولی سهم زنان در آن‌ها بیشتر است ({mp[True]['pct_female']}٪ در برابر {mp[False]['pct_female']}٪). پس گمشدگی
احتمالاً کاملاً تصادفی نیست، ولی چون سهم آن کم است، حذف آن‌ها اثر کوچکی دارد.</li>
<li><b>پرش منطقی در پرسش‌نامه:</b> <code>BPQ150</code> (مصرف دارو) فقط از کسانی پرسیده می‌شود که گفته‌اند فشار خون بالا دارند
(<code>BPQ020=1</code>). در داده‌ی خام ۶۲٪ آن خالی است، ولی برای <code>BPQ020=2</code> منطقاً «دارو مصرف نمی‌کند» است و صفر گذاشته شد.
پس از این اصلاح فقط ۰٫۱٪ گمشده باقی ماند.</li>
<li><b>کدهای ویژه:</b> کد ۷ (امتناع) و ۹ (نمی‌دانم) در <code>BPQ150</code> برای {q['bpq150_refused_or_dk']} نفر دیده شد و به گمشده تبدیل شد.</li>
<li><b>مقادیر حدی:</b> BMI بین {q['bmi_min']} و {q['bmi_max']} است؛ {q['bmi_lt_15']} نفر BMI کمتر از ۱۵ و {q['bmi_ge_60']} نفر BMI ۶۰ یا بیشتر دارند. این مقادیر
نادر ولی از نظر بالینی ممکن‌اند و از اندازه‌گیری مستقیم آمده‌اند، پس حذف نشدند. فشار سیستولیک بین {q['sbp_min']:.0f} و {q['sbp_max']:.0f} mmHg است.
در هیچ فردی دیاستولیک بزرگ‌تر یا مساوی سیستولیک نیست ({q['dbp_ge_sbp']} مورد).</li>
<li><b>تعداد قرائت فشار:</b> {q['sbp_n_readings'].get('3', 0):,} نفر سه، {q['sbp_n_readings'].get('2', 0)} نفر دو و {q['sbp_n_readings'].get('1', 0)} نفر یک قرائت دارند. در {q['sbp_readings_diff_gt_20']} نفر
اختلاف بیشینه و کمینه‌ی قرائت‌ها بیش از ۲۰ mmHg است؛ این رایج است و حذف نشد.</li>
<li><b>سقف‌گذاری سن:</b> سن ۸۰ یعنی «۸۰ یا بیشتر» ({q['age_80_topcoded']} نفر). میانگین سن کمی کم‌برآورد است.</li>
<li><b>تکرار:</b> هیچ ردیف یا شناسه‌ی تکراری وجود ندارد.</li>
</ol>

<h2>۷. جدول‌های فراوانی و توزیع تجربی</h2>
{table("freq_bmi_cat", {"level": "BMI category", **COLS_FREQ}, "جدول ۶. دسته‌های BMI")}
{table("freq_sex", {"level": "Sex", **COLS_FREQ}, "جدول ۷. جنس")}
{table("freq_age_grp", {"level": "Age group", **COLS_FREQ}, "جدول ۸. گروه سنی")}
{table("freq_race", {"level": "Race/ethnicity", **COLS_FREQ}, "جدول ۹. نژاد/قومیت")}
{table("freq_bp_med", {"level": "Taking BP medication", **COLS_FREQ}, "جدول ۱۰. مصرف داروی فشار خون")}
<p><b>الگوها:</b> حدود سه‌چهارم نمونه اضافه‌وزن یا چاق‌اند و چاقی شایع‌ترین دسته است ({fb['Obese']['percent']}٪). گروه کم‌وزن فقط
{fb['Underweight']['n']} نفر است؛ میانگین‌های این گروه ناپایدارند و باید با احتیاط تفسیر شوند. وزن‌دهی سهم دسته‌های BMI را تقریباً
تغییر نمی‌دهد، ولی سهم سالمندان را از ۴۶٪ به ۳۱٪ کاهش می‌دهد؛ یعنی سالمندان بیش‌نمونه‌گیری شده‌اند.</p>

<h2>۸. مرکز و پراکندگی</h2>
{table("numeric_summary", {"variable": "Variable", "n": "n", "mean": "Mean", "sd": "SD", "median": "Median", "Q1": "Q1", "Q3": "Q3", "IQR": "IQR", "min": "Min", "max": "Max", "skew": "Skew"}, "جدول ۱۱. خلاصه‌ی متغیرهای کمی (نمونه‌ی وزن‌دهی‌نشده)")}
<ul>
<li><b>BMI:</b> چولگی به راست ({bmi['skew']}) دارد و میانگین ({bmi['mean']}) از میانه ({bmi['median']}) بزرگ‌تر است. میانه و IQR ({bmi['IQR']}) برای
توصیف فرد معمولی مناسب‌ترند چون به BMIهای بسیار بالا حساس نیستند.</li>
<li><b>فشار سیستولیک:</b> چولگی به راست ({sbp['skew']}) دارد؛ میانگین {sbp['mean']} و میانه {sbp['median']}. هر دو گزارش می‌شوند: میانه برای
توصیف، و میانگین و انحراف معیار برای روش‌های فاز سوم و چهارم (مقایسه‌ی میانگین و رگرسیون).</li>
<li><b>سن:</b> کمی چوله به چپ است و به دلیل سقف ۸۰، بیشینه و میانگین آن دقیق نیست. برای متغیرهای اسمی میانگین و انحراف معیار معنا ندارد.</li>
</ul>

<h2>۹. مصورسازی</h2>
{fig("fig1_bmi_hist.png", "نمودار ۱. توزیع BMI با مرزهای دسته‌بندی؛ چولگی به راست و تمرکز بین ۲۵ تا ۳۵.")}
{fig("fig2_sbp_hist.png", "نمودار ۲. توزیع فشار سیستولیک با میانگین و میانه؛ چولگی به راست.")}
{fig("fig3_sbp_by_bmi_sex_box.png", "نمودار ۳. فشار سیستولیک بر حسب دسته‌ی BMI و جنس. همپوشانی جعبه‌ها زیاد است؛ مردان در دسته‌های نرمال تا چاق بالاترند.")}
{fig("fig4_bmi_sbp_hexbin.png", "نمودار ۴. نمودار شش‌ضلعی BMI و فشار سیستولیک به‌جای نمودار پراکنش (برای جلوگیری از هم‌پوشانی ۵۷۰۰ نقطه)، همراه با میانگین فشار در بازه‌های BMI به تفکیک جنس.")}
{fig("fig5_sbp_by_age_sex.png", "نمودار ۵. میانگین فشار سیستولیک بر حسب سن و جنس. محور از ۱۰۰ شروع می‌شود (در عنوان ذکر شده).")}
{fig("fig6_bmi_raw_vs_weighted.png", "نمودار ۶. سهم دسته‌های BMI در نمونه و پس از وزن‌دهی.")}

<h2>۱۰. مقایسه‌ی توصیفی اولیه</h2>
{table("sbp_by_bmi", {"bmi_cat": "BMI category", **COLS_GROUP}, "جدول ۱۲. فشار سیستولیک بر حسب دسته‌ی BMI")}
{table("sbp_by_bmi_sex", {"sex": "Sex", "bmi_cat": "BMI category", **COLS_GROUP}, "جدول ۱۳. فشار سیستولیک بر حسب جنس و دسته‌ی BMI")}
{table("sbp_by_bmi_no_meds", {"bmi_cat": "BMI category", **COLS_GROUP}, "جدول ۱۴. همان مقایسه در افرادی که داروی فشار خون مصرف نمی‌کنند")}
<ol>
<li><b>الگوی BMI:</b> میانگین فشار سیستولیک از کم‌وزن ({b['Underweight']['mean_SBP']}) تا اضافه‌وزن ({b['Overweight']['mean_SBP']}) بالا می‌رود ولی
بین اضافه‌وزن و چاق ({b['Obese']['mean_SBP']}) تقریباً تغییر نمی‌کند. با وزن‌دهی، روند صعودی تا چاق ادامه دارد
({b['Normal']['weighted_mean_SBP']}، {b['Overweight']['weighted_mean_SBP']}، {b['Obese']['weighted_mean_SBP']}). در افراد بدون دارو هم همین الگو دیده می‌شود.</li>
<li><b>شاخص دودویی و فشار دیاستولیک:</b> درصد فشار ≥130/80 با BMI به‌طور پیوسته بالا می‌رود ({b['Normal']['pct_high_bp']}٪ در نرمال در برابر
{b['Obese']['pct_high_bp']}٪ در چاق)، و میانگین دیاستولیک هم از {b['Normal']['mean_DBP']} به {b['Obese']['mean_DBP']} می‌رسد. پس بخشی از رابطه‌ی BMI با فشار
خون در دیاستولیک دیده می‌شود، نه فقط سیستولیک. این نکته در انتخاب پاسخ برای فازهای بعد مهم است.</li>
<li><b>جنس:</b> میانگین فشار سیستولیک مردان ({sx['Male']['mean_SBP']}) از زنان ({sx['Female']['mean_SBP']}) بیشتر است. در زنان فشار از نرمال
({bs[('Female','Normal')]['mean_SBP']}) به چاق ({bs[('Female','Obese')]['mean_SBP']}) حدود {bs[('Female','Obese')]['mean_SBP'] - bs[('Female','Normal')]['mean_SBP']:.1f} mmHg بالا می‌رود، ولی در مردان تقریباً
ثابت است ({bs[('Male','Normal')]['mean_SBP']} تا {bs[('Male','Obese')]['mean_SBP']}). این نشانه‌ی توصیفی از تفاوت رابطه در دو جنس است که در فازهای بعد بررسی می‌شود.</li>
<li><b>سن:</b> سن قوی‌ترین الگو را با فشار دارد (نمودار ۵) و میانگین سن دسته‌های BMI کمی متفاوت است. پس مقایسه‌ی خام BMI
ممکن است با سن مخدوش شود.</li>
<li>تفاوت‌های بین گروه‌ها (چند mmHg) در برابر انحراف معیار درون‌گروهی (حدود ۱۸ mmHg) کوچک‌اند. این مقایسه فقط توصیفی است و هیچ
آزمون، فاصله‌ی اطمینان یا ادعای استنباطی مطرح نمی‌شود.</li>
</ol>

<h2>۱۱. مقایسه‌ی خلاصه‌ی خام و وزن‌دار (الف۳)</h2>
{table("raw_vs_weighted", {"quantity": "Quantity", "unweighted": "Unweighted", "weighted": "Weighted (WTMEC2YR)", "difference": "Weighted − unweighted"}, "جدول ۱۵. خلاصه‌های خام در برابر وزن‌دار")}
<p>میانگین وزن‌دار با فرمول Σwᵢxᵢ / Σwᵢ محاسبه شد. بزرگ‌ترین تفاوت در سهم افراد ۶۰ سال به بالاست
({rv['% aged 60-80']['unweighted']}٪ در برابر {rv['% aged 60-80']['weighted']}٪): سالمندان بیش‌نمونه‌گیری شده‌اند، پس هر سالمند در نمونه نماینده‌ی
تعداد کمتری از جمعیت است. کمیت‌های وابسته به سن، مثل میانگین فشار سیستولیک ({rv['Mean systolic BP (mmHg)']['unweighted']} در برابر
{rv['Mean systolic BP (mmHg)']['weighted']}) و مصرف دارو ({rv['% taking BP medication']['unweighted']}٪ در برابر {rv['% taking BP medication']['weighted']}٪)، در برآورد وزن‌دار
کمترند. BMI با سن رابطه‌ی ضعیفی دارد و میانگین آن تقریباً تغییر نمی‌کند ({rv['Mean BMI (kg/m2)']['unweighted']} در برابر {rv['Mean BMI (kg/m2)']['weighted']}).
نتیجه: میانگین خام فشار خون برآوردی رو به بالا از میانگین جمعیت است. خطای معیار درست این برآوردها در فاز سوم با طبقه و PSU محاسبه می‌شود.</p>

<h2>۱۲. نهایی‌کردن سؤال آماری</h2>
<div class="box">در بزرگسالان ۲۰ سال به بالای غیرباردار جمعیت غیرنهادی ایالات متحده (NHANES 2021–2023، وزن MEC)، شاخص توده‌ی بدنی با
فشار خون سیستولیک اندازه‌گیری‌شده چه رابطه‌ای دارد، آیا این رابطه در مردان و زنان متفاوت است، و پس از در نظر گرفتن سن و مصرف
داروی فشار خون چگونه تغییر می‌کند؟</div>
<p>نسبت به کارت اولیه سه تغییر داده شد: (۱) زنان باردار به‌طور صریح حذف شدند؛ (۲) سن و مصرف داروی فشار خون (فایل <code>BPQ_L</code>)
به‌عنوان متغیرهای مخدوش‌کننده اضافه شدند، چون {rv['% taking BP medication']['unweighted']}٪ نمونه دارو مصرف می‌کنند و سن قوی‌ترین الگو را با
فشار دارد؛ (۳) فشار دیاستولیک و شاخص دودویی ≥130/80 به‌عنوان پاسخ ثانوی نگه داشته می‌شوند، چون الگوی BMI در آن‌ها روشن‌تر است.
داده برای پاسخ مناسب است: BMI و فشار هر دو عینی و استاندارد اندازه‌گیری شده‌اند، ۹۶٪ بزرگسالان معاینه‌شده هر دو را دارند، حجم نمونه در
هر جنس و دسته‌ی BMI به‌جز کم‌وزن بزرگ است، و وزن‌ها و طرح نمونه تعمیم به جمعیت را ممکن می‌کنند. محدودیت اصلی طرح مقطعی است
که اجازه‌ی نتیجه‌گیری علّی نمی‌دهد.</p>

<h2>بازتولیدپذیری</h2>
<p>همه‌ی اعداد، جدول‌ها و نمودارها با اجرای <code>notebooks/01_phase1_descriptive.ipynb</code> از فایل‌های خام بازتولید می‌شوند
(دریافت فایل‌ها: <code>scripts/download_data.sh</code>). این گزارش با <code>python src/build_phase1_report.py</code> ساخته می‌شود.</p>
</body></html>"""


def main() -> None:
    results = json.loads((P1 / "results.json").read_text())
    html_path = P1 / "phase1.html"
    html_path.write_text(build_html(results), encoding="utf-8")
    chrome = next((c for c in CHROME_CANDIDATES if Path(c).exists() or shutil.which(c)), None)
    if chrome is None:
        raise SystemExit(f"Chrome not found; open {html_path} and print to PDF manually.")
    pdf = ROOT / "reports" / "phase1.pdf"
    subprocess.run([chrome, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--virtual-time-budget=10000", f"--print-to-pdf={pdf}", html_path.as_uri()],
                   check=True, capture_output=True)
    print(f"wrote {pdf}")


if __name__ == "__main__":
    main()
