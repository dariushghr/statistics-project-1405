"""Build the phase 2 LaTeX report from the outputs of notebooks/02_phase2_probability.ipynb.

Run the notebook first, then:  python src/build_phase2_report.py
Writes reports/phase2/phase2.tex and compiles it to reports/phase2.pdf with XeLaTeX
(tectonic, xelatex or latexmk, whichever is installed). Needs the xepersian package.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P2 = ROOT / "reports" / "phase2"
TABLES = P2 / "tables"


def f(x, nd=3) -> str:
    return f"{x:.{nd}f}"


def pct(x, nd=1) -> str:
    return f"{100 * x:.{nd}f}"


def esc(v) -> str:
    """Format one table cell for an LTR (latin) tabular."""
    if isinstance(v, float):
        if pd.isna(v):
            return "--"
        return f"{v:,.0f}" if v.is_integer() and abs(v) >= 1000 else f"{v:.4g}" if abs(v) < 1 else f"{v:,.3f}".rstrip("0").rstrip(".")
    s = str(v)
    if "$" in s:  # already LaTeX (from PROB_LABELS)
        return s
    for a, b in [("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("_", r"\_"), ("#", r"\#"),
                 (">=", r"$\geq$"), ("<=", r"$\leq$"), ("≥", r"$\geq$"), ("<", r"$<$"), (">", r"$>$")]:
        s = s.replace(a, b)
    return s


def table(name: str, cols: dict[str, str], caption: str, label: str, rename: dict | None = None) -> str:
    df = pd.read_csv(TABLES / f"{name}.csv")[list(cols)]
    if rename:
        df = df.replace(rename)
    spec = "l" + "r" * (len(cols) - 1)
    head = " & ".join(cols.values()) + r" \\"
    body = "\n".join(" & ".join(esc(v) for v in row) + r" \\" for row in df.itertuples(index=False))
    return (f"\\begin{{table}}[H]\n\\centering\n\\caption{{{caption}}}\\label{{{label}}}\n"
            f"\\begin{{latin}}\\small\n\\begin{{tabular}}{{{spec}}}\n\\toprule\n{head}\n\\midrule\n{body}\n"
            f"\\bottomrule\n\\end{{tabular}}\n\\end{{latin}}\n\\end{{table}}\n")


def figure(name: str, caption: str, label: str, width: str = "0.95") -> str:
    return (f"\\begin{{figure}}[H]\n\\centering\n\\includegraphics[width={width}\\textwidth]{{../../figures/{name}}}\n"
            f"\\caption{{{caption}}}\\label{{{label}}}\n\\end{{figure}}\n")


# P(...) labels in the CSVs -> math, used in the independence and weighted tables
PROB_LABELS = {
    "P(H)": r"$P(H)$", "P(H_m) measured only": r"$P(H_m)$", "P(O)": r"$P(O)$",
    "P(H|O)": r"$P(H\mid O)$", "P(H|not O)": r"$P(H\mid O^c)$", "P(H|M)": r"$P(H\mid M)$",
    "P(H|F)": r"$P(H\mid M^c)$", "P(H|age 20-39)": r"$P(H\mid \text{age }20\text{--}39)$",
    "P(H|age 60-80)": r"$P(H\mid \text{age }60\text{--}80)$", "P(age 60-80)": r"$P(\text{age }60\text{--}80)$",
    "H, O": r"$H, O$", "H, M": r"$H, M$", "O, M": r"$O, M$",
    "Binomial(20, p_hat)": r"Bin$(20,\hat p)$", "not O": r"$O^c$", "O": r"$O$",
}

PREAMBLE = r"""\documentclass[11pt,a4paper]{article}
\usepackage[margin=2.2cm]{geometry}
\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{float}
\usepackage{caption}
\captionsetup{font=small,labelfont=bf}
\usepackage[hidelinks]{hyperref}
\usepackage{xepersian}
% Persian font: first one installed on the machine is used
\IfFontExistsTF{Vazirmatn}{\settextfont{Vazirmatn}}{%
  \IfFontExistsTF{XB Niloofar}{\settextfont{XB Niloofar}}{%
    \IfFontExistsTF{Arial Unicode MS}{\settextfont{Arial Unicode MS}}{\settextfont{Geeza Pro}}}}
