# Nhận dạng văn bản trong ảnh bằng OCR và tiền xử lý ảnh: giảm ký tự rác nhờ phân cụm vùng chữ

*(Text Recognition in Images Using OCR and Image Preprocessing: Reducing Noise via Text-Region Clustering)*

---

## 1. OCR là gì

OCR (Optical Character Recognition) là công nghệ chuyển văn bản trong ảnh (ảnh chụp, bản scan, poster) thành văn bản số có thể sao chép, tìm kiếm và chỉnh sửa. Một hệ thống OCR thường gồm hai bài toán: **phát hiện** (chữ nằm ở đâu) và **nhận dạng** (chữ đó là gì).

## 2. Các phương pháp OCR

| Nhóm | Ý tưởng | Ví dụ |
|---|---|---|
| Truyền thống | Nhị phân hóa, tách ký tự, so khớp mẫu hoặc đặc trưng | Template matching, Tesseract bản cũ |
| Học sâu hai giai đoạn | Mô hình phát hiện vùng chữ, rồi mô hình nhận dạng chuỗi (CNN/RNN + CTC) | EasyOCR (CRAFT + CRNN), Tesseract 4+ (LSTM) |
| Học sâu đầu-cuối / Transformer | Một mô hình đọc trực tiếp từ ảnh | TrOCR |

### Pipeline OCR dùng trong đề tài (8 bước)

| # | Bước | Mô tả |
|---|---|---|
| 1 | Image | Ảnh chụp hoặc bản scan đầu vào |
| 2 | Pre-Process | Resize, grayscale, nhị phân hóa |
| 3 | Detection | Xác định vùng chứa chữ |
| 4 | Mid-Process | Cắt và chuẩn bị từng vùng |
| 5 | Recognition | Mô hình nhận dạng |
| 6 | Greedy Decoder | Chọn chuỗi ký tự tốt nhất |
| 7 | Post-Process | Làm sạch và hiệu chỉnh văn bản |
| 8 | Output | Văn bản cuối cùng |

> **Ghi chú:** Trong bài tập này, chúng em cài đặt Pre-processing, Detection, Mid-processing, Recognition, Post-processing và Greedy Decoder; bước nhận dạng và giải mã sử dụng Tesseract OCR.

## 3. Vấn đề và mục tiêu

### 3.1 Vấn đề

Tesseract hoạt động tốt trên văn bản sạch, nhưng yếu khi ảnh có **nhiều vùng chữ, nhiều cỡ chữ và họa tiết đi kèm** — điển hình là poster/landing page như trong tập thử nghiệm của dự án. Đây không phải bảng biểu dày hay scan hai trang đối diện; tài liệu tham khảo về hiện tượng `--psm` ép sai bố cục: https://github.com/tesseract-ocr/tesseract/issues/4389.

**Ví dụ về ký tự rác:** với ảnh có icon, họa tiết và nhiều khối chữ (poster, thanh menu), Tesseract còn sinh ký tự rác. Một số ví dụ từ dữ liệu thực nghiệm của chúng em (Tesseract OCR toàn trang):

| Văn bản đúng | Đầu ra Tesseract |
|---|---|
| Borcelle Advertising Home Educational FAQ Get Acces | `4» Borcelle Advertising Home Educational Get Acces` |
| (cùng thanh menu, ảnh khác) | `%. Borcelle Advertising Home Educational Get Acces` |
| Advertising | `Advertising -` |
| Presentation | `Presentation A` |
| Reaching Audiences, Shaping Perceptions, and Driving Action | `... Driving Action —` |

Các ký tự `»`, `%`, `—`, `-` và chữ thừa do icon, đường kẻ hoặc họa tiết bị đọc nhầm thành chữ.

### 3.2 Mục tiêu và phạm vi

Vì phạm vi đề tài rộng, chúng em chỉ tập trung cải thiện **mức độ sạch của đầu ra OCR**: giảm ký tự rác do bố cục phức tạp bằng cách **phân cụm vùng chữ trước khi OCR**.

