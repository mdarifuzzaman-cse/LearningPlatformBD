"""
Payment approval / rejection & bKash/Nagad SMS auto-verification service.

Dual Verification Flow (Auto + Manual):
1. Student sends money to Personal bKash / Nagad and submits TrxID at checkout.
2. Admin's Android phone forwards incoming bKash / Nagad credit SMS to our
   authenticated webhook endpoint (/courses/payments/sms-webhook/).
3. Two-way atomic matching unlocks the paid course instantly:
   - If the SMS arrived first -> checkout matches it immediately -> PAID!
   - If the student submitted checkout first -> incoming SMS matches it -> PAID!
4. Manual Verification System remains 100% active at all times as fallback:
   Admin can still Approve or Reject any PENDING payment with 1 click.
"""

from decimal import Decimal, InvalidOperation
import re

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import (
    Course,
    Enrollment,
    IncomingPaymentSMS,
    Payment,
)


# ==========================================================
# APPROVE
# ==========================================================

def approve_payment(payment, reviewer=None, note=""):
    """
    Mark a payment as PAID and grant course access.

    Idempotent: returns False when the payment was already PAID
    or REJECTED. Returns True when this call changed the state.
    """

    if payment.status != "PENDING":

        return False

    payment.status = "PAID"

    payment.reviewed_by = reviewer

    payment.reviewed_at = timezone.now()

    if note:

        payment.reviewer_note = note

    # ------------------------------------------------------
    # Grant access: create the enrollment or upgrade it.
    # ------------------------------------------------------

    enrollment, created = Enrollment.objects.get_or_create(

        student=payment.student,

        course=payment.course,

        defaults={
            "payment_status": "PAID",
            "status": "ACTIVE",
            "progress": 0,
        },

    )

    if not created and enrollment.payment_status != "PAID":

        enrollment.payment_status = "PAID"

        enrollment.status = "ACTIVE"

        enrollment.save(
            update_fields=[
                "payment_status",
                "status",
            ],
        )

    payment.enrollment = enrollment

    payment.save(
        update_fields=[
            "status",
            "reviewed_by",
            "reviewed_at",
            "reviewer_note",
            "enrollment",
            "updated_at",
        ],
    )

    # ------------------------------------------------------
    # Keep the public student counter in sync (once).
    # ------------------------------------------------------

    if created:

        Course.objects.filter(

            pk=payment.course_id,

        ).update(

            total_students=F("total_students") + 1,

        )

    return True


# ==========================================================
# REJECT
# ==========================================================

def reject_payment(payment, reviewer=None, note=""):
    """
    Reject a pending payment. No access is granted.
    """

    if payment.status != "PENDING":

        return False

    payment.status = "REJECTED"

    payment.reviewed_by = reviewer

    payment.reviewed_at = timezone.now()

    if note:

        payment.reviewer_note = note

    payment.save(
        update_fields=[
            "status",
            "reviewed_by",
            "reviewed_at",
            "reviewer_note",
            "updated_at",
        ],
    )

    return True


# ==========================================================
# bKash / NAGAD / ROCKET SMS PARSER
# ==========================================================

_CREDIT_KEYWORDS = (
    "received",
    "money received",
    "cash in",
    "cash-in",
    "credited",
)

_BLOCKED_KEYWORDS = (
    "cash out",
    "cash-out",
    "send money tk",
    "you have sent",
    "sent tk",
    "otp",
    "verification code",
    "one time password",
    "mobile recharge",
    "bill payment",
    "pin is",
)

_TRX_RE = re.compile(
    r"(?:TrxID|TxnID|Txn\s*ID|Trx\s*ID|TransID|Transaction\s*ID)\s*[:#\-]?\s*([A-Za-z0-9]{6,25})",
    re.IGNORECASE,
)

_PRIMARY_AMOUNT_RE = re.compile(
    r"(?:received(?:\s+payment)?|cash[\s\-]?in|amount)\s*[:\-]?\s*(?:Tk\.?|BDT|৳)?\s*([\d,]+(?:\.\d{1,2})?)",
    re.IGNORECASE,
)

_FALLBACK_AMOUNT_RE = re.compile(
    r"(?:Tk\.?|BDT|৳)\s*([\d,]+(?:\.\d{1,2})?)",
    re.IGNORECASE,
)

_SENDER_PHONE_RE = re.compile(
    r"(?:from|sender|uddokta|a/c|account)\s*[:\-]?\s*(?:\+?88)?(01[3-9]\d{8})",
    re.IGNORECASE,
)


def _detect_wallet_method(raw_message, sms_sender=""):
    combined = f"{sms_sender or ''} {raw_message or ''}".lower()
    if "bkash" in combined or "16247" in combined:
        return "BKASH"
    if "nagad" in combined or "16167" in combined:
        return "NAGAD"
    if "rocket" in combined or "16216" in combined or "dbbl" in combined:
        return "ROCKET"
    # Infer from TrxID/TxnID conventions when sender wasn't passed
    if re.search(r"\bTrxID\b", raw_message or ""):
        return "BKASH"
    if re.search(r"\bTxnID\b", raw_message or ""):
        return "NAGAD"
    return "UNKNOWN"