\setlatintextfont[Extension=.otf,UprightFont=*-regular,BoldFont=*-bold,ItalicFont=*-italic,BoldItalicFont=*-bolditalic]{lmroman10}
\renewcommand{\baselinestretch}{1.3}
\setlength{\emergencystretch}{3em}
"""


# Decimal points in Persian (RTL) text must use the Arabic decimal separator, otherwise
# xepersian reorders the digits. Math, latin blocks and \\includegraphics keep ".".
PROTECTED = re.compile(r"(\$\$.*?\$\$|\$.*?\$|\\\[.*?\\\]|\\begin\{latin\}.*?\\end\{latin\}|\\includegraphics\[[^]]*\]\{[^}]*\}|\\lr\{[^}]*\})", re.S)


def persian_decimals(tex: str) -> str:
    head, body = tex.split("\\begin{document}", 1)
    parts = PROTECTED.split(body)
    return head + "\\begin{document}" + "".join(p if i % 2 else re.sub(r"(?<=\d)\.(?=\d)", "٫", p) for i, p in enumerate(parts))


def build_tex(r: dict) -> str:
    t, m, c, b, k = r["tables"], r["marginal"], r["conditional"], r["bayes"], r["k_summary"]
    binom = r["binomial"]
    bs = {row["source"]: row for row in t["binomial_summary"]}
    sub = {(row["age_grp"], row["sex"]): row for row in t["subgroups"]}
    shp = {row["variable"]: row for row in t["shape"]}
    tl = {row["event"]: row for row in t["tails"]}
    cov = {(row["group"], row["pair"]): row for row in t["covariance"]}
    w = {row["quantity"]: row for row in t["weighted"]}
    ind = {row["pair"]: row for row in t["independence"]}
    kp = {row["k"]: row for row in t["k_pmf"]}
    rand, age = bs["Random groups"], bs["Age-sorted groups"]
    bvar = bs["Binomial(20, p_hat)"]["variance"]

    return PREAMBLE + rf"""
\title{{گزارش فاز دوم: احتمال و توزیع‌های احتمالی}}
\author{{مسیر الف — NHANES 2021--2023\\ شاخص توده‌ی بدنی و فشارخون سیستولیک در بزرگسالان آمریکایی}}
\date{{پاییز ۱۴۰۵}}

\begin{{document}}
\maketitle

\begin{{abstract}}
در این فاز داده‌های فاز اول ({r['n']} بزرگسال) به زبان احتمال ترجمه شد. پرفشاری خون ($H$) به‌صورت فشار اندازه‌گیری‌شده‌ی
$\geq 130/80$ یا مصرف داروی فشارخون تعریف شد و چاقی ($O$) به‌صورت $\text{{BMI}}\geq 30$. احتمال تجربی پرفشاری {f(m['P(H)'])} است و در افراد چاق به
{f(c['P(H|O)'])} می‌رسد، در برابر {f(c['P(H|not O)'])} در افراد غیرچاق؛ احتمال مشترک {f(m['P(H and O)'])} از حاصل‌ضرب حاشیه‌ها ({f(m['P(H)P(O)'])}) بزرگ‌تر است و
داده با استقلال این دو رویداد سازگار به نظر نمی‌رسد. این اختلاف در همه‌ی زیرگروه‌های سن و جنس دیده می‌شود ولی با افزایش سن کوچک‌تر
می‌شود. شمارش پرفشاری در گروه‌های تصادفی ۲۰ نفره با مدل دوجمله‌ای سازگار است، ولی در گروه‌های هم‌سن واریانس {f(age['variance / binomial variance'],1)} برابر
مدل است. فشار سیستولیک چوله به راست است و مدل نرمال احتمال مقادیر بسیار بالا را کم‌برآورد می‌کند. کوواریانس BMI با فشار سیستولیک نزدیک صفر
است ($r={f(cov[('All','BMI, SBP')]['corr'])}$) ولی با فشار دیاستولیک مثبت است ($r={f(cov[('All','BMI, DBP')]['corr'])}$). وزن‌دهی احتمال پرفشاری را به {f(w['P(H)']['weighted'])} کاهش می‌دهد.
\end{{abstract}}

\section{{تعریف رویدادها و متغیرهای تصادفی}}
آزمایش تصادفی این فاز «انتخاب یک فرد به تصادف و با احتمال برابر از جمعیت تحلیلی فاز اول» است. بنابراین هر احتمال در این گزارش یک
\emph{{احتمال تجربی}} است: نسبت افرادی از این {r['n']} نفر که ویژگی مورد نظر را دارند. در بخش \ref{{sec:weights}} نشان داده می‌شود که این احتمال با
«احتمال در جمعیت آمریکا» یکسان نیست.

\begin{{table}}[H]
\centering
\caption{{رویدادها و متغیرهای تصادفی}}\label{{tab:defs}}
\begin{{latin}}\small
\begin{{tabular}}{{lll}}
\toprule
Symbol & Definition & Type \\
\midrule
$H$ & SBP $\geq 130$ or DBP $\geq 80$ or taking BP medication (ACC/AHA 2017) & event \\
$H_m$ & SBP $\geq 130$ or DBP $\geq 80$ (measured only) & event \\
$O$ & BMI $\geq 30$ (obesity) & event \\
$M$ & male & event \\
$X$ & systolic BP (mmHg), mean of up to 3 readings & continuous r.v. \\
$Y$ & BMI (kg/m$^2$) & continuous r.v. \\
$K$ & number of the 3 SBP readings that are $\geq 130$ & discrete r.v., $\{{0,1,2,3\}}$ \\
$S_{{20}}$ & number with $H$ in a group of 20 adults & count r.v., $\{{0,\dots,20\}}$ \\
\bottomrule
\end{{tabular}}
\end{{latin}}
\end{{table}}

