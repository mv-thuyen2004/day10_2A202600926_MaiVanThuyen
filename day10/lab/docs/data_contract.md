# Data contract — Lab Day 10

This document defines the schema, expectations, and SLAs for the helpdesk knowledge base chunk export.

---

## 1. Nguồn dữ liệu (source map)

| Nguồn | Phương thức ingest | Failure mode chính | Metric / alert |
|-------|-------------------|-------------------|----------------|
| `policy_refund_v4` | CSV Export / Script | Chứa chunk stale 14 ngày (bản v3) hoặc lặp từ | `refund_no_stale_14d_window` (halt) |
| `sla_p1_2026` | CSV Export / Script | Lệch term (tự động escalate vs auto escalate) | `all_expected_doc_ids_present` (halt) |
| `it_helpdesk_faq` | CSV Export / Script | Trùng lặp bản ghi, thiếu ngày hiệu lực | `no_duplicate_chunk_text` (warn) |
| `hr_leave_policy` | CSV Export / Script | Chứa phép năm cũ 10 ngày (stale HR 2025) | `hr_leave_no_stale_10d_annual` (halt) |
| `access_control_sop` | CSV Export / Script | Bị pipeline quarantine nhầm do thiếu allowlist | `all_expected_doc_ids_present` (halt) |

---

## 2. Schema cleaned

| Cột | Kiểu | Bắt buộc | Ghi chú |
|-----|------|----------|---------|
| chunk_id | string | Có | Khóa chính duy nhất dạng hash `{doc_id}_{seq}_{hash}` |
| doc_id | string | Có | Tên tài liệu logic (allowlist: 5 nguồn chính) |
| chunk_text | string | Có | Nội dung chunk đã được làm sạch khoảng trắng và typo |
| effective_date | date | Có | Ngày hiệu lực định dạng YYYY-MM-DD |
| exported_at | datetime | Có | Ngày xuất dữ liệu định dạng ISO 8601 |

---

## 3. Quy tắc quarantine vs drop

* **Quarantine:** Tất cả các dòng dữ liệu không đạt yêu cầu định dạng ngày, doc_id lạ, hoặc chứa nội dung stale sẽ bị cách ly ra file `quarantine_*.csv`.
* **Drop/Pruning:** Khi cập nhật vector store, các chunk cũ không còn xuất hiện trong cleaned CSV của run hiện tại sẽ bị xóa khỏi Chroma DB để tránh mồi cũ gây nhiễu cho Agent.

---

## 4. Phiên bản & canonical

* **Source of truth:** Các file text gốc nằm tại [data/docs/](file:///d:/vinai/Lecture-Day-08-09-10/day10/lab/data/docs/).
* **Version Control:** Cắt bỏ mọi dữ liệu HR leave trước ngày 2026-01-01 và mọi chính sách refund 14 ngày.