def parse_payment_sms(raw_message, sms_sender=""):
    """
    Parse an incoming bKash / Nagad / Rocket credit SMS into structured fields.
    Strictly rejects outgoing debit SMSs, Cash Out, OTPs, and promo messages.
    """
    message = (raw_message or "").strip()
    lower = message.lower()

    method = _detect_wallet_method(message, sms_sender=sms_sender)

    result = {
        "is_credit": False,
        "method": method,
        "trx_id": "",
        "amount": Decimal("0.00"),
        "sender_number": "",
    }

    if not message:
        return result

    if any(bad in lower for bad in _BLOCKED_KEYWORDS):
        return result

    if not any(good in lower for good in _CREDIT_KEYWORDS):
        return result

    trx_match = _TRX_RE.search(message)
    if trx_match:
        result["trx_id"] = trx_match.group(1).strip().upper()

    # Extract amount strictly before Balance / Fee so wallet balance is never read
    before_balance = re.split(r"\b(?:fee|balance|comm)\b", message, maxsplit=1, flags=re.IGNORECASE)[0]
    amt_match = _PRIMARY_AMOUNT_RE.search(before_balance) or _FALLBACK_AMOUNT_RE.search(before_balance)
    if amt_match:
        raw_amt = amt_match.group(1).replace(",", "")
        try:
            result["amount"] = Decimal(raw_amt).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError):
            result["amount"] = Decimal("0.00")

    phone_match = _SENDER_PHONE_RE.search(message)
    if phone_match:
        result["sender_number"] = phone_match.group(1)

    if (
        result["method"] in ("BKASH", "NAGAD", "ROCKET")
        and result["trx_id"]
        and result["amount"] > Decimal("0.00")
    ):
        result["is_credit"] = True

    return result


# ==========================================================
# TWO-WAY ATOMIC AUTO-VERIFICATION
# ==========================================================

def record_and_match_incoming_sms(raw_message, sms_sender=""):
    """
    Record an incoming SMS forwarded by the admin's Android phone and
    immediately auto-approve a matching PENDING Payment if one exists.

    Returns (sms_record, matched_payment_or_None, newly_approved_bool).
    """
    parsed = parse_payment_sms(raw_message, sms_sender=sms_sender)

    if not parsed["is_credit"]:
        sms = IncomingPaymentSMS.objects.create(
            method=parsed["method"],
            sms_sender=(sms_sender or "")[:60],
            sender_number=parsed["sender_number"],
            trx_id=parsed["trx_id"],
            amount=parsed["amount"],
            raw_message=(raw_message or "").strip(),
            status="IGNORED",
        )
        return sms, None, False

    with transaction.atomic():
        # Idempotent handling if MacroDroid / SMS Forwarder retries the same SMS
        existing = (
            IncomingPaymentSMS.objects.select_for_update()
            .filter(method=parsed["method"], trx_id__iexact=parsed["trx_id"])
            .first()
        )
        if existing:
            if existing.status == "UNMATCHED":
                matched_payment, approved = _match_sms_to_pending_payment(existing)
                return existing, matched_payment, approved
            return existing, existing.matched_payment, False

        sms = IncomingPaymentSMS.objects.create(
            method=parsed["method"],
            sms_sender=(sms_sender or "")[:60],
            sender_number=parsed["sender_number"],
            trx_id=parsed["trx_id"],
            amount=parsed["amount"],
            raw_message=(raw_message or "").strip(),
            status="UNMATCHED",
        )
        matched_payment, approved = _match_sms_to_pending_payment(sms)
        return sms, matched_payment, approved


def _match_sms_to_pending_payment(sms):
    """
    Internal helper (call inside transaction.atomic()):
    Find a PENDING Payment matching this SMS (same wallet, same TrxID,
    received amount >= course price) and approve it automatically.
    """
    pending = (
        Payment.objects.select_for_update()
        .select_related("student", "course")
        .filter(
            status="PENDING",
            method=sms.method,
            trx_id__iexact=sms.trx_id,
            amount__lte=sms.amount,
        )
        .first()
    )
    if not pending:
        return None, False

    note = f"Auto-verified via {sms.get_method_display()} SMS (TrxID {sms.trx_id}, Tk {sms.amount})"
    approved = approve_payment(pending, reviewer=None, note=note)
    if approved:
        sms.status = "MATCHED"
        sms.matched_payment = pending
        sms.matched_at = timezone.now()
        sms.save(update_fields=["status", "matched_payment", "matched_at"])
        return pending, True
    return None, False


def try_auto_verify_payment(payment):
    """
    Called immediately after a student submits a Payment at checkout.
    If a matching UNMATCHED IncomingPaymentSMS already arrived from the
    admin's phone, approves the payment and unlocks the course right away.

    Returns True if auto-verified and approved, False if left PENDING
    (waiting for later SMS or manual admin review).
    """
    with transaction.atomic():
        locked_payment = (
            Payment.objects.select_for_update()
            .select_related("student", "course")
            .filter(pk=payment.pk, status="PENDING")
            .first()
        )
        if not locked_payment:
            return False

        matching_sms = (
            IncomingPaymentSMS.objects.select_for_update()
            .filter(
                status="UNMATCHED",
                method=locked_payment.method,
                trx_id__iexact=locked_payment.trx_id,
                amount__gte=locked_payment.amount,
            )
            .first()
        )
        if not matching_sms:
            return False

        note = (
            f"Auto-verified via {matching_sms.get_method_display()} SMS "
            f"(TrxID {matching_sms.trx_id}, Tk {matching_sms.amount})"
        )
        approved = approve_payment(locked_payment, reviewer=None, note=note)
        if approved:
            matching_sms.status = "MATCHED"
            matching_sms.matched_payment = locked_payment
            matching_sms.matched_at = timezone.now()
            matching_sms.save(update_fields=["status", "matched_payment", "matched_at"])
            return True

        return False
