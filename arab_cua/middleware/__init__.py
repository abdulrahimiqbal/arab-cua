"""Deterministic middleware modules for safe Arabic RTL computer use."""

from .approval_gate import ActionRisk, ApprovalDecision, ApprovalGate, detect_prompt_injection
from .numeral_date import (
    gregorian_to_hijri,
    hijri_to_gregorian,
    normalize_arabic_digits,
    parse_arabic_date,
    validate_saudi_iban,
    validate_saudi_id,
    validate_vat_15,
)
from .rtl_som import ElementMark, RTLGrounder, RTL_DOC_EXTRACT_JS, RTL_SOM_INJECT_JS
from .trace_recorder import StepTrace, TraceRecorder

__all__ = [
    "ActionRisk",
    "ApprovalDecision",
    "ApprovalGate",
    "ElementMark",
    "RTLGrounder",
    "RTL_DOC_EXTRACT_JS",
    "RTL_SOM_INJECT_JS",
    "StepTrace",
    "TraceRecorder",
    "detect_prompt_injection",
    "gregorian_to_hijri",
    "hijri_to_gregorian",
    "normalize_arabic_digits",
    "parse_arabic_date",
    "validate_saudi_iban",
    "validate_saudi_id",
    "validate_vat_15",
]