برای هر فرد، $H$ از ستون‌های \lr{{SBP}}، \lr{{DBP}} و \lr{{bp\_med}} ساخته می‌شود. این تعریف همان تعریف پرفشاری است که در کارت پروژه به فاز دوم
موکول شده بود. مصرف دارو در تعریف آمده است چون داروی فشارخون فشار اندازه‌گیری‌شده را پایین می‌آورد؛ بدون آن، فردی که فشارش با دارو
کنترل شده «سالم» شمرده می‌شود. برای {r['htn_missing']} نفر که فشارشان بالا نبود و وضعیت دارویشان نامعلوم بود، $H$ تعریف نمی‌شود؛ پس
محاسبات $H$ روی {r['n_H']} نفر انجام شد. $K$ فقط برای {k['n']} نفری تعریف می‌شود که هر سه قرائت را دارند.

\section{{احتمال‌های حاشیه‌ای و مشترک}}
{table("crosstab_counts", {"row": " ", "H": "$H$", "not H": "$H^c$", "Total": "Total"}, "جدول توافقی شمارش چاقی و پرفشاری", "tab:ct", PROB_LABELS)}
{table("crosstab_joint", {"row": " ", "H": "$H$", "not H": "$H^c$", "Total": "Total"}, "احتمال‌های مشترک و حاشیه‌ای (تقسیم بر $n$)", "tab:joint", PROB_LABELS)}
احتمال‌های حاشیه‌ای $P(H)={f(m['P(H)'])}$ و $P(O)={f(m['P(O)'])}$ هستند: بیش از نیمی از بزرگسالان نمونه پرفشاری دارند و حدود ۴۱٪ چاق‌اند. احتمال
وقوع هم‌زمان $P(H\cap O)={f(m['P(H and O)'])}$ است؛ یعنی حدود یک نفر از هر چهار نفر هم چاق و هم پرفشار است. با قاعده‌ی جمع،
$P(H\cup O)=P(H)+P(O)-P(H\cap O)={f(m['P(H or O)'])}$؛ فقط حدود {pct(1 - m['P(H or O)'], 0)}٪ نمونه هیچ‌یک از دو وضعیت را ندارند.

\section{{احتمال شرطی}}
احتمال شرطی $P(A\mid B)=P(A\cap B)/P(B)$ یعنی احتمال $A$ وقتی فقط افراد گروه $B$ را در نظر بگیریم.
\begin{{itemize}}
\item $P(H\mid O)={f(c['P(H|O)'])}$ و $P(H\mid O^c)={f(c['P(H|not O)'])}$: شرط‌کردن روی چاقی احتمال پرفشاری را حدود {pct(c['P(H|O)'] - c['P(H|not O)'], 0)} واحد درصد بالا می‌برد.
\item $P(H\mid M)={f(c['P(H|M)'])}$ و $P(H\mid M^c)={f(c['P(H|F)'])}$: مردان احتمال پرفشاری بیشتری دارند.
\item با شرط هم‌زمان روی جنس: $P(H\mid O, M)={f(c['P(H|O,M)'])}$ و $P(H\mid O^c, M)={f(c['P(H|not O,M)'])}$ در مردان؛ $P(H\mid O, M^c)={f(c['P(H|O,F)'])}$ و $P(H\mid O^c, M^c)={f(c['P(H|not O,F)'])}$ در زنان.
اختلاف ناشی از چاقی در هر دو جنس حدود ۲۰ واحد درصد است.
\item اگر فقط فشار اندازه‌گیری‌شده را در نظر بگیریم: $P(H_m\mid O)={f(c['P(H_m|O)'])}$ و $P(H_m\mid O^c)={f(c['P(H_m|not O)'])}$. اختلاف کوچک‌تر است چون
بخشی از افراد چاق با دارو فشار کنترل‌شده دارند.
\end{{itemize}}

