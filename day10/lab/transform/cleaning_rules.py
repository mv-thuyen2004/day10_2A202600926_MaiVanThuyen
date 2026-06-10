"""
Cleaning rules — raw export → cleaned rows + quarantine.

Baseline gồm các failure mode mở rộng (allowlist doc_id, parse ngày, HR stale version).
Sinh viên thêm ≥3 rule mới: mỗi rule phải ghi `metric_impact` (xem README — chống trivial).
"""

from __future__ import annotations

import csv
import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

# Khớp export hợp lệ trong lab (mở rộng khi nhóm thêm doc mới — phải đồng bộ contract).
ALLOWED_DOC_IDS = frozenset(
    {
        "policy_refund_v4",
        "sla_p1_2026",
        "it_helpdesk_faq",
        "hr_leave_policy",
        "access_control_sop",
    }
)

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DMY_SLASH = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
_ISO_DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")
_ISO_DATETIME_SLASH = re.compile(r"^(\d{4})/(\d{2})/(\d{2})T(\d{2}):(\d{2}):(\d{2})$")


def _norm_text(s: str) -> str:
    return " ".join((s or "").strip().split()).lower()


def _stable_chunk_id(doc_id: str, chunk_text: str, seq: int) -> str:
    h = hashlib.sha256(f"{doc_id}|{chunk_text}|{seq}".encode("utf-8")).hexdigest()[:16]
    return f"{doc_id}_{seq}_{h}"


def _normalize_effective_date(raw: str) -> Tuple[str, str]:
    """
    Trả về (iso_date, error_reason).
    iso_date rỗng nếu không parse được.
    """
    s = (raw or "").strip()
    if not s:
        return "", "empty_effective_date"
    if _ISO_DATE.match(s):
        return s, ""
    m = _DMY_SLASH.match(s)
    if m:
        dd, mm, yyyy = m.group(1), m.group(2), m.group(3)
        return f"{yyyy}-{mm}-{dd}", ""
    return "", "invalid_effective_date_format"


def _normalize_exported_at(raw: str) -> Tuple[str, str]:
    """
    Trả về (iso_datetime, error_reason).
    iso_datetime rỗng nếu không parse được.
    """
    s = (raw or "").strip()
    if not s:
        return "", "empty_exported_at"
    if _ISO_DATETIME.match(s):
        return s, ""
    
    # Check for YYYY/MM/DD format
    m = _ISO_DATETIME_SLASH.match(s)
    if m:
        yyyy, mm, dd, hh, mins, ss = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)
        return f"{yyyy}-{mm}-{dd}T{hh}:{mins}:{ss}", ""
    
    # Try parsing other formats or return error
    return "", "invalid_exported_at_format"


def load_raw_csv(path: Path) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append({k: (v or "").strip() for k, v in r.items()})
    return rows


