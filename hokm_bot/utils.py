"""ابزارهای عمومی: اعداد و تاریخ فارسی، تاریخ شمسی/میلادی."""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

import jdatetime

# ── اعداد فارسی ──────────────────────────────────────────
_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_EN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

_FA_WEEKDAYS = [
    "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه",
    "جمعه", "شنبه", "یکشنبه",
]  # python weekday(): Mon=0
_FA_MONTHS = [
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
]


def fa_num(value) -> str:
    """تبدیل هر عدد یا رشته‌ای به ارقام فارسی."""
    return str(value).translate(_FA_DIGITS)


def fa_money(value) -> str:
    """مبلغ با جداکننده‌ی هزارگان فارسی: 250000 → ۲۵۰٬۰۰۰"""
    try:
        n = int(round(float(value)))
    except Exception:
        return fa_num(value)
    return fa_num(f"{n:,}").replace(",", "٬")


def en_digits(text: str) -> str:
    """تبدیل ارقام فارسی/عربی به لاتین (برای پردازش ورودی کاربر)."""
    return str(text).translate(_EN_DIGITS)


def parse_user_date(text: str) -> Optional[date]:
    """
    پارس تاریخ تولد ورودی کاربر.
    شمسی: 1403/05/12  |  میلادی: 2024-08-03
    خروجی: date میلادی (برای ذخیره یکنواخت)
    """
    t = en_digits(text.strip()).replace("/", "-").replace(".", "-").replace("_", "-")
    t = "-".join(p for p in t.split("-") if p)
    parts = t.split("-")
    if len(parts) != 3:
        return None
    try:
        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
    except ValueError:
        return None
    try:
        if y >= 1700:  # میلادی
            return date(y, m, d)
        # شمسی
        return jdatetime.date(y, m, d).togregorian()
    except ValueError:
        return None


def fa_date(d: date | datetime) -> str:
    """نمایش تاریخ به شمسی: «۱۴۰۴/۰۹/۱۸ (چهارشنبه)»."""
    if isinstance(d, datetime):
        d = d.date()
    jd = jdatetime.date.fromgregorian(date=d)
    weekday = _FA_WEEKDAYS[d.weekday()]
    return f"{fa_num(jd.strftime('%Y/%m/%d'))} ({weekday})"


def fa_month_label(iso_month: str) -> str:
    """«۱۴۰۴/۰۹» → «۱۴۰۴/۰۹» با ارقام فارسی (برای نمودار)."""
    return fa_num(iso_month)


def fa_datetime(iso: str) -> str:
    """ISO datetime رشته‌ای → نمایش فارسی."""
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError:
        return fa_num(iso)
    jd = jdatetime.datetime.fromgregorian(datetime=dt)
    weekday = _FA_WEEKDAYS[dt.weekday()]
    return f"{fa_num(jd.strftime('%Y/%m/%d'))} ساعت {fa_num(dt.strftime('%H:%M'))} ({weekday})"


def next_birthday(dob_iso: str, today: date) -> Optional[tuple[date, int]]:
    """
    نزدیک‌ترین تکرار تولد از «امروز» به بعد — بر مبنای تقویم شمسی.

    چون تاریخ تولد کاربر شمسی است، هر سال باید در همان روز شمسی جشن گرفته
    شود (نه همان روز میلادی). خروجی: (تاریخ میلادی تولد بعدی، سنی که می‌گیرد)
    """
    try:
        dob = date.fromisoformat(dob_iso)
    except (ValueError, TypeError):
        return None
    try:
        jdob = jdatetime.date.fromgregorian(date=dob)
        jtoday = jdatetime.date.fromgregorian(date=today)
    except Exception:  # pragma: no cover
        return None

    m, d = jdob.month, jdob.day
    for jyear in (jtoday.year, jtoday.year + 1, jtoday.year + 2):
        try:
            cand_j = jdatetime.date(jyear, m, d)
        except ValueError:
            # ۳۰ اسفند در سال غیرکبیسه → آخر ماه
            try:
                cand_j = jdatetime.date(jyear, 12, 29)
            except ValueError:
                return None
        cand = cand_j.togregorian()
        if cand >= today:
            return cand, jyear - jdob.year
    return None


def days_between(a: date, b: date) -> int:
    return (a - b).days


# ── شکل‌دهی متن فارسی برای تصاویر (PIL / matplotlib) ─────
try:  # اگر libraqm نصب باشه، خودش shaping + bidi انجام می‌دهد
    from PIL import features as _pil_features

    HAS_RAQM: bool = bool(_pil_features.check("raqm"))
except Exception:  # pragma: no cover
    HAS_RAQM = False


def shape_fa(text) -> str:
    """
    آماده‌سازی متن فارسی برای موتورهای رسم تصویر.
    اگر Pillow با libraqm کامپایل شده باشد متن را دست‌نخورده برمی‌گرداند
    (وگرنه حروف جدا و ترتیب برعکس می‌شوند)؛ در غیر این صورت
    arabic_reshaper + bidi اعمال می‌شود.
    """
    text = str(text)
    if HAS_RAQM:
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        return get_display(arabic_reshaper.reshape(text))
    except Exception:  # pragma: no cover
        return text