\section{{بررسی مفهوم استقلال}}
دو رویداد مستقل‌اند اگر $P(A\cap B)=P(A)P(B)$، یا معادل آن $P(A\mid B)=P(A\mid B^c)=P(A)$. جدول \ref{{tab:indep}} این دو کمیت را برای سه جفت رویداد مقایسه می‌کند.
{table("independence", {"pair": "Pair (A, B)", "P(A and B)": "$P(A\\cap B)$", "P(A)P(B)": "$P(A)P(B)$", "ratio joint/product": "Ratio", "P(A|B)": "$P(A\\mid B)$", "P(A|not B)": "$P(A\\mid B^c)$"}, "مقایسه‌ی احتمال مشترک با حاصل‌ضرب احتمال‌های حاشیه‌ای", "tab:indep", PROB_LABELS)}
\begin{{itemize}}
\item \textbf{{$H$ و $O$:}} احتمال مشترک {f(ind['H, O']['P(A and B)'])} حدود {pct(ind['H, O']['ratio joint/product'] - 1, 0)}٪ بیشتر از مقدار مورد انتظار در حالت استقلال ({f(ind['H, O']['P(A)P(B)'])}) است، و
$P(H\mid O)$ با $P(H\mid O^c)$ فاصله‌ی زیادی دارد. داده با استقلال این دو رویداد سازگار به نظر نمی‌رسد؛ چاقی و پرفشاری با هم رخ می‌دهند.
\item \textbf{{$H$ و $M$:}} نسبت {f(ind['H, M']['ratio joint/product'], 2)} است؛ وابستگی ضعیف‌تری دیده می‌شود.
\item \textbf{{$O$ و $M$:}} نسبت کمتر از یک ({f(ind['O, M']['ratio joint/product'], 2)}) است؛ در این نمونه زنان کمی بیشتر از مردان چاق‌اند.
\end{{itemize}}
در این فاز آزمون رسمی استقلال انجام نمی‌شود. در یک نمونه‌ی تصادفی حتی دو رویداد مستقل هم دقیقاً نسبت ۱ نمی‌دهند؛ اینکه اختلاف
{f(ind['H, O']['ratio joint/product'], 2)} از نوسان تصادفی بزرگ‌تر است یا نه، در فاز سوم بررسی می‌شود.

\section{{الف۱: احتمال شرطی پرفشاری در زیرگروه‌ها}}
{table("subgroups", {"age_grp": "Age", "sex": "Sex", "n": "n", "P(H)": "$P(H)$", "P(H|O)": "$P(H\\mid O)$", "P(H|not O)": "$P(H\\mid O^c)$", "diff O - not O": "Difference", "P(O)": "$P(O)$"}, "احتمال پرفشاری بر حسب گروه سنی، جنس و چاقی", "tab:sub")}
{figure("p2_fig1_cond_prob_htn.png", "احتمال شرطی پرفشاری بر حسب سن، جنس و چاقی", "fig:cond")}
\begin{{itemize}}
\item \textbf{{سن:}} قوی‌ترین الگو است. احتمال پرفشاری از {f(sub[('20-39','Female')]['P(H)'], 2)} در زنان ۲۰ تا ۳۹ ساله به {f(sub[('60-80','Male')]['P(H)'], 2)} در مردان ۶۰ سال به بالا می‌رسد.
\item \textbf{{جنس:}} در هر گروه سنی، احتمال پرفشاری مردان بیشتر از زنان است؛ این اختلاف در جوان‌ترها بیشتر است
({f(sub[('20-39','Male')]['P(H)'], 2)} در برابر {f(sub[('20-39','Female')]['P(H)'], 2)}).
\item \textbf{{چاقی درون هر زیرگروه:}} در هر شش زیرگروه $P(H\mid O)>P(H\mid O^c)$. پس رابطه‌ی جدول \ref{{tab:indep}} فقط ناشی از تفاوت سنی افراد چاق
و غیرچاق نیست. ولی اندازه‌ی این اختلاف با سن کم می‌شود: در مردان از {f(sub[('20-39','Male')]['diff O - not O'], 2)} در گروه ۲۰ تا ۳۹ ساله به {f(sub[('60-80','Male')]['diff O - not O'], 2)}
در گروه ۶۰ سال به بالا. در سالمندان، پرفشاری حتی در افراد غیرچاق شایع است.
\item \textbf{{تفاوت دو جنس:}} اختلاف ناشی از چاقی در گروه‌های جوان و میان‌سال در مردان بیشتر است، ولی در سالمندان در زنان بیشتر است
({f(sub[('60-80','Female')]['diff O - not O'], 2)} در برابر {f(sub[('60-80','Male')]['diff O - not O'], 2)}). این نشانه‌ی توصیفی از تفاوت رابطه در دو جنس است.
\end{{itemize}}
این مقایسه‌ها توصیفی‌اند. زیرگروه‌ها بین ۶۵۳ و ۱۴۳۸ نفر دارند و احتمال‌های شرطی درون آن‌ها روی ده‌ها تا صدها نفر حساب شده‌اند؛ آزمون
فرض در این مرحله انجام نمی‌شود.

\section{{قضیه‌ی بیز}}
پرسش: اگر فردی پرفشاری داشته باشد، احتمال چاق بودنش چقدر است؟ با قضیه‌ی بیز و قانون احتمال کل:
\[
P(O\mid H)=\frac{{P(H\mid O)P(O)}}{{P(H\mid O)P(O)+P(H\mid O^c)P(O^c)}}
=\frac{{{f(b['P(H|O)'])}\times {f(b['P(O)'])}}}{{{f(b['P(H|O)'])}\times {f(b['P(O)'])}+{f(b['P(H|not O)'])}\times {f(1 - b['P(O)'])}}}
={f(b['P(O|H) Bayes'])}.
\]
مخرج کسر همان $P(H)={f(b['P(H) via total probability'])}$ است. شمارش مستقیم در داده هم $P(O\mid H)={f(b['P(O|H) direct count'])}$ می‌دهد؛ برابری این دو
نشان می‌دهد قضیه‌ی بیز روی فراوانی‌های تجربی یک اتحاد دقیق است. احتمال پیشین چاقی {f(b['P(O)'])} است. پس از دانستن اینکه فرد پرفشار است،
این احتمال به حدود {f(b['P(O|H) Bayes'], 2)} می‌رسد؛ برای فرد بدون پرفشاری {f(b['P(O|not H) direct count'], 2)} است. پس دانستن وضعیت فشار خون اطلاعات
قابل توجهی درباره‌ی احتمال چاقی می‌دهد، ولی نیمی از افراد پرفشار چاق نیستند.

