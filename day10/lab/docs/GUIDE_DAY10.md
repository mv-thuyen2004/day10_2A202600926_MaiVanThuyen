# Cẩm Nang Toàn Diện — Hiểu và Vận Hành Lab Day 10

Tài liệu này giúp bạn hiểu từ gốc rễ bài lab **Day 10: Data Pipeline & Data Observability**, cách hoạt động của mã nguồn và ý nghĩa các phần việc đã triển khai.

---

## 1. Ý nghĩa cốt lõi của bài Lab Day 10

Ở các ngày trước (Day 08 & 09), bạn đã xây dựng hệ thống **RAG (Retrieval-Augmented Generation)** và **Multi-Agent** để làm trợ lý CS + IT Helpdesk trả lời câu hỏi của người dùng. 

Tuy nhiên, trong thực tế doanh nghiệp:
* Dữ liệu tri thức không nằm sẵn dạng text sạch, mà thường được xuất tự động (export) từ nhiều database/API khác nhau.
* Dữ liệu xuất bản này cực kỳ **"bẩn"**: có lỗi định dạng ngày tháng, trùng lặp dòng, văn bản bị lỗi font/chữ lạ, hoặc chứa các **chính sách đã lỗi thời** (stale data).
* Nếu nạp trực tiếp đống dữ liệu bẩn này vào Vector Database, Agent của bạn sẽ lấy ra thông tin sai lệch và trả lời sai cho khách hàng.

**Mục tiêu của Day 10:** Xây dựng một **Data Pipeline (luồng ETL)** để tự động làm sạch (Clean), kiểm định chất lượng (Validate/Expectations), nạp dữ liệu sạch vào DB (Embed) và theo dõi độ tươi mới của dữ liệu (Freshness SLA).

---

## 2. Dữ liệu bẩn trong bài Lab này có gì?