Đề tài **không** đánh giá độ chính xác nhận dạng tuyệt đối so với ground truth thủ công.

## 4. Phương pháp

1. **Xác định polarity:** lấy median vùng biên để biết nền sáng/chữ tối hay ngược lại, rồi đảo ảnh nếu cần.
2. **Tách foreground:** adaptive threshold (block 31, C = 10), lọc nhiễu theo diện tích nhỏ.
3. **Tìm thành phần liên thông và phân cụm:** 8-connectivity; gộp theo đồ thị khoảng cách với ngưỡng tự thích nghi; tách theo hàng; gộp cụm chồng lấn; loại object cô lập.
4. **Xử lý từng cụm:** cắt từ ảnh màu gốc, thêm viền nhỏ, scale theo chiều cao nét chữ ước lượng, `INTER_CUBIC`, unsharp mask, CLAHE nhẹ, adaptive block nhỏ hơn; không dùng median blur để tránh gãy chữ nhỏ.
5. **Nhận dạng:** Tesseract trên từng crop, thử `psm 6/7/13` rồi chọn variant có confidence cao nhất; vẫn dùng chung engine Tesseract.
6. **Hậu xử lý văn bản:** `clean_text` (loại ký tự lạ, dấu `-` thừa) và `post_process_text` (regex AM/PM, `a1→at`, `1 month`, giá tiền, một số typo có sẵn từ notebook gốc).

## 5. Kết quả thực nghiệm

**Thiết lập:** 8 ảnh, 71 câu từ EasyOCR (dùng làm mốc căn câu), 62 câu ghép được với cả hai hệ thống. Baseline là Tesseract OCR toàn trang (`--oem 1 --psm 6`). Chỉ số là số ký tự rác (`garbage`). Hai bên dùng **chung** bước hậu xử lý để so sánh công bằng.

| | Tesseract toàn trang | Phương pháp đề xuất |
|---|---|---|
| Tổng ký tự rác (62 câu) | 22 | **10** |
| Số câu thắng / thua / hòa | 3 thua | **15 thắng**, 45 hòa |

- Khi chưa công bằng hóa hậu xử lý, chênh lệch lớn hơn (66 so với 10); số liệu ở bảng trên là số đã hiệu chỉnh.
- Ablation: bỏ `clean_text` làm rác của phương pháp đề xuất tăng từ 10 lên 14; các rule sửa lỗi chính tả không ảnh hưởng kết quả (0/62 cặp thay đổi).
- Thử nghiệm bổ sung trên `ocr_colab_clean.ipynb` với **text thô cả hai bên** (không hậu xử lý): 45 rác cho Tesseract, 14 cho phương pháp đề xuất, 19 thắng / 3 thua / 17 hòa trên 39 cặp. Số cặp ít hơn vì bản notebook sạch dùng clustering đơn giản hơn; số liệu chính vẫn lấy từ bảng 62 cặp ở trên.
- Rác của Tesseract tập trung ở một số ảnh (ảnh 2, 5, 8), phù hợp với giả thuyết ảnh nhiều icon và bố cục phức tạp.

**Kết luận:** trên tập thử nghiệm, phân cụm vùng chữ trước OCR giúp giảm ký tự rác so với Tesseract toàn trang.

## 6. Hạn chế

- Mốc so sánh là EasyOCR, chưa có ground truth thủ công, nên chưa kết luận được về độ chính xác nhận dạng.
- Tập thử nghiệm nhỏ (8 ảnh, nhiều câu lặp lại).
- Chưa đo độ phủ chữ; ít rác có thể một phần do bỏ sót chữ.
- Chưa tách riêng đóng góp của phân cụm khỏi các yếu tố khác (PSM, phóng to, nhị phân hóa).
- Phân cụm đôi khi làm vỡ chữ (ví dụ "Presentation" thành "Presentat", "o", "on").