\section{{توزیع گسسته و مدل دوجمله‌ای}}
\subsection{{الف۲: شمارش پرفشاری در گروه‌های ۲۰ نفره}}
اگر ۲۰ نفر مستقل از هم انتخاب شوند و هر کدام با احتمال یکسان $p$ پرفشار باشند، تعداد پرفشارها $S_{{20}}\sim\text{{Bin}}(20,p)$ است با
$P(S_{{20}}=k)=\binom{{20}}{{k}}p^k(1-p)^{{20-k}}$، $E[S_{{20}}]=20p$ و $\text{{Var}}(S_{{20}})=20p(1-p)$. با $\hat p=P(H)={f(binom['p_hat'], 4)}$،
میانگین و واریانس مدل {f(20 * binom['p_hat'], 2)} و {f(bvar, 2)} است.

برای مقایسه، {binom['groups'] * binom['m']} نفر به {binom['groups']} گروه ۲۰ نفره‌ی \emph{{جدا از هم}} تقسیم شدند ({binom['left_out']} نفر باقی‌مانده کنار گذاشته شدند).
این بازنمونه‌گیری نیست: هر فرد فقط در یک گروه است. دو روش گروه‌بندی مقایسه شد:
\begin{{enumerate}}
\item \textbf{{گروه‌بندی تصادفی}} (ترتیب تصادفی با \lr{{seed = 1405}}): هر گروه شبیه یک نمونه‌ی تصادفی ۲۰ نفره است و فرض «احتمال یکسان» تقریباً برقرار است.
\item \textbf{{گروه‌بندی بر اساس سن}}: افراد بر حسب سن مرتب و پشت‌سرهم گروه‌بندی شدند؛ احتمال پرفشاری در گروه‌های جوان کم و در گروه‌های مسن زیاد است.
\end{{enumerate}}
{table("binomial_summary", {"source": "Source", "mean": "Mean", "variance": "Variance", "variance / binomial variance": "Var / binomial Var"}, "میانگین و واریانس شمارش در گروه‌های ۲۰ نفره", "tab:binom", PROB_LABELS)}
{figure("p2_fig2_binomial_groups.png", "توزیع تجربی تعداد افراد پرفشار در گروه‌های ۲۰ نفره در برابر مدل دوجمله‌ای", "fig:binom")}
در گروه‌بندی تصادفی، میانگین ({f(rand['mean'], 2)}) با مدل برابر است و شکل توزیع تجربی نزدیک به تابع جرم احتمال دوجمله‌ای است (شکل \ref{{fig:binom}}، چپ).
واریانس تجربی ({f(rand['variance'], 2)}) کمی کمتر از مدل است. با فقط {binom['groups']} گروه، واریانس نمونه خودش نوسان قابل توجهی دارد و این اختلاف به‌تنهایی
نشانه‌ی رد مدل نیست. در گروه‌بندی بر اساس سن، میانگین تغییر نمی‌کند (همان افرادند) ولی واریانس {f(age['variance / binomial variance'], 1)} برابر مدل است و توزیع پهن و
دوقله‌ای می‌شود. این همان \emph{{بیش‌پراکندگی}} است: وقتی $p$ بین گروه‌ها یکسان نیست، شمارش‌ها بیش از مدل دوجمله‌ای پراکنده‌اند.

\textbf{{شرایط مدل دوجمله‌ای و برقراری آن‌ها:}} (۱) تعداد ثابت $n=20$: برقرار. (۲) دو حالت برای هر فرد: برقرار. (۳) احتمال یکسان: در گروه‌های تصادفی
تقریباً برقرار، در گروه‌های هم‌سن نقض می‌شود. (۴) استقلال افراد: در داده‌ی واقعی NHANES کامل برقرار نیست، چون افراد یک خانوار و یک PSU شبیه هم‌اند؛
اگر ۲۰ نفر از یک محله انتخاب شوند، انتظار بیش‌پراکندگی داریم. پس مدل دوجمله‌ای برای «۲۰ نفر تصادفی از کل جمعیت» تقریب خوبی است، ولی برای گروه‌هایی
که اعضایشان ویژگی مشترک دارند مناسب نیست.

