# Runbook — Data Pipeline & Observability

Runbook vận hành hệ thống Ingestion & Observability Day 10.

---

## 1. Lệnh vận hành

### Chạy pipeline chuẩn (Ingest -> Clean -> Validate -> Embed):
```bash
.venv\Scripts\python.exe etl_pipeline.py run
```

### Chạy giả lập lỗi dữ liệu (Inject Corruption):
```bash
.venv\Scripts\python.exe etl_pipeline.py run --run-id inject-bad --no-refund-fix --skip-validate
```

### Kiểm tra Freshness SLA:
```bash
.venv\Scripts\python.exe etl_pipeline.py freshness --manifest artifacts/manifests/manifest_<run-id>.json
```

---

## 2. Các trạng thái Freshness SLA

Khi chạy lệnh kiểm tra freshness, hệ thống sẽ trả về một trong các trạng thái sau:

* **PASS:** Thời gian từ lúc dữ liệu xuất bản gần nhất (`latest_exported_at`) đến hiện tại nhỏ hơn mức SLA cam kết (mặc định 24 giờ). Hệ thống hoạt động bình thường.
* **WARN:** Dữ liệu bắt đầu cũ đi nhưng chưa vượt quá SLA nghiêm trọng (nếu có ngưỡng trung gian).
* **FAIL:** Dữ liệu đã quá 24 giờ chưa được cập nhật (`age_hours` > 24). Cần kích hoạt quy trình Troubleshooting dưới đây.

---

## 3. Quy trình Troubleshooting khi Alert

### Trường hợp 1: Pipeline HALT do Expectation Suite thất bại
1. Kiểm tra log chạy gần nhất trong thư mục `artifacts/logs/run_<run-id>.log`.
2. Xác định expectation nào bị `FAIL (halt)`.
3. Kiểm tra file quarantine tương ứng tại `artifacts/quarantine/quarantine_<run-id>.csv` để xem các dòng bị loại ra và cột `reason`.
4. Nếu do lỗi dữ liệu nguồn (ví dụ: định dạng ngày không chuẩn), phối hợp với đội IT/DB để sửa định dạng export hoặc viết thêm cleaning rule trong `transform/cleaning_rules.py`.

### Trường hợp 2: Freshness SLA báo FAIL
1. Xác nhận xem cron job/airflow pipeline ingest có hoạt động bình thường không.
2. Kiểm tra log của hệ thống database nguồn xem export file mới nhất có được tạo ra không.
3. Chạy lại pipeline thủ công bằng file raw mới nhất.
