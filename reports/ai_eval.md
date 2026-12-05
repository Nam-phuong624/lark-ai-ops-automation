# Đánh giá AI đọc & phân loại hóa đơn

- Thời điểm: 2026-12-05 19:51
- Prompt: `invoice_extract_classify` v1.0
- Model: `haiku` qua `claude -p` (gói Pro), cache `.ai_cache/`
- Số hóa đơn: 60 (khó: 8); lời gọi mới lần chạy này: 50; tổng lời gọi trong sổ ghi: 60
- Chi phí quy đổi lần chạy này (ước tính, không phải tiền thật bị trừ): 0.0534 USD; thời gian TB/lời gọi: 6.0 s

## Kết quả theo ngưỡng docs/05

| Mã | Chỉ số | Kết quả | Ngưỡng | Đạt |
|---|---|---|---|---|
| TC-AI-01 | Độ chính xác `so_hoa_don` | 100.0% | ≥ 95% | PASS |
| TC-AI-01 | Độ chính xác `mst_nguoi_ban` | 100.0% | ≥ 95% | PASS |
| TC-AI-01 | Độ chính xác `tong_tien` | 100.0% | ≥ 95% | PASS |
| TC-AI-02 | Độ chính xác danh mục | 100.0% | ≥ 90% | PASS |
| TC-AI-03 | Hóa đơn khó được gắn cần kiểm tra | 8/8 | 100% | PASS |
| (BRD) | Hóa đơn AI xử lý không cần sửa | 83.3% | ≥ 85% | FAIL |

## Độ chính xác theo trường

| Trường | Đúng | Tỷ lệ |
|---|---|---|
| `so_hoa_don` | 60/60 | 100.0% |
| `ky_hieu` | 60/60 | 100.0% |
| `ngay_hoa_don` | 60/60 | 100.0% |
| `nha_cung_cap` | 60/60 | 100.0% |
| `mst_nguoi_ban` | 60/60 | 100.0% |
| `tien_truoc_thue` | 60/60 | 100.0% |
| `thue_suat` | 60/60 | 100.0% |
| `tien_thue` | 60/60 | 100.0% |
| `tong_tien` | 60/60 | 100.0% |
| `danh_muc` | 60/60 | 100.0% |

## Độ chính xác theo danh mục

| Danh mục | Số HĐ | Đúng | Tỷ lệ |
|---|---|---|---|
| Hàng hóa – nguyên vật liệu | 8 | 8 | 100% |
| Khác | 7 | 7 | 100% |
| Phí sàn – phí thanh toán | 8 | 8 | 100% |
| Phần mềm – dịch vụ số | 7 | 7 | 100% |
| Quảng cáo – marketing | 8 | 8 | 100% |
| Thuê mặt bằng | 7 | 7 | 100% |
| Văn phòng phẩm – vật tư | 7 | 7 | 100% |
| Vận chuyển – kho vận | 8 | 8 | 100% |

## Ca sai / ca khó

Không có.

Nhật ký AI trên Base: tạo mới 60 dòng, đã đặt 'Kết quả đúng' cho 60 lần gọi.