\subsection{{متغیر گسسته‌ی $K$ و نقض استقلال}}
$K$ تعداد قرائت‌های سیستولیک $\geq 130$ از سه قرائت یک فرد است. اگر سه قرائت مستقل بودند، $K\sim\text{{Bin}}(3,q)$ با $q=E[K]/3={f(k['q = E[K]/3'])}$.
{table("k_pmf", {"k": "$k$", "empirical_pmf": "Empirical $P(K=k)$", "binomial_3_q_pmf": "Bin$(3,q)$"}, "تابع جرم احتمال تجربی $K$ در برابر مدل دوجمله‌ای", "tab:k")}
توزیع تجربی U شکل است: {pct(kp[0]['empirical_pmf'], 0)}٪ افراد هیچ قرائت بالایی ندارند و {pct(kp[3]['empirical_pmf'], 0)}٪ هر سه قرائتشان بالاست، در حالی که مدل دوجمله‌ای
بیشترین احتمال را به $k=1$ می‌دهد. واریانس تجربی ({f(k['Var(K)'])}) حدود {f(k['Var(K)'] / k['Bin(3,q) variance'], 1)} برابر واریانس مدل ({f(k['Bin(3,q) variance'])}) است. علت روشن است: سه قرائت
یک فرد مستقل نیستند؛ فردی که قرائت اولش بالاست، احتمالاً قرائت‌های بعدی‌اش هم بالاست. این مثال نشان می‌دهد چرا فشار هر فرد یک مشاهده حساب
می‌شود و نه سه مشاهده.

\section{{الف۳: متغیر پیوسته و توزیع نرمال}}
{table("shape", {"variable": "Variable", "mean": "Mean", "sd": "SD", "median": "Median", "skewness": "Skewness", "excess_kurtosis": "Excess kurtosis", "n_abs_z_gt_3": "$|z|>3$", "n_outside_1.5IQR": "Outside 1.5 IQR"}, "شکل توزیع فشار سیستولیک و BMI، در مقیاس اصلی و لگاریتمی", "tab:shape")}
{figure("p2_fig3_sbp_normal.png", "هیستوگرام فشار سیستولیک با منحنی نرمال و لگ‌نرمال برازش‌شده، و نمودار Q-Q نرمال برای SBP و $\\log$ SBP", "fig:sbpnorm")}
{figure("p2_fig4_bmi_normal.png", "هیستوگرام و نمودار Q-Q نرمال برای BMI", "fig:bminorm", "0.8")}
\textbf{{فشار سیستولیک ($X$):}} چولگی {f(shp['SBP']['skewness'], 2)} و کشیدگی اضافه‌ی {f(shp['SBP']['excess_kurtosis'], 2)} دارد. در نمودار Q-Q (شکل \ref{{fig:sbpnorm}}) نقاط در
دم راست بالای خط و در دم چپ هم بالای خط‌اند: دم راست سنگین‌تر و دم چپ سبک‌تر از نرمال است. {shp['SBP']['n_abs_z_gt_3']} نفر $|z|>3$ دارند، در حالی که در توزیع نرمال حدود
{round(0.0027 * shp['SBP']['n'])} نفر انتظار می‌رود؛ تقریباً همه‌ی این نقاط دورافتاده فشار بسیار بالا دارند و در فاز اول ممکن و معتبر شناخته شدند.
{table("tails", {"event": "Event", "empirical": "Empirical", "normal": "Normal model", "lognormal": "Log-normal model"}, "احتمال تجربی بازه‌های فشار سیستولیک در برابر مدل نرمال و لگ‌نرمال با همان میانگین و انحراف معیار", "tab:tails")}
پیامد عملی در جدول \ref{{tab:tails}} دیده می‌شود. مدل نرمال $P(X<100)$ را بیش‌برآورد می‌کند ({f(tl['SBP < 100']['normal'])} در برابر {f(tl['SBP < 100']['empirical'])}) و احتمال
فشارهای بسیار بالا را کم‌برآورد می‌کند: $P(X\geq 160)$ را حدود نصف و $P(X\geq 180)$ را حدود یک‌دهم مقدار واقعی می‌دهد. برای $P(X\geq 140)$ خطا کوچک‌تر است.
تبدیل لگاریتمی چولگی را به {f(shp['log SBP']['skewness'], 2)} می‌رساند و برآورد دم‌ها را بهتر می‌کند، ولی دم راست هنوز سنگین‌تر از مدل است. نتیجه: تقریب نرمال برای
توصیف مرکز توزیع قابل قبول است، ولی برای احتمال فشارهای خیلی بالا (که از نظر بالینی مهم‌اند) مناسب نیست.

\textbf{{BMI ($Y$):}} چوله‌تر از فشار است (چولگی {f(shp['BMI']['skewness'], 2)}). لگاریتم BMI تقریباً متقارن است (چولگی {f(shp['log BMI']['skewness'], 2)}، کشیدگی اضافه‌ی
{f(shp['log BMI']['excess_kurtosis'], 2)})؛ پس توزیع BMI به لگ‌نرمال نزدیک‌تر است تا نرمال. این نکته برای انتخاب مقیاس BMI در رگرسیون فاز چهارم مهم است.

