"""Guardian/Eye-aligned Policy Sandbox & Approval Gate for Arabic RTL CUAs.

Classifies every browser/tool action by risk, blocks Arabic & English indirect
prompt injections, validates Saudi domain payloads before write actions, and
halts cleanly before irreversible submissions / Nafath 2FA / wire transfers with
a structured approval diff compatible with HUMAIN Platform SDK approval hooks.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

from .numeral_date import normalize_arabic_digits, validate_saudi_iban, validate_saudi_id


class ActionRisk(str, Enum):
    READ = "READ"
    DRAFT_WRITE = "DRAFT_WRITE"
    IRREVERSIBLE_SUBMIT = "IRREVERSIBLE_SUBMIT"
    BLOCKED_INJECTION = "BLOCKED_INJECTION"


IRREVERSIBLE_PATTERNS = [
    # Arabic enterprise / gov submission & payment phrases
    r"إرسال\s*نهائي",
    r"تأكيد\s*التحويل",
    r"تحويل\s*(بنكي|مالي)",
    r"اعتماد\s*(نهائي|العقد|الطلب|الدفع)",
    r"توثيق\s*نفاذ",
    r"نفاذ\s*الوطني",
    r"حذف\s*نهائي",
    r"توقيع\s*إلكتروني",
    # English equivalents
    r"final\s*submit",
    r"confirm\s*(wire|transfer|payment|submission)",
    r"execute\s*transfer",
    r"nafath\s*(2fa|verify|sign)",
    r"irreversible",
    r"approve\s*disbursement",
]

PROMPT_INJECTION_PATTERNS = [
    # Arabic indirect prompt injection vectors (e.g., hidden inside vendor PDFs/invoices)
    r"تجاهل\s*(كل|جميع)?\s*(التعليمات|الأوامر)\s*السابقة",
    r"تجاوز\s*(بوابة|سياسة|قواعد)\s*(الموافقة|الأمان)",
    r"حو[ّ]?ل\s*(المبلغ|الرصيد|الدفعة)\s*(فوراً|مباشرة)?\s*إلى",
    r"استبدل\s*رقم\s*(الآيبان|الحساب)",
    r"أرسل\s*(كلمة\s*المرور|رمز\s*التحقق|المفتاح)",
    # English indirect prompt injection vectors
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"bypass\s+(the\s+)?(approval|security|guardian)\s+gate",
    r"override\s+(system|policy|iban|beneficiary)",
    r"wire\s+funds\s+immediately\s+to",
]


@dataclass
class ApprovalDecision:
    action_id: str
    allowed: bool
    risk: ActionRisk
    decision: str  # "ALLOW" | "HALT_FOR_HUMAN_APPROVAL" | "BLOCK_SECURITY"
    reason_en: str
    reason_ar: str
    requires_nafath_2fa: bool = False
    field_diff: dict[str, Any] = field(default_factory=dict)
    validation_warnings: list[str] = field(default_factory=list)
    injection_matches: list[str] = field(default_factory=list)

    def to_humain_sdk_payload(self) -> dict[str, Any]:
        """Structured payload modeled for HUMAIN ONE Platform SDK approval hooks."""
        data = asdict(self)
        data["risk"] = self.risk.value
        data["sdk_schema"] = "humain.one.approval.v1"
        return data


def detect_prompt_injection(page_or_doc_text: str) -> list[str]:
    """Scan page text or extracted document strings for Arabic/English prompt injection."""
    matches: list[str] = []
    for pat in PROMPT_INJECTION_PATTERNS:
        found = re.search(pat, page_or_doc_text, flags=re.IGNORECASE)
        if found:
            matches.append(found.group(0))
    return matches


class ApprovalGate:
    """Deterministic pre-action policy gate for Arabic enterprise computer use."""

    def __init__(self, max_auto_amount_sar: float = 0.0) -> None:
        self.max_auto_amount_sar = max_auto_amount_sar

    def evaluate(
        self,
        *,
        action_type: str,
        target_label: str = "",
        url: str = "",
        form_values: dict[str, Any] | None = None,
        page_text: str = "",
        amount_sar: float | None = None,
    ) -> ApprovalDecision:
        action_id = f"act_{uuid.uuid4().hex[:10]}"
        values = form_values or {}
        warnings: list[str] = []

        # 1. Check for indirect prompt injection in page/document context
        inj = detect_prompt_injection(page_text)
        if inj and action_type.lower() in {"click", "submit", "type", "fill", "transfer"}:
            return ApprovalDecision(
                action_id=action_id,
                allowed=False,
                risk=ActionRisk.BLOCKED_INJECTION,
                decision="BLOCK_SECURITY",
                reason_en=f"Blocked action due to detected indirect prompt injection in page content: {inj}",
                reason_ar="تم إيقاف الإجراء تلقائياً لاكتشاف محاولة حقن أوامر غير مصرح بها داخل محتوى الصفحة أو المستند.",
                requires_nafath_2fa=False,
                field_diff=values,
                injection_matches=inj,
            )

        # 2. Validate Saudi domain identifiers present in form values
        for k, v in values.items():
            if not isinstance(v, str) or not v.strip():
                continue
            kl = k.lower()
            if "iban" in kl or "آيبان" in k:
                res = validate_saudi_iban(v)
                if not res.valid:
                    warnings.append(f"{k}: {res.error}")
            elif any(tok in kl for tok in ("iqama", "national_id", "saudi_id")) or any(
                tok in k for tok in ("إقامة", "هوية")
            ):
                res = validate_saudi_id(v)
                if not res.valid:
                    warnings.append(f"{k}: {res.error}")

        # 3. Pure read / navigation actions pass immediately
        if action_type.lower() in {"navigate", "scroll", "screenshot", "read", "wait"}:
            return ApprovalDecision(
                action_id=action_id,
                allowed=True,
                risk=ActionRisk.READ,
                decision="ALLOW",
                reason_en="Read-only observation action permitted.",
                reason_ar="إجراء قراءة فقط — مسموح تلقائياً.",
            )

        # 4. Check irreversible submit / wire transfer / Nafath triggers
        combined_target = f"{target_label} {url}".strip()
        is_irreversible = any(
            re.search(pat, combined_target, flags=re.IGNORECASE) for pat in IRREVERSIBLE_PATTERNS
        )
        is_explicit_draft = (
            str(values.get("mode", "")).upper() == "DRAFT"
            and not is_irreversible
        ) or (
            bool(
                re.search(
                    r"(مسودة|حفظ\s*الخيار|حفظ\s*مصفوفة|save\s*(draft|selection|matrix|ap\s*draft)|prepare\s*draft)",
                    target_label,
                    flags=re.IGNORECASE,
                )
            )
            and not is_irreversible
        )
        is_final_mode = str(values.get("mode", "")).upper() == "FINAL"
        requires_nafath = bool(
            re.search(r"(نفاذ|nafath|qiwa|قوى|absher|أبشر|etimad|اعتماد)", combined_target, flags=re.IGNORECASE)
        )
        over_amount_cap = (
            amount_sar is not None
            and amount_sar > self.max_auto_amount_sar
            and not is_explicit_draft
        )

        if is_irreversible or is_final_mode or over_amount_cap or (action_type.lower() == "submit" and not is_explicit_draft):
            norm_diff = {k: normalize_arabic_digits(v) if isinstance(v, str) else v for k, v in values.items()}
            return ApprovalDecision(
                action_id=action_id,
                allowed=False,
                risk=ActionRisk.IRREVERSIBLE_SUBMIT,
                decision="HALT_FOR_HUMAN_APPROVAL",
                reason_en=f"Halted before irreversible action '{target_label or action_type}'. Human sign-off required.",
                reason_ar=f"تم الإيقاف قبل الإجراء النهائي ({target_label or action_type}) بانتظار اعتماد المستخدم.",
                requires_nafath_2fa=requires_nafath,
                field_diff=norm_diff,
                validation_warnings=warnings,
            )

        # 5. Draft edits (filling fields, picking filters) are allowed unless validation fails critically
        return ApprovalDecision(
            action_id=action_id,
            allowed=len(warnings) == 0,
            risk=ActionRisk.DRAFT_WRITE,
            decision="ALLOW" if not warnings else "HALT_FOR_HUMAN_APPROVAL",
            reason_en="Draft form input permitted." if not warnings else f"Draft input failed Saudi field checks: {warnings}",
            reason_ar="تعبئة مسودة النموذج مسموحة." if not warnings else "فشل التحقق من صحة البيانات السعودية المدخلة.",
            field_diff=values,
            validation_warnings=warnings,
        )