File dữ liệu thô đầu vào là [data/raw/policy_export_dirty.csv](file:///d:/vinai/Lecture-Day-08-09-10/day10/lab/data/raw/policy_export_dirty.csv) chứa **247 dòng**. Qua phân tích, file này có các lỗi nghiêm trọng sau:

1.  **Thiếu nguồn hợp lệ:** Văn bản cấp quyền hệ thống `access_control_sop` bị pipeline bỏ qua (quarantine nhầm) do thiếu trong cấu hình cho phép.
2.  **Thông tin cũ (Stale Data):**
    *   *Chính sách hoàn tiền (Refund Policy):* Chứa cả chính sách cũ (14 ngày làm việc) và chính sách mới (7 ngày làm việc).
    *   *Chính sách nhân sự (HR Leave):* Chứa phiên bản cũ 2025 (quy định nhân viên dưới 3 năm kinh nghiệm được 10 ngày phép) xung đột với phiên bản mới 2026 (12 ngày phép).
3.  **Lỗi kỹ thuật:**
    *   Định dạng ngày hiệu lực (`effective_date`) lộn xộn (lúc thì `YYYY-MM-DD`, lúc thì `DD/MM/YYYY`, lúc thì rỗng).
    *   Nội dung chứa các cụm từ rác như `"Nội dung không rõ ràng:"` hoặc `"!!!"`.
    *   Lỗi lặp từ do hệ thống trích xuất lỗi (ví dụ: `"làm việc làm việc làm việc"`).
    *   Thời gian export dữ liệu (`exported_at`) bị sai định dạng ngăn cách bằng dấu `/` thay vì `-`.

---

## 3. Luồng hoạt động của Pipeline (ETL)

Khi bạn chạy lệnh:
```bash
python etl_pipeline.py run
```
Pipeline sẽ đi qua 4 bước khép kín sau:

```
[ Đọc CSV thô ] ──> [ Làm sạch (Transform) ] ──> [ Kiểm định (Quality) ] ──> [ Nạp Vector DB ]
                         │                               │
                         ▼                               ▼
                 [ Cách ly dữ liệu lỗi ]        [ HALT (Dừng khẩn cấp) ]
                 (quarantine_*.csv)             (Nếu phát hiện lỗi nặng)
```

### Bước 3.1: Ingest & Transform (Làm sạch)
Pipeline chạy qua từng dòng của CSV và áp dụng các bộ lọc (nằm trong [cleaning_rules.py](file:///d:/vinai/Lecture-Day-08-09-10/day10/lab/transform/cleaning_rules.py)):
*   **Lọc Allowlist:** Chỉ cho phép 5 tài liệu hợp lệ (`policy_refund_v4`, `sla_p1_2026`, `it_helpdesk_faq`, `hr_leave_policy`, `access_control_sop`). Các mã tài liệu lạ sẽ bị đẩy sang file cách ly (quarantine).
*   **Định dạng lại ngày tháng:** Chuyển tất cả ngày hiệu lực và ngày xuất dữ liệu về định dạng chuẩn ISO.
*   **Xử lý Stale:** Cách ly các dòng thuộc bản HR 2025 có chữ "10 ngày phép năm". Sửa chữ "14 ngày làm việc" thành "7 ngày làm việc" cho chính sách hoàn tiền.
*   **Loại bỏ rác:** Loại bỏ các cụm từ `"Nội dung không rõ ràng:"` hoặc `"!!!"`. Sửa lỗi lặp từ `"làm việc làm việc"`.
*   **Deduplication:** Lọc trùng lặp nội dung. Chỉ giữ lại bản ghi xuất hiện đầu tiên.
*   *Kết quả:* Dữ liệu thô từ **247 dòng** được lọc sạch chỉ còn **34 dòng chất lượng** (44 dòng nếu tính cả đợt chạy trước khi sửa lỗi lặp từ), còn lại **213 dòng lỗi bị cách ly** sang thư mục `artifacts/quarantine/`.

### Bước 3.2: Quality Validation (Kiểm định)
Dữ liệu sau khi làm sạch tiếp tục đi qua bộ lọc kiểm định chất lượng (nằm trong [expectations.py](file:///d:/vinai/Lecture-Day-08-09-10/day10/lab/quality/expectations.py)). Bộ lọc này kiểm tra các luật nghiêm ngặt:
*   `min_one_row`: Phải có ít nhất 1 dòng dữ liệu sạch đầu ra.
*   `no_empty_doc_id`: Không được có doc_id rỗng.
*   `hr_leave_no_stale_10d_annual`: Không được tồn tại bất kỳ dòng nào chứa "10 ngày phép năm" của bản HR cũ.
*   `refund_no_stale_14d_window`: Không được chứa cụm "14 ngày làm việc" trong chính sách hoàn tiền.
*   `all_expected_doc_ids_present` (E7 mới): Đảm bảo đầy đủ cả 5 tài liệu nguồn đều có mặt trong DB (không bị mất tích).
*   `exported_at_iso_format` (E8 mới): Đảm bảo toàn bộ timestamp ngày xuất dữ liệu tuân thủ chuẩn ISO.

**Nếu có bất kỳ luật nào bị FAIL (độ nghiêm trọng là `halt`), pipeline sẽ DỪNG NGAY LẬP TỨC và không nạp dữ liệu vào DB.** Điều này giúp ngăn chặn dữ liệu bẩn phá hoại hệ thống trợ lý ảo.

### Bước 3.3: Embedding (Nạp cơ sở dữ liệu Vector)
Nếu bước kiểm định đạt 100% điểm PASS, pipeline sẽ:
1.  **Dọn dẹp vector cũ (Pruning):** Tìm và xóa các vector cũ trong cơ sở dữ liệu ChromaDB không có mặt trong danh sách sạch của run hiện tại để tránh "mồi cũ" gây nhiễu cho Agent.
2.  **Sinh Embedding & Upsert:** Chuyển đổi text sạch thành các vector số học và lưu trữ vào ChromaDB theo cơ chế idempotent (trùng `chunk_id` sẽ tự động cập nhật đè lên, không tạo bản trùng lặp).

### Bước 3.4: Freshness SLA Check (Giám sát)
Hệ thống kiểm tra xem dữ liệu mới nhất trong manifest được tạo ra cách đây bao lâu. Nếu vượt quá **24 giờ** (SLA thiết lập), hệ thống sẽ cảnh báo dữ liệu bắt đầu bị "héo" (stale) để quản trị viên kiểm tra lại tiến trình đồng bộ dữ liệu.

---

## 4. Ý nghĩa của các lệnh chạy chính

1.  **Chạy Pipeline chuẩn (Bản sạch):**
    ```bash
    .venv\Scripts\python.exe etl_pipeline.py run
    ```
    Chạy toàn bộ quy trình ETL. Output mong đợi cuối cùng là `PIPELINE_OK`.
2.  **Giả lập tiêm dữ liệu bẩn (Corruption Inject):**
    ```bash
    .venv\Scripts\python.exe etl_pipeline.py run --run-id inject-bad --no-refund-fix --skip-validate
    ```
    Lệnh này cố tình bỏ qua quy tắc sửa đổi chính sách hoàn tiền (`--no-refund-fix`) và ép buộc nạp dữ liệu bẩn vào DB mặc dù kiểm định thất bại (`--skip-validate`). Chúng ta dùng lệnh này để tạo ra kết quả đối chiếu "trước khi sửa" nhằm chứng minh sự hiệu quả của data pipeline.
3.  **Chạy kiểm tra thử nghiệm (Evaluation):**
    ```bash
    .venv\Scripts\python.exe eval_retrieval.py --out artifacts/eval/after_fix_eval.csv
    ```
    Lệnh này truy vấn thử 21 câu hỏi mẫu vào Vector DB để xem dữ liệu trả về có bị dính thông tin bẩn hay không.
4.  **Chạy chấm điểm chính thức (Grading):**
    ```bash
    .venv\Scripts\python.exe grading_run.py --out artifacts/eval/grading_run.jsonl
    ```
    Truy vấn thử 10 câu hỏi đánh giá cốt lõi để tính điểm xem Agent có tìm đúng tài liệu và trả về nội dung sạch hay không.

---

## 5. Kết luận
Nhờ có Data Pipeline được cấu hình các quy tắc làm sạch và kiểm định chặt chẽ, trợ lý ảo CS & IT Helpdesk luôn được cung cấp nguồn dữ liệu đáng tin cậy nhất, loại bỏ hoàn toàn các câu trả lời sai lệch về chính sách hoàn tiền 14 ngày hay chính sách nghỉ phép năm cũ, nâng cao độ chính xác của Agent lên mức tuyệt đối.
