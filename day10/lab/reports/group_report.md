# Báo Cáo Nhóm — Lab Day 10: Data Pipeline & Data Observability

**Tên nhóm:** CS-IT-Ops Team (Mai Văn Thuyên)  
**Thành viên:**
| Tên | Vai trò (Day 10) | Email |
|-----|------------------|-------|
| Mai Văn Thuyên | Ingestion / Cleaning / Embed / Monitoring | mv-thuyen2004@github |

**Ngày nộp:** 2026-06-10  
**Repo:** Local  
**Độ dài khuyến nghị:** 600–1000 từ

---

## 1. Pipeline tổng quan (150–200 từ)

Nguồn dữ liệu raw của chúng tôi là file CSV export bẩn (`data/raw/policy_export_dirty.csv`) đại diện cho việc xuất dữ liệu thô từ 5 hệ thống nguồn CS và IT Helpdesk.

**Tóm tắt luồng:**
Dữ liệu raw đi qua bước Ingest -> làm sạch whitespace và lọc bỏ các văn bản rỗng (Rule 6). Sau đó lọc theo allowlist (Rule 1, cho phép thêm `access_control_sop` để tránh bị cách ly nhầm). Tiếp tục chuẩn hóa effective_date sang ISO (Rule 2) và lọc bỏ các bản HR cũ trước 2026 (Rule 3) hoặc chứa thông tin stale 10 ngày phép (Rule 4). Chúng tôi thêm bước làm sạch và cách ly các câu chứa "Nội dung không rõ ràng" hoặc "!!!" (Rule 7). Kế đến, chuẩn hóa thuật ngữ như `auto escalate` (Rule 8) và sửa lỗi lặp từ (Rule 9). Cuối cùng, chuẩn hóa ngày xuất `exported_at` (Rule 5). Dữ liệu sau khi validate thành công qua Expectation Suite sẽ được upsert (idempotent) vào ChromaDB và dọn dẹp các vector không còn tồn tại trong run hiện tại.

**Lệnh chạy một dòng:**
```bash
.venv\Scripts\python.exe etl_pipeline.py run
```

---

## 2. Cleaning & expectation (150–200 từ)

Chúng tôi thêm **3 cleaning rules mới** (Rule 7, Rule 8, Rule 9) và **2 expectations mới** (E7, E8) để đảm bảo chất lượng.

### 2a. Bảng metric_impact (bắt buộc — chống trivial)

| Rule / Expectation mới (tên ngắn) | Trước (số liệu) | Sau / khi inject (số liệu) | Chứng cứ (log / CSV / commit) |
|-----------------------------------|------------------|-----------------------------|-------------------------------|
| **Rule 7:** Quarantine unhelpful content | 0 record bị cách ly | 10 records bị cách ly | `reason: unhelpful_or_corrupt_text` trong quarantine CSV |
| **Rule 8:** Term standardization (auto escalate) | Distance retrieval = 0.4255 (Rank 8) | Distance retrieval = 0.2732 (Rank 1) | `grading_run.jsonl` câu `gq_d10_06` chuyển từ FAIL sang PASS |
| **Rule 9:** Deduplicate repeating "làm việc" | 3 duplicate chunks lọt vào DB | 3 duplicate chunks bị quarantine | `reason: duplicate_chunk_text` tăng trong quarantine CSV |
| **Expectation E7:** all_expected_doc_ids_present | Cho phép bỏ sót doc | HALT pipeline nếu thiếu 1 trong 5 doc nguồn | E7 check halt in `expectations.py` |
| **Expectation E8:** exported_at_iso_format | Cho phép lưu ngày sai format | HALT pipeline nếu exported_at không khớp YYYY-MM-DDTHH:MM:SS | E8 check halt in `expectations.py` |

**Rule chính (baseline + mở rộng):**
* Lọc allowlist, chuẩn hóa ngày tháng hiệu lực, loại trừ các phiên bản nghỉ phép năm 2025 (10 ngày) và sửa cửa sổ hoàn tiền từ 14 ngày về 7 ngày.
* Nhận diện và cho phép ingest `access_control_sop` để đáp ứng câu hỏi grading số 10.

**Ví dụ 1 lần expectation fail và cách xử lý:**
Lần chạy thử đầu tiên, pipeline dừng (HALT) do `hr_leave_no_stale_10d_annual` báo 2 lỗi vi phạm vì dữ liệu thô chứa bản ghi nghỉ phép 10 ngày ghi mốc hiệu lực 2026. Chúng tôi xử lý bằng cách bổ sung Rule 4: cách ly mọi dòng của HR leave chứa text "10 ngày phép năm".

---

## 3. Before / after ảnh hưởng retrieval hoặc agent (200–250 từ)

Chúng tôi đã thực hiện inject dữ liệu bẩn để kiểm chứng hệ thống (Sprint 3).

**Kịch bản inject:**
Chạy pipeline với tùy chọn `--no-refund-fix --skip-validate` để giữ nguyên thông tin hoàn tiền 14 ngày làm việc và lưu kết quả vào `after_inject_bad.csv`.

**Kết quả định lượng:**
* **Trước khi sửa (Injected Bad):** Khi hỏi "Khách hàng có bao nhiêu ngày để yêu cầu hoàn tiền...", kết quả Rank 1 trả về chứa `"14 ngày làm việc"` (stale info), khiến trường `hits_forbidden` báo `yes` (thất bại).
* **Sau khi sửa (Fixed Run):** Khi chạy pipeline chuẩn, nội dung 14 ngày làm việc được sửa hoàn toàn thành `"7 ngày làm việc"`. Kết quả Rank 1 trả về chứa `"7 ngày làm việc"` và `hits_forbidden` báo `no` (thành công).
* Xem thêm so sánh tại [after_inject_bad.csv](file:///d:/vinai/Lecture-Day-08-09-10/day10/lab/artifacts/eval/after_inject_bad.csv) và [after_fix_eval.csv](file:///d:/vinai/Lecture-Day-08-09-10/day10/lab/artifacts/eval/after_fix_eval.csv).

---

## 4. Freshness & monitoring (100–150 từ)

Chúng tôi thiết lập mức SLA freshness là 24 giờ kể từ thời điểm xuất dữ liệu mới nhất (`latest_exported_at`).
* **PASS:** Dữ liệu mới hơn 24 giờ.
* **FAIL:** Dữ liệu cũ hơn 24 giờ. 
Do dữ liệu raw kết thúc ở ngày `2026-04-11` mà thời điểm chạy là `2026-06-10` nên kiểm tra báo **FAIL** (age_hours = 1447.7h > 24h). Điều này giúp phát hiện kịp thời sự cố đứt gãy luồng đồng bộ từ các hệ thống nguồn.

---

## 5. Liên hệ Day 09 (50–100 từ)

Dữ liệu sau khi embed được đẩy trực tiếp vào collection `day10_kb` thuộc ChromaDB được khởi tạo bởi `etl_pipeline.py`. Cơ sở dữ liệu này có thể được tích hợp trực tiếp làm nguồn tri thức (Knowledge Base) sạch cho Agent Day 09, giúp Agent trả lời chính xác các chính sách IT/HR mới nhất mà không sợ đọc nhầm tài liệu cũ.

---

## 6. Rủi ro còn lại & việc chưa làm

* Chưa xây dựng giao diện hiển thị báo cáo tự động cho Quality Report.
* Cần cơ chế tự động Rollback cơ sở dữ liệu về phiên bản sạch trước đó khi pipeline bị HALT ở giữa tiến trình.
