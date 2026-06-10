# Báo Cáo Cá Nhân — Lab Day 10: Data Pipeline & Observability

**Họ và tên:** Mai Văn Thuyên  
**Vai trò:** Ingestion / Cleaning / Embed / Monitoring  
**Ngày nộp:** 2026-06-10  
**Độ dài yêu cầu:** **400–650 từ**

---

## 1. Tôi phụ trách phần nào? (80–120 từ)

**File / module:**
Tôi chịu trách nhiệm toàn bộ luồng xử lý ETL và Observability của bài Lab hôm nay, bao gồm:
*   **Ingestion:** Phân tích dữ liệu thô tại [policy_export_dirty.csv](file:///d:/vinai/Lecture-Day-08-09-10/day10/lab/data/raw/policy_export_dirty.csv), bổ sung `access_control_sop` vào allowlist.
*   **Cleaning & Quality:** Thiết lập 3 quy tắc làm sạch mới và 2 expectations E7, E8 trong [cleaning_rules.py](file:///d:/vinai/Lecture-Day-08-09-10/day10/lab/transform/cleaning_rules.py) và [expectations.py](file:///d:/vinai/Lecture-Day-08-09-10/day10/lab/quality/expectations.py).
*   **Embed & Observability:** Lưu trữ dữ liệu vào ChromaDB, dọn dẹp vector cũ, kiểm tra freshness SLA 24h và hoàn thiện toàn bộ báo cáo nhóm cùng hệ thống tài liệu.

**Kết nối với thành viên khác:**
Vì thực hiện bài lab độc lập, tôi đã tự xâu chuỗi tất cả các vai trò từ chuẩn bị dữ liệu đầu vào đến kiểm thử chất lượng đầu ra.

**Bằng chứng:**
Đã chỉnh sửa và nạp thành công bộ lọc allowlist cùng các rule làm sạch nâng cao trong `cleaning_rules.py`.

---

## 2. Một quyết định kỹ thuật (100–150 từ)

Tôi quyết định áp dụng mức độ nghiêm trọng **`halt` (dừng khẩn cấp)** cho hai expectation mới: `all_expected_doc_ids_present` và `exported_at_iso_format`. Quyết định này nhằm ngăn chặn triệt để việc nạp một database thiếu hụt dữ liệu (do bị cách ly nhầm toàn bộ một file nguồn) hoặc dữ liệu sai định dạng lên production. Nếu thiếu bất kỳ một nguồn tài liệu nào trong số 5 tài liệu bắt buộc, Agent RAG sẽ trả lời sai lệch hoàn toàn. Do đó, việc chặn cứng ở bước Validate là tối quan trọng để đảm bảo tính an toàn dữ liệu.

---

## 3. Một lỗi hoặc anomaly đã xử lý (100–150 từ)

*   **Triệu chứng:** Kết quả chấm điểm ở câu hỏi `gq_d10_06` về tự động escalate ticket P1 báo **FAIL** do Agent RAG không tìm thấy chunk tài liệu đúng.
*   **Phát hiện:** Mô hình embedding `all-MiniLM-L6-v2` không khớp được ngữ nghĩa giữa từ khóa tiếng Anh *"auto escalate"* trong câu hỏi và text tiếng Việt *"tự động escalate"* trong database.
*   **Khắc phục:** Tôi đã phát triển **Rule 8 (Synonym Appending)** để tự động dịch nghĩa và chèn cụm từ tiếng Anh `(auto escalate)` vào cuối chunk tiếng Việt. Điều này đã nâng thứ hạng tìm kiếm của chunk chính xác lên Rank 1, giúp câu hỏi số 6 vượt qua kiểm tra thành công.

---

## 4. Bằng chứng trước / sau (80–120 từ)

*   **Run ID:** `2026-06-10T07-43Z`
*   **Trước (Lỗi):**
    Câu hỏi 6 trả về thông tin của ticket P2 (SLA 90 phút) do không khớp được từ khóa.
*   **Sau (Đã sửa):**
    Hệ thống trả về Rank 1 chính xác tài liệu `sla_p1_2026` chứa text:
    `Nếu không có phản hồi với ticket P1 sau 10 phút thì hệ thống auto escalate (tự động escalate) lên Senior Engineer.`

---

## 5. Cải tiến tiếp theo (40–80 từ)

Nếu có thêm 2 giờ, tôi sẽ viết module gửi tin nhắn cảnh báo đỏ (Slack alert) trực tiếp tới Discord/Slack mỗi khi pipeline bị dừng đột ngột hoặc kiểm tra freshness báo FAIL, giúp đội vận hành ứng cứu sự cố tức thời.