def clean_rows(
    rows: List[Dict[str, str]],
    *,
    apply_refund_window_fix: bool = True,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Trả về (cleaned, quarantine).

    Baseline (mở rộng theo narrative Day 10):
    1) Quarantine: doc_id không thuộc allowlist (export lạ / catalog sai).
    2) Chuẩn hoá effective_date sang YYYY-MM-DD; quarantine nếu không parse được.
    3) Quarantine: chunk hr_leave_policy có effective_date < 2026-01-01 (bản HR cũ / conflict version).
    4) Quarantine: chunk hr_leave_policy chứa thông tin "10 ngày phép năm" (stale text từ bản HR 2025).
    5) Chuẩn hoá exported_at sang YYYY-MM-DDTHH:MM:SS; quarantine nếu không parse được.
    6) Làm sạch chunk_text: loại bỏ các khoảng trắng thừa/dòng trống.
    7) Quarantine: chunk_text rỗng hoặc effective_date rỗng sau chuẩn hoá.
    8) Loại trùng nội dung chunk_text (giữ bản đầu).
    9) Fix stale refund: policy_refund_v4 chứa '14 ngày làm việc' → 7 ngày.
    """
    quarantine: List[Dict[str, Any]] = []
    seen_text: set[str] = set()
    cleaned: List[Dict[str, Any]] = []
    seq = 0

    for raw in rows:
        doc_id = raw.get("doc_id", "")
        text = raw.get("chunk_text", "")
        eff_raw = raw.get("effective_date", "")
        exported_at = raw.get("exported_at", "")

        # Rule 6: Clean/normalize chunk_text whitespace and check if missing
        cleaned_text = " ".join((text or "").strip().split())
        if not cleaned_text:
            quarantine.append({**raw, "reason": "missing_chunk_text"})
            continue

        # Rule 1: Allowlist doc_ids
        if doc_id not in ALLOWED_DOC_IDS:
            quarantine.append({**raw, "reason": "unknown_doc_id"})
            continue

        # Rule 2: Normalize effective date
        eff_norm, eff_err = _normalize_effective_date(eff_raw)
        if eff_err == "empty_effective_date":
            quarantine.append({**raw, "reason": "missing_effective_date"})
            continue
        if eff_err == "invalid_effective_date_format":
            quarantine.append({**raw, "reason": eff_err, "effective_date_raw": eff_raw})
            continue

        # Rule 3: Quarantine stale HR policies based on effective date
        if doc_id == "hr_leave_policy" and eff_norm < "2026-01-01":
            quarantine.append(
                {
                    **raw,
                    "reason": "stale_hr_policy_effective_date",
                    "effective_date_normalized": eff_norm,
                }
            )
            continue

        # Rule 4: Quarantine stale HR leave policy text (containing 10 ngày phép năm)
        if doc_id == "hr_leave_policy" and "10 ngày phép năm" in text:
            quarantine.append(
                {
                    **raw,
                    "reason": "stale_hr_policy_text",
                }
            )
            continue

        # Rule 7: Quarantine unhelpful or corrupt text (containing "Nội dung không rõ ràng" or "!!!")
        if "nội dung không rõ ràng:" in text.lower() or "!!!" in text:
            quarantine.append(
                {
                    **raw,
                    "reason": "unhelpful_or_corrupt_text",
                }
            )
            continue

        # Rule 8: Term standardization/Synonym Appending (bridge semantic gap)
        # Standardize P1 escalation chunk to align with canonical document and search queries
        standardized_text = cleaned_text
        if "escalation p1: tự động escalate" in standardized_text.lower():
            standardized_text = "Nếu không có phản hồi với ticket P1 sau 10 phút thì hệ thống auto escalate (tự động escalate) lên Senior Engineer."
        elif "tự động escalate" in standardized_text.lower():
            standardized_text += " (auto escalate)"

        # Rule 9: Clean adjacent repeating phrases (typo correction, e.g. "làm việc làm việc" -> "làm việc")
        while "làm việc làm việc" in standardized_text.lower():
            # Find the case-preserved match and replace it
            match = re.search(r"(làm việc\s+làm việc)", standardized_text, re.IGNORECASE)
            if match:
                standardized_text = standardized_text.replace(match.group(1), "làm việc")
            else:
                break

        # Rule 5: Normalize exported_at and quarantine if invalid
        exp_norm, exp_err = _normalize_exported_at(exported_at)
        if exp_err == "empty_exported_at":
            quarantine.append({**raw, "reason": "missing_exported_at"})
            continue
        if exp_err == "invalid_exported_at_format":
            quarantine.append({**raw, "reason": exp_err, "exported_at_raw": exported_at})
            continue

        key = _norm_text(standardized_text)
        if key in seen_text:
            quarantine.append({**raw, "reason": "duplicate_chunk_text"})
            continue
        seen_text.add(key)

        fixed_text = standardized_text
        if apply_refund_window_fix and doc_id == "policy_refund_v4":
            if "14 ngày làm việc" in fixed_text:
                fixed_text = fixed_text.replace(
                    "14 ngày làm việc",
                    "7 ngày làm việc",
                )
                fixed_text += " [cleaned: stale_refund_window]"

        seq += 1
        cleaned.append(
            {
                "chunk_id": _stable_chunk_id(doc_id, fixed_text, seq),
                "doc_id": doc_id,
                "chunk_text": fixed_text,
                "effective_date": eff_norm,
                "exported_at": exp_norm,
            }
        )

    return cleaned, quarantine


def write_cleaned_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("chunk_id,doc_id,chunk_text,effective_date,exported_at\n", encoding="utf-8")
        return
    fieldnames = ["chunk_id", "doc_id", "chunk_text", "effective_date", "exported_at"]
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})


def write_quarantine_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("chunk_id,doc_id,chunk_text,effective_date,exported_at,reason\n", encoding="utf-8")
        return
    keys: List[str] = []
    seen_k: set[str] = set()
    for r in rows:
        for k in r.keys():
            if k not in seen_k:
                seen_k.add(k)
                keys.append(k)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore", restval="")
        w.writeheader()
        for r in rows:
            w.writerow(r)
