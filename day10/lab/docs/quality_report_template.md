# Quality report — Lab Day 10 (nhóm)

**run_id:** 2026-06-10T07-43Z  
**Ngày:** 2026-06-10

---

## 1. Tóm tắt số liệu

| Chỉ số | Trước (Corrupt Run) | Sau (Clean Run) | Ghi chú |
|--------|---------------------|-----------------|---------|
| raw_records | 247 | 247 | Dữ liệu raw không đổi |
| cleaned_records | 34 | 34 | Bằng nhau nhưng dữ liệu clean run sạch hơn |
| quarantine_records | 213 | 213 | Các dòng lỗi được cách ly thành công |
| Expectation halt? | OK (Skip Validate) | OK (Passed) | Clean run pass toàn bộ expectations |

---

## 2. Before / after retrieval (bắt buộc)

* Chi tiết kết quả so sánh trước và sau khi fix:
  * Trước (Corrupted): [after_inject_bad.csv](file:///d:/vinai/Lecture-Day-08-09-10/day10/lab/artifacts/eval/after_inject_bad.csv)
  * Sau (Fixed): [after_fix_eval.csv](file:///d:/vinai/Lecture-Day-08-09-10/day10/lab/artifacts/eval/after_fix_eval.csv)

### Câu hỏi then chốt: refund window (`q_refund_window`)
* **Trước:**
  * `top1_doc_id`: `policy_refund_v4`
  * `contains_expected`: `yes`
  * `hits_forbidden`: `yes` (Chứa "14 ngày làm việc" - vi phạm chính sách)
  * `top1_preview`: `Yêu cầu hoàn tiền được chấp nhận trong vòng 14 ngày làm việc kể từ xác nhận đơn.`
* **Sau:**
  * `top1_doc_id`: `policy_refund_v4`
  * `contains_expected`: `yes`
  * `hits_forbidden`: `no` (Hoàn toàn sạch "14 ngày làm việc")
  * `top1_preview`: `Yêu cầu được gửi trong vòng 7 ngày làm việc kể từ thời điểm xác nhận đơn hàng.`

### Versioning HR: `q_hr_annual_leave_under3`
* **Trước & Sau:** Đều trả về `"Nhân viên dưới 3 năm kinh nghiệm được 12 ngày phép năm theo chính sách 2026."` do đã loại bỏ hoàn toàn các record 2025 có chứa `"10 ngày phép năm"` ra khỏi database sạch.

---

## 3. Freshness & monitor

* **Kết quả:** `freshness_check=FAIL`
* **Lý do:** Bản ghi mới nhất xuất lúc `2026-04-11T00:00:00`, trễ hơn thời gian hiện tại 1447 giờ so với SLA cam kết là 24 giờ. Hệ thống cảnh báo thành công dữ liệu bị trễ (Freshness SLA Exceeded).

---

## 4. Corruption inject (Sprint 3)

* **Mô tả:** Chạy pipeline với tùy chọn `--no-refund-fix --skip-validate`.
* **Kết quả:**
  * Pipeline không thực hiện rewrite `14 ngày làm việc -> 7 ngày làm việc`.
  * Expectation `refund_no_stale_14d_window` báo `FAIL (halt)`.
  * Do dùng `--skip-validate`, pipeline không dừng mà vẫn embed dữ liệu bẩn vào DB, dẫn đến việc Agent bị trích xuất nhầm thông tin 14 ngày phép (hits_forbidden=yes).

---

## 5. Hạn chế & việc chưa làm

* Chưa tự động gửi alert qua Slack webhook thực tế khi freshness hoặc quality check báo FAIL.
* Cần tích hợp công cụ kiểm thử chất lượng nâng cao (như Great Expectations) cho các schema phức tạp hơn.
