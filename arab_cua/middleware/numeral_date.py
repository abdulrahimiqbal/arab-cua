"""Deterministic Saudi domain validators & Arabic numeral/Hijri normalizers.

Prevents silent data-entry corruption when multimodal CUAs operate Arabic RTL
enterprise & government portals (Qiwa, ZATCA, Etimad, ERPs).
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

ARABIC_INDIC_MAP = str.maketrans(
    {
        "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
        "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
        "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
        "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
        "٫": ".", "٬": "",
    }
)

HIJRI_MONTHS_AR: dict[str, int] = {
    "محرم": 1, "المحرم": 1,
    "صفر": 2,
    "ربيع الأول": 3, "ربيع الاول": 3,
    "ربيع الآخر": 4, "ربيع الاخر": 4, "ربيع الثاني": 4,
    "جمادى الأولى": 5, "جمادى الاولى": 5, "جماد الاول": 5,
    "جمادى الآخرة": 6, "جمادى الاخرة": 6, "جمادى الثانية": 6,
    "رجب": 7,
    "شعبان": 8,
    "رمضان": 9,
    "شوال": 10,
    "ذو القعدة": 11, "ذي القعدة": 11,
    "ذو الحجة": 12, "ذي الحجة": 12,
}


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    normalized: str
    kind: str
    error: str | None = None


def normalize_arabic_digits(text: str) -> str:
    """Convert Eastern Arabic-Indic (٠-٩) and Persian digits to ASCII 0-9."""
    return text.translate(ARABIC_INDIC_MAP)


def validate_saudi_iban(raw_iban: str) -> ValidationResult:
    """Validate a 24-character Saudi IBAN using ISO 7064 Mod-97-10."""
    cleaned = re.sub(r"\s+", "", normalize_arabic_digits(raw_iban)).upper()
    if not cleaned.startswith("SA"):
        return ValidationResult(False, cleaned, "saudi_iban", "Saudi IBAN must start with 'SA'.")
    if len(cleaned) != 24:
        return ValidationResult(False, cleaned, "saudi_iban", f"Expected 24 chars, got {len(cleaned)}.")
    if not re.fullmatch(r"SA\d{22}", cleaned):
        return ValidationResult(False, cleaned, "saudi_iban", "Characters after 'SA' must be 22 digits.")

    rearranged = cleaned[4:] + cleaned[:4]
    expanded = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in rearranged)
    if int(expanded) % 97 != 1:
        return ValidationResult(False, cleaned, "saudi_iban", "IBAN Mod-97 checksum failed.")
    return ValidationResult(True, cleaned, "saudi_iban")


def validate_saudi_id(raw_id: str) -> ValidationResult:
    """Validate a 10-digit Saudi National ID (prefix 1) or Iqama (prefix 2) via Luhn."""
    cleaned = re.sub(r"[\s-]+", "", normalize_arabic_digits(raw_id))
    if not re.fullmatch(r"[12]\d{9}", cleaned):
        return ValidationResult(
            False,
            cleaned,
            "saudi_id",
            "Saudi National ID / Iqama must be 10 digits starting with 1 (Citizen) or 2 (Iqama).",
        )
    id_type = "national_id" if cleaned[0] == "1" else "iqama"

    # Saudi MoI 10-digit Luhn checksum (double even 0-indexed positions)
    total = 0
    for idx, ch in enumerate(cleaned):
        d = int(ch)
        if idx % 2 == 0:
            doubled = d * 2
            total += doubled // 10 + doubled % 10
        else:
            total += d
    if total % 10 != 0:
        return ValidationResult(False, cleaned, id_type, "10-digit Saudi ID checksum failed.")
    return ValidationResult(True, cleaned, id_type)


def validate_vat_15(subtotal: float, vat: float, total: float, tol: float = 0.02) -> ValidationResult:
    """Verify Saudi ZATCA standard 15% VAT calculation."""
    expected_vat = round(subtotal * 0.15, 2)
    expected_total = round(subtotal + expected_vat, 2)
    if abs(vat - expected_vat) > tol:
        return ValidationResult(
            False,
            f"subtotal={subtotal:.2f}, vat={vat:.2f}, total={total:.2f}",
            "zatca_vat_15",
            f"VAT mismatch: expected {expected_vat:.2f} (15% of {subtotal:.2f}), got {vat:.2f}.",
        )
    if abs(total - expected_total) > tol:
        return ValidationResult(
            False,
            f"subtotal={subtotal:.2f}, vat={vat:.2f}, total={total:.2f}",
            "zatca_vat_15",
            f"Total mismatch: expected {expected_total:.2f}, got {total:.2f}.",
        )
    return ValidationResult(True, f"{expected_total:.2f} SAR", "zatca_vat_15")


# --- Tabular Islamic (Hijri) <-> Gregorian conversion (Kuwaiti / Astronomical JDN) ---

def _hijri_to_jdn(year: int, month: int, day: int) -> int:
    return (
        int((11 * year + 3) // 30)
        + 354 * year
        + 30 * month
        - int((month - 1) // 2)
        + day
        + 1948440
        - 385
    )


def _jdn_to_gregorian(jdn: int) -> dt.date:
    l = jdn + 68569
    n = (4 * l) // 146097
    l = l - (146097 * n + 3) // 4
    i = (4000 * (l + 1)) // 1461001
    l = l - (1461 * i) // 4 + 31
    j = (80 * l) // 2447
    day = l - (2447 * j) // 80
    l = j // 11
    month = j + 2 - 12 * l
    year = 100 * (n - 49) + i + l
    return dt.date(year, month, day)


def _gregorian_to_jdn(date: dt.date) -> int:
    a = (14 - date.month) // 12
    y = date.year + 4800 - a
    m = date.month + 12 * a - 3
    return date.day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045


def hijri_to_gregorian(year: int, month: int, day: int) -> dt.date:
    """Convert Hijri (year, month, day) to Gregorian datetime.date."""
    if not (1 <= month <= 12 and 1 <= day <= 30):
        raise ValueError(f"Invalid Hijri date: {year}-{month}-{day}")
    return _jdn_to_gregorian(_hijri_to_jdn(year, month, day))


def gregorian_to_hijri(year: int, month: int, day: int) -> tuple[int, int, int]:
    """Convert Gregorian (year, month, day) to Hijri (year, month, day)."""
    jdn = _gregorian_to_jdn(dt.date(year, month, day))
    l = jdn - 1948440 + 10632
    n = (l - 1) // 10631
    l = l - 10631 * n + 354
    j = ((10985 - l) // 5316) * ((50 * l) // 17719) + (l // 5670) * ((43 * l) // 15238)
    l = l - ((30 - j) // 15) * ((17719 * j) // 50) - (j // 16) * ((15238 * j) // 43) + 29
    h_month = (24 * l) // 709
    h_day = l - (709 * h_month) // 24
    h_year = 30 * n + j - 30
    return (h_year, h_month, h_day)


def parse_arabic_date(raw: str) -> dict[str, object]:
    """Parse Arabic/Hijri or Gregorian date strings (e.g. '١٥/٠٦/١٤٤٨هـ' or '15 رمضان 1448')."""
    s = normalize_arabic_digits(raw).strip()
    is_hijri_hint = ("هـ" in s) or ("AH" in s.upper()) or ("هـ" in raw)
    s_clean = re.sub(r"[هـAHah]+", "", s).strip()

    # Format 1: DD/MM/YYYY or YYYY/MM/DD or YYYY-MM-DD
    m = re.search(r"(\d{1,4})[/-](\d{1,2})[/-](\d{1,4})", s_clean)
    if m:
        a, b, c = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a > 1000:
            year, month, day = a, b, c
        else:
            day, month, year = a, b, c
        calendar = "hijri" if (is_hijri_hint or 1300 <= year <= 1600) else "gregorian"
        iso_greg = (
            hijri_to_gregorian(year, month, day).isoformat()
            if calendar == "hijri"
            else dt.date(year, month, day).isoformat()
        )
        return {"calendar": calendar, "year": year, "month": month, "day": day, "gregorian_iso": iso_greg}

    # Format 2: "15 رمضان 1448"
    for month_name, month_num in HIJRI_MONTHS_AR.items():
        if month_name in s_clean:
            nums = [int(x) for x in re.findall(r"\d+", s_clean)]
            if len(nums) >= 2:
                day = nums[0] if nums[0] <= 30 else nums[1]
                year = nums[1] if nums[1] > 1000 else nums[0]
                return {
                    "calendar": "hijri",
                    "year": year,
                    "month": month_num,
                    "day": day,
                    "gregorian_iso": hijri_to_gregorian(year, month_num, day).isoformat(),
                }
    raise ValueError(f"Unable to parse Arabic/Hijri date: {raw!r}")
