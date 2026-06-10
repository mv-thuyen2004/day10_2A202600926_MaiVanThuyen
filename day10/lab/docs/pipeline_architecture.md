# Kiến trúc pipeline — Lab Day 10

**Nhóm:** CS-IT-Ops Team  
**Cập nhật:** 2026-06-10

---

## 1. Sơ đồ luồng

```
+------------------+
|  policy_export   |
|   (dirty CSV)    |
+--------+---------+
         |
         v
+--------+---------+
|    Ingestion     | (Doc allowed: policy_refund_v4, sla_p1_2026, it_helpdesk_faq,
|                  |  hr_leave_policy, access_control_sop)
+--------+---------+
         |
         v
+--------+---------+      Quarantine (invalid format, stale version, doc lạ)
|  Transform &     +--------------------------------------------------------+
|    Cleaning      |                                                        |
+--------+---------+                                                        v
         |                                                       +----------+----------+
         v                                                       |  artifacts/         |
+--------+---------+                                             |  quarantine_*.csv   |
|   Validation     | (Expectation suite: min_one_row, date ISO,  +---------------------+
| (Expectations)   |  no stale 10d HR/14d refund, all docs present)
+--------+---------+
         | (exit 0)
         v
+--------+---------+
| Embedding &      | (ChromaDB upsert & Pruning)
| Vector DB        |
+--------+---------+
         |
         v
+--------+---------+
| Monitoring       | (Check freshness SLA 24h)
| & Freshness      |
+------------------+
```

* **Freshness Measurement:** Đo tại bước ghi Manifest dựa trên thời gian xuất của dòng dữ liệu mới nhất (`latest_exported_at`).
* **Run ID:** Tạo theo định dạng timestamp UTC (`%Y-%m-%dT%H-%MZ`) hoặc custom ID, ghi nhận vào manifest và vector metadata.
* **Quarantine:** Lưu trữ đầy đủ lý do lỗi tại `artifacts/quarantine/`.

---

## 2. Ranh giới trách nhiệm

| Thành phần | Input | Output | Owner nhóm |
|------------|-------|--------|--------------|
| **Ingest** | `data/raw/policy_export_dirty.csv` | List of dict rows | Ingestion Owner |
| **Transform** | Raw rows | Cleaned rows & Quarantine rows | Cleaning / Quality Owner |
| **Quality** | Cleaned rows | Expectation status / Halt status | Cleaning / Quality Owner |
| **Embed** | Cleaned CSV | Chroma Collection update & Pruned vectors | Embed Owner |
| **Monitor** | Manifest JSON | SLA Freshness Alert | Monitoring / Docs Owner |

---

## 3. Idempotency & rerun

* **Upsert strategy:** Pipeline sử dụng `chunk_id` ổn định dạng hash của `doc_id`, `chunk_text`, và số thứ tự `seq`. Khi chạy lại, hàm `col.upsert` sẽ ghi đè lên các vector cũ có cùng `chunk_id` mà không tạo bản trùng.
* **Vector Store Pruning:** Trước khi lưu, pipeline tự động lấy danh sách `ids` đang có trong database, tìm các ID không còn tồn tại trong run này và gọi `col.delete(ids=drop)` để dọn sạch "mồi cũ". Rerun bao nhiêu lần cũng không bị duplicate hay stale dữ liệu.

---

## 4. Liên hệ Day 09

Pipeline này đóng vai trò làm sạch và đồng bộ hóa Vector Database của Agent. Agent từ Day 09 sẽ truy cập vào cùng collection Chroma (`day10_kb`) được làm sạch để truy xuất thông tin chính xác, đảm bảo không đọc nhầm các chính sách cũ (như 10 ngày phép hoặc hoàn tiền 14 ngày).

---

## 5. Rủi ro đã biết

* **Lệch múi giờ / Format ngày giờ:** Hệ thống xuất dữ liệu raw có thể thay đổi định dạng datetime xuất, gây lỗi cho parser.
* **Mất mát dữ liệu do Quarantine quá đà:** Một lỗi nhỏ ở schema có thể khiến cả văn bản bị cách ly, được giải quyết bằng expectation `all_expected_doc_ids_present`.
