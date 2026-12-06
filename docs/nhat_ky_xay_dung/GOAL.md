# Lệnh /goal

Yêu cầu: Claude Code v2.1.139+, đã làm xong `docs/07_setup_thu_cong.md`, đang ở **auto mode**.
Copy nguyên khối dưới đây (một dòng, bắt đầu bằng `/goal`) và dán vào Claude Code:

```
/goal Triển khai toàn bộ dự án theo CLAUDE.md và docs/nhat_ky_xay_dung/PLAN.md, lần lượt P0 đến P10, tiếp tục từ trạng thái ghi trong docs/nhat_ky_xay_dung/PROGRESS.md. Điều kiện hoàn thành, tất cả phải được chứng minh bằng output in ra trong transcript: (1) lệnh `python scripts/verify_all.py` chạy xong, mọi mục in PASS, dòng cuối là `ALL CHECKS PASSED` và exit code 0; danh sách mục kiểm tra phải đúng mục "Kiểm tra tự động" trong docs/05_test_plan.md và gọi API Lark thật; (2) `python -m pytest -q` pass; (3) docs/nhat_ky_xay_dung/PROGRESS.md có P0 đến P10 ở trạng thái Done, mỗi phase kèm lệnh kiểm tra đã chạy và kết quả; (4) `python scripts/check_secrets.py` in PASS. Ràng buộc: không hạ ngưỡng kiểm tra trong docs/05_test_plan.md; không sửa yêu cầu trong docs/00 đến docs/05 trừ khi ghi lý do vào docs/nhat_ky_xay_dung/PROGRESS.md; không đọc hay in giá trị trong .env; mọi lời gọi AI đi qua `claude -p` bằng gói Pro, không dùng API key hay thư viện anthropic; chỉ dùng dữ liệu giả lập; chỉ tạo, sửa, xóa tài nguyên Lark có tên bắt đầu bằng "Mẫu Xanh". Nếu gặp việc bắt buộc con người làm (đăng nhập trình duyệt, tạo hoặc publish app, cấp quyền, admin phê duyệt, bấm duyệt phiếu), ghi vào docs/nhat_ky_xay_dung/BLOCKERS.md theo mẫu, in nội dung đó ra và kết thúc lượt; khi đó điều kiện được xem là chưa thể đạt cho tới khi người dùng xử lý xong. Dừng sau tối đa 150 lượt và báo cáo phase đang dở.
```

## Khi goal dừng giữa chừng
- **Vì BLOCKERS**: làm theo `docs/nhat_ky_xay_dung/BLOCKERS.md`, rồi dán lại đúng lệnh trên. Claude Code đọc `docs/nhat_ky_xay_dung/PROGRESS.md` và làm tiếp.
- **Vì chạm giới hạn gói Pro** (5 giờ hoặc theo tuần): goal tạm dừng. Đợi hạn mức reset rồi dán lại lệnh.
  Lưu ý: cả phiên Claude Code lẫn các lời gọi `claude -p` bên trong dự án đều trừ vào **cùng** hạn mức.
- **Vì lỗi phải tự xử lý** (đăng nhập Claude hết hạn…): xử lý xong rồi dán lại lệnh.
- **Muốn chạy không cần mở cửa sổ** (tùy chọn):
  `claude -p "<dán lệnh /goal ở trên>" --output-format stream-json --verbose`

## Chạy từng phần (nếu muốn kiểm soát chặt hơn)
Thay điều kiện bằng một phase, ví dụ:
```
/goal Hoàn thành P3 trong docs/nhat_ky_xay_dung/PLAN.md: script setup_base.py chạy 2 lần không tạo trùng, và danh sách bảng cùng số trường lấy qua API Lark in ra khớp schema/base_schema.json. Cập nhật PROGRESS.md. Dừng sau tối đa 30 lượt.
```