\section{{امید ریاضی و واریانس}}
{table("expectation_variance", {"variable": "Random variable", "E": "$E$", "Var": "Var", "SD": "SD"}, "امید ریاضی و واریانس متغیرهای تصادفی تعریف‌شده", "tab:ev")}
\begin{{itemize}}
\item $E[X]={f(r['tables']['expectation_variance'][0]['E'], 1)}$ mmHg: اگر یک فرد به تصادف از نمونه انتخاب شود، فشار سیستولیک او به‌طور متوسط این مقدار است. انحراف معیار
{f(r['tables']['expectation_variance'][0]['SD'], 1)} mmHg یعنی فشار افراد معمولاً چند ده میلی‌متر جیوه با هم فرق دارد؛ واحد واریانس \lr{{mmHg$^2$}} است و تفسیر مستقیم ندارد.
\item برای متغیر نشانگر $\mathbf{{1}}_H$، $E[\mathbf{{1}}_H]=P(H)$ و $\text{{Var}}=p(1-p)$. این واریانس وقتی $p$ نزدیک ۰٫۵ است بیشینه است؛ پرفشاری در این نمونه نزدیک
بیشترین عدم قطعیت ممکن برای یک رویداد دودویی است.
\item $E[K]=\sum_k k\,P(K=k)={f(k['E[K]'])}$: به‌طور متوسط کمتر از یک قرائت از سه قرائت بالای ۱۳۰ است، ولی این میانگین گمراه‌کننده است چون بیشتر افراد یا صفر یا سه قرائت بالا دارند.
\item $E[S_{{20}}]=20\hat p\approx {f(20 * binom['p_hat'], 1)}$: در هر ۲۰ بزرگسال تصادفی از این نمونه، به‌طور متوسط حدود ۱۱ نفر پرفشاری دارند.
\end{{itemize}}

\section{{دو متغیر تصادفی و کوواریانس}}
کوواریانس $\text{{Cov}}(X,Y)=E[(X-E X)(Y-E Y)]$ جهت هم‌تغییری دو متغیر را نشان می‌دهد. چون واحد آن (\lr{{mmHg$\cdot$kg/m$^2$}}) به مقیاس متغیرها بستگی دارد، ضریب
همبستگی $r=\text{{Cov}}/(\sigma_X\sigma_Y)$ هم فقط برای مقایسه‌ی اندازه گزارش شده است؛ تحلیل رسمی همبستگی در فاز چهارم انجام می‌شود.
{table("covariance", {"group": "Group", "pair": "Pair", "n": "n", "cov": "Cov", "corr": "$r$"}, "کوواریانس BMI با فشار سیستولیک و دیاستولیک", "tab:cov")}
{figure("p2_fig5_scatter_bmi_sbp.png", "نمودار پراکنش BMI و فشار سیستولیک به تفکیک جنس (خطوط نقطه‌چین: میانگین‌ها)", "fig:scatter")}
کوواریانس BMI و فشار سیستولیک مثبت ولی بسیار کوچک است ({f(cov[('All','BMI, SBP')]['cov'], 2)}، $r={f(cov[('All','BMI, SBP')]['corr'])}$). نمودار پراکنش (شکل \ref{{fig:scatter}}) ابری
بدون جهت مشخص نشان می‌دهد. در زنان کوواریانس ({f(cov[('Female','BMI, SBP')]['cov'], 2)}) از مردان ({f(cov[('Male','BMI, SBP')]['cov'], 2)}) بیشتر است، هم‌جهت با فاز اول. در مقابل،
کوواریانس BMI با فشار دیاستولیک به‌وضوح مثبت است ($r={f(cov[('All','BMI, DBP')]['corr'])}$).

این نتیجه در کنار بخش‌های قبل نکته‌ی مهمی برای سؤال پروژه دارد: احتمال پرفشاری ($H$) در افراد چاق بسیار بیشتر است، ولی فشار سیستولیک تقریباً با BMI
هم‌تغییر نیست. سه توضیح محتمل: (۱) $H$ فشار دیاستولیک را هم شامل می‌شود که با BMI رابطه‌ی قوی‌تری دارد؛ (۲) افراد چاق بیشتر دارو مصرف می‌کنند و
فشار اندازه‌گیری‌شده‌شان پایین آمده است؛ (۳) کوواریانس فقط رابطه‌ی خطی را می‌سنجد و رابطه ممکن است غیرخطی باشد (فاز اول نشان داد میانگین فشار بعد از
اضافه‌وزن ثابت می‌ماند). این سه احتمال در فازهای سوم و چهارم با کنترل دارو و سن بررسی می‌شوند.

