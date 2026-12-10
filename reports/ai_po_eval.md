# Đánh giá AI hóa đơn Mua hàng (PO) & Giải thích lệch 3 bên

- Thời điểm: 2026-12-10 17:34
- Prompt trích xuất PO: `po_invoice_extract` v1.0
- Prompt giải thích lệch: `three_way_explain` v1.0
- Trích xuất đủ trường + dòng SKU: **10/10** (100.0%)
- Đối chiếu 3 bên & chống trùng khớp kỳ vọng: **10/10** (100.0%)
- AI giải thích lệch hợp lệ (có độ tin cậy): **5/5**

| Tệp | PO | Trích xuất SKU | Kết quả 3 bên | Kỳ vọng | Tin cậy giải thích | Giải thích AI |
|---|---|---|---|---|---|---|
| INVPO_01.txt | PO-202610-001 | OK | Khớp | Khớp | — | — |
| INVPO_02.txt | PO-202610-002 | OK | Khớp | Khớp | — | — |
| INVPO_03.txt | PO-202610-003 | OK | Khớp | Khớp | — | — |
| INVPO_04.txt | PO-202610-004 | OK | Khớp | Khớp | — | — |
| INVPO_05.txt | PO-202611-027 | OK | Lệch số lượng | Lệch số lượng | 0.9 | Đơn PO-202611-027 (HĐ 0080005, NCC Công ty TNHH Mỹ phẩm Sao Mai) bị lệch số lượng ở SKU SP009: PO và hóa đơn cùng ghi 30 đơn vị, nhưng thực  |
| INVPO_06.txt | PO-202611-025 | OK | Lệch số lượng | Lệch số lượng | 0.85 | Đối chiếu PO-202611-025 với HĐ 0080006 (NCC Sao Mai) ghi nhận lệch số lượng ở 2 SKU: SP009 nhập kho 41 so với PO và HĐ đều là 37 (dư 4 đơn v |
| INVPO_07.txt | PO-202610-005 | OK | Lệch giá | Lệch giá | 0.95 | Trạng thái là Lệch giá: SP005 có đơn giá trên hóa đơn 297.150 đồng, cao hơn giá PO 283.000 đồng, tức lệch +5,00%, vượt ngưỡng dung sai ±2%.  |
| INVPO_08.txt | PO-202610-006 | OK | Lệch giá | Lệch giá | 0.92 | Đối chiếu PO-202610-006 với hóa đơn 0080008 của Công ty CP Thảo Mộc Việt ghi nhận lệch giá ở SP006: giá hóa đơn 393.120 so với giá PO 364.00 |
| INVPO_09.txt | PO-999999-999 | OK | Không có PO | Không có PO | 0.45 | Hóa đơn số 0080009 của Công ty TNHH Hóa mỹ phẩm Á Châu (giả lập) tham chiếu PO-999999-999, nhưng PO này không tồn tại trong hệ thống nên trạ |
| INVPO_10.txt | PO-202610-001 | OK | Trùng | Trùng | — | — |