\section{{الف۴: نقش وزن‌های نمونه‌گیری در احتمال تجربی}}\label{{sec:weights}}
احتمال تجربی وزن‌دار با $\hat P_w(A)=\sum_i w_i\mathbf{{1}}_A(i)/\sum_i w_i$ با وزن \lr{{WTMEC2YR}} محاسبه شد.
{table("weighted", {"quantity": "Quantity", "unweighted": "Unweighted", "weighted": "Weighted", "difference": "Difference"}, "احتمال تجربی بدون وزن و با وزن نمونه‌گیری", "tab:w", PROB_LABELS)}
احتمال وزن‌دار پرفشاری {f(w['P(H)']['weighted'])} است، حدود {pct(-w['P(H)']['difference'], 0)} واحد درصد کمتر از نسبت خام. علت در دو سطر آخر جدول دیده می‌شود: سهم
افراد ۶۰ سال به بالا در نمونه {f(w['P(age 60-80)']['unweighted'], 2)} ولی در جمعیت (برآورد وزن‌دار) {f(w['P(age 60-80)']['weighted'], 2)} است. چون سالمندان بیش‌نمونه‌گیری شده‌اند و پرفشاری با سن
به‌شدت بالا می‌رود، فراوانی خام پرفشاری را بیش‌برآورد می‌کند. درون هر گروه سنی وزن‌دهی احتمال را تقریباً تغییر نمی‌دهد
({f(w['P(H|age 20-39)']['unweighted'])} در برابر {f(w['P(H|age 20-39)']['weighted'])} در جوانان)، یعنی بیشتر اختلاف از ترکیب سنی نمونه می‌آید. احتمال چاقی کمتر تغییر می‌کند چون چاقی
رابطه‌ی ضعیفی با سن دارد.

بنابراین «فراوانی در نمونه» فقط وقتی برآورد «احتمال در جمعیت» است که هر فرد جمعیت شانس برابر برای انتخاب داشته باشد. در NHANES این شرط عمداً برقرار
نیست و وزن هر فرد تعداد افراد جمعیت را نشان می‌دهد که او نماینده‌شان است. در این گزارش احتمال‌های بخش‌های قبل توصیف نمونه‌اند؛ برای ادعا درباره‌ی
جمعیت آمریکا باید از برآورد وزن‌دار استفاده کرد، و خطای معیار آن در فاز سوم با طبقه و PSU محاسبه می‌شود.

\section{{جمع‌بندی و پیامد برای فازهای بعد}}
\begin{{enumerate}}
\item چاقی و پرفشاری مستقل به نظر نمی‌رسند و این وابستگی در همه‌ی زیرگروه‌های سن و جنس دیده می‌شود، ولی با سن ضعیف‌تر می‌شود.
\item رابطه‌ی BMI با فشار سیستولیک (به‌صورت متغیر پیوسته) بسیار ضعیف‌تر از رابطه‌ی چاقی با پرفشاری است. سن، دارو و فشار دیاستولیک باید در فاز سوم و چهارم در نظر گرفته شوند.
\item مدل دوجمله‌ای فقط وقتی مناسب است که افراد مستقل و هم‌احتمال باشند؛ داده‌های خوشه‌ای و تکراری این شرط را نقض می‌کنند.
\item فشار سیستولیک و BMI چوله به راست‌اند؛ برای میانگین‌ها با $n$ بزرگ مشکلی ایجاد نمی‌کند، ولی مدل نرمال برای احتمال مقادیر حدی مناسب نیست.
\item احتمال‌های خام توصیف نمونه‌اند؛ برآورد جمعیتی نیازمند وزن‌دهی است.
\end{{enumerate}}

\section*{{بازتولیدپذیری}}
اعداد، جدول‌ها و شکل‌ها با اجرای \lr{{notebooks/02\_phase2\_probability.ipynb}} بازتولید می‌شوند و این گزارش با
\lr{{python src/build\_phase2\_report.py}} ساخته و با XeLaTeX کامپایل می‌شود.

\end{{document}}
"""


def compile_pdf(tex: Path) -> None:
    out = ROOT / "reports"
    if shutil.which("tectonic"):
        cmd = ["tectonic", "--outdir", str(out), tex.name]
    elif shutil.which("latexmk"):
        cmd = ["latexmk", "-xelatex", "-interaction=nonstopmode", f"-outdir={out}", tex.name]
    elif shutil.which("xelatex"):
        cmd = ["xelatex", "-interaction=nonstopmode", f"-output-directory={out}", tex.name]
    else:
        raise SystemExit(f"No XeLaTeX engine found. Install tectonic (brew install tectonic) and rerun, "
                         f"or compile {tex} with XeLaTeX.")
    subprocess.run(cmd, cwd=tex.parent, check=True)
    if cmd[0] == "xelatex":  # second pass for references
        subprocess.run(cmd, cwd=tex.parent, check=True)
    print(f"wrote {out / 'phase2.pdf'}")


def main() -> None:
    results = json.loads((P2 / "results.json").read_text())
    tex = P2 / "phase2.tex"
    tex.write_text(persian_decimals(build_tex(results)), encoding="utf-8")
    print(f"wrote {tex}")
    compile_pdf(tex)


if __name__ == "__main__":
    main()
