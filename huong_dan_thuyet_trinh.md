# Hướng dẫn thuyết trình — OCR Preprocessing & Pipeline

## 1. Thông tin chung

- **Nhóm 13**, 3 thành viên:
  - Trần Gia Khánh — mở đầu, bài toán, pipeline tổng quát.
  - Phạm Văn Giáp — tiền xử lý, clustering, output và visualization.
  - Phạm Phú Anh — đánh giá, kết quả, hạn chế và Q&A.
- **Deck**: `OCR_Preprocessing_New.pptx` — 10 slide, tiếng Anh, tỉ lệ 16:9.
- **Thời lượng mục tiêu**: 10–11 phút trình bày + 3–5 phút hỏi đáp.
- Slide tiếng Anh; phần nói và ghi chú bên dưới bằng tiếng Việt.
- Mỗi slide đã có **speaker notes** trong file PPTX. Bật chế độ Presenter View để xem.

---

## 2. Phân công và thời lượng

| Slide | Nội dung | Người nói | Thời lượng |
|---|---|---|---|
| 1 | Title | Khánh | 0:30 |
| 2 | Problem and Objectives | Khánh | 1:00 |
| 3 | OCR Pipeline Overview | Khánh | 0:45 |
| 4 | Method: Preprocessing and Clustering | Giáp | 1:45 |
| 5 | Recognized Text from Image 6 | Giáp | 1:15 |
| 6 | Pipeline Visualization on Image 6 | Giáp | 1:00 |
| 7 | Evaluation Protocol | Anh | 1:15 |
| 8 | Results and Acceptance | Anh | 1:45 |
| 9 | Limitations and Challenges | Anh | 1:00 |
| 10 | Thank You | Cả nhóm / Khánh | 0:30 |

**Tổng**: khoảng 10 phút 45 giây. Nếu cần rút gọn, giảm slide 3 xuống 20 giây và slide 9 xuống 40 giây.

---

## 3. Số liệu phải nhớ

| Mục | Giá trị |
|---|---|
| Số ảnh | 8 ảnh poster/landing-page |
| EasyOCR sentences | 71 |
| Fair: matched pairs | **63** |
| Fair: unmatched | 8 |
| Fair: garbage Tesseract / proposed | **22 / 10** |
| Fair: wins / losses / ties | **15 / 3 / 45** |
| Fair: mean similarity | 0.7766 / 0.7649 |
| Unfair/current | 62 pairs, 66 / 10 garbage, 3 / 28 / 31 |
| Clean notebook raw | 39 pairs, 45 / 14 garbage, 3 / 19 / 17 |
| Image 6 | 159 components → 56 regions |
| CER (raw / proposed) | 0.3902 / 0.5748 |
| WER (raw / proposed) | 0.7208 / 0.8182 |

> **Luôn nói `63` cho kết quả chính.** `62` chỉ thuộc về bản unfair/current.

---

## 4. Script theo slide

### Slide 1 — Title · Khánh · 0:30

**Nói:**
> "Chào thầy và các bạn. Nhóm 13 báo cáo dự án môn Image Processing với đề tài: Text Recognition in Images Using OCR and Image Preprocessing. Dự án tập trung vào ảnh dạng poster và landing page, nơi chữ nằm rải rác trên nền gradient và nhiều đồ họa."

**Chuyển:** "Dưới đây là vấn đề chúng em muốn giải quyết."

---

### Slide 2 — Problem and Objectives · Khánh · 1:00

**Nói:**
> "OCR nguyên ảnh thường bỏ sót chữ nhỏ, nhất là khi chữ nằm trên gradient, icon hoặc họa tiết trang trí. Vì vậy mục tiêu của nhóm không phải thay Tesseract, mà là tìm các vùng chữ trước, rồi đưa từng vùng đã tiền xử lý vào Tesseract."

> "Để tránh tự đánh giá, nhóm dùng EasyOCR làm điểm neo câu, rồi so sánh số token rác trên mỗi câu được căn cặp. Clustering chỉ đóng vai trò hỗ trợ OCR."

**Chuyển:** "Toàn bộ luồng xử lý được tóm tắt ở slide tiếp theo."

---

### Slide 3 — OCR Pipeline Overview · Khánh · 0:45

**Nói:**
> "Luồng gồm tám bước: ảnh đầu vào, chuyển xám và xác định polarity, tạo mask, tìm component, gom component thành vùng chữ, cắt vùng, tiền xử lý rồi chạy Tesseract với psm 6, 7 hoặc 13. Kết quả cuối là các dòng chữ đã loại trùng."

> "Điểm quan trọng: mask chỉ dùng để **tìm vùng**, không dùng làm ảnh OCR. Ảnh xám gốc mới là dữ liệu đưa vào nhận dạng."

**Chuyển:** "Giáp sẽ trình bày chi tiết hai bước tiền xử lý và clustering."

---

### Slide 4 — Method: Preprocessing and Clustering · Giáp · 1:45

**Nói:**
> "Về polarity, nhóm lấy median viền ảnh để quyết định có invert hay không, thay vì dùng mean mask. Adaptive threshold và closing 3x3 tạo mask tìm object; component nhỏ hơn 4 pixel và component quá lớn bị loại."

> "Với mỗi crop, nhóm ước lượng chiều cao nét chữ để quyết định tỉ lệ phóng to, dùng INTER_CUBIC, unsharp mask và CLAHE nhẹ. Mỗi crop thử binary và gray với psm 6, 7, 13, rồi lấy cấu hình có confidence trung bình cao nhất."

> "Clustering dùng graph single-linkage với union-find. Có ba ngưỡng cứng: khoảng cách ngang không quá 3 lần med_h, dọc không quá 1.5 lần med_h, lệch tâm không quá 0.8 lần med_h. Các ngưỡng gap và penalty được tự chỉnh theo median, MAD và percentile nên thích nghi với từng poster."

**Chuyển:** "Đây là đoạn text nhận dạng được từ ảnh 6."

---

### Slide 5 — Recognized Text from Image 6 · Giáp · 1:15

**Nói:**
> "Slide này show đoạn text nhận dạng từ vùng chữ đã tách trên ảnh 6. Ở bản full-page, Tesseract đọc gộp nhiều vùng và sinh ra nhiều ký tự lỗi. Khi đã có vùng chữ, Tesseract chỉ cần đọc nội dung thật."

> "Lưu ý slide là text đã nhận dạng để dễ đọc; raw `ocr_lines` vẫn còn một vài dòng nhiễu như `LEE`, `- 1 34` hay các ký tự đơn. Đó chính là lý do nhóm đo bằng garbage token thay vì chỉ đọc cảm quan."

**Chuyển:** "Tiếp theo là minh họa trực quan các bước trung gian."

---

### Slide 6 — Pipeline Visualization on Image 6 · Giáp · 1:00

**Nói:**
> "Đây là ảnh gốc, mask, component, vùng chữ và một crop sau tiền xử lý. Trên ảnh 6 có 159 component và sau khi gom còn 56 vùng. Crop bên phải lấy từ vùng lớn nhất."

> "Hình cho thấy mask không thay thế ảnh OCR; nó chỉ giúp định vị. Nhờ đó chữ nhỏ trên nền gradient được cắt riêng và phóng to hợp lý."

**Chuyển:** "Anh sẽ trình bày cách nhóm chấm điểm các output này."

---

### Slide 7 — Evaluation Protocol · Anh · 1:15

**Nói:**
> "EasyOCR được dùng làm anchor, không phải ground truth con người. Mỗi câu Tesseract và mỗi câu thuật toán được ghép một-một theo tham lam, với ngưỡng similarity 0.25."

> "Similarity là 0.65 Jaccard trên token cộng 0.35 SequenceMatcher. Nó chỉ để căn cặp, không dùng để phán thắng thua."

> "Sau khi bỏ email, URL và dấu `, . : ;`, nhóm đếm token có `zipf_frequency` dưới 1.5 hoặc chứa ký tự/gạch nối sai. Bên nào ít garbage hơn thì thắng; bằng nhau là Tie, không dùng similarity để phụ."

> "Ở bản fair, cùng một bước làm sạch được áp cho cả hai bên."

**Chuyển:** "Kết quả trên 71 câu được tóm ở slide 8."

---

### Slide 8 — Results and Acceptance · Anh · 1:45

**Nói:**
> "Kết quả nghiệm thu là bản fair: 63 cặp được ghép, 8 câu không tìm được anchor. Tổng garbage giảm từ 22 xuống 10. Thuật toán thắng 15 cặp, thua 3 và hòa 45."

> "Hai dòng kia chỉ để tham chiếu. Bản unfair/current cho 62 cặp và 66 garbage vì không áp cùng post-processing; bản clean notebook raw cho 39 cặp vì bỏ hoàn toàn hậu xử lý. Con số được báo cáo là 63, không phải 62."

> "Mean similarity của hai bên xấp xỉ nhau, 0.7766 và 0.7649, cho thấy ghép cặp không thiên về thuật toán."

**Chuyển:** "Cuối cùng là một số hạn chế cần nói rõ."

---

### Slide 9 — Limitations and Challenges · Anh · 1:00

**Nói:**
> "Bộ thử chỉ có 8 ảnh và vẫn có 8 câu không được ghép trong bản fair. Gradient, icon và họa tiết tạo component giả; việc tách dòng có thể cắt chữ hoặc gộp nhầm hai dòng."

> "EasyOCR là anchor, không phải ground truth, nên nhóm không đo recall thật và không kết luận rằng phương pháp thắng toàn diện. CER và WER thực ra vẫn ủng hộ Tesseract raw, nhưng đó không phải tiêu chí nghiệm thu vì nó phạt khác biệt bố cục."

**Chuyển:** "Nhóm xin kết thúc và sẵn sàng nhận câu hỏi."

---

### Slide 10 — Thank You · Cả nhóm / Khánh · 0:30

**Nói:**
> "Xin trân trọng cảm ơn thầy và các bạn. Chúng em sẵn sàng giải đáp."

---

## 5. Câu hỏi thường gặp

**1. Sao dùng EasyOCR nếu không coi là ground truth?**  
Vì cần một anchor nhất quán để căn câu giữa hai output. Nhóm chỉ dùng nó để ghép cặp, không dùng để tuyên bố độ chính xác tuyệt đối.

**2. Sao kết quả chính là 63 chứ không phải 62?**  
62 là bản unfair/current, không áp cùng post-processing cho hai bên. Bản fair áp cùng xử lý nên ghép được 63 cặp; đây là số được báo cáo.

**3. Clustering có thay Tesseract không?**  
Không. Clustering chỉ chọn và cắt vùng chữ, còn Tesseract vẫn là OCR engine.

**4. Sao không dùng CER/WER làm tiêu chí?**  
CER/WER nhạy với thứ tự và bố cục dòng; chúng ủng hộ raw Tesseract. Tiêu chí của đề tài là số garbage token trên câu đã căn, phản ánh trực tiếp nhiễu OCR.

**5. Sao similarity không được phụ khi hòa garbage?**  
Vì similarity chỉ để căn cặp. Dùng nó để phụ sẽ làm tiêu chí bị trộn. Bằng garbage thì ghi `Tie`.

**6. DBSCAN/K-Means có được dùng không?**  
Chỉ làm baseline so sánh trên vector đặc trưng. Không dùng để nghiệm thu vì kết quả kém ổn định trên poster.

**7. Các luật sửa typo thủ công có hiệu quả không?**  
Không đáng kể: 0/62 cặp bị thay đổi trên 8 ảnh này. Nhóm không dùng chúng để giải thích kết quả.

**8. Slide 5 khác raw `ocr_lines` thế nào?**  
`ocr_lines` trả 10 dòng cho ảnh 6, trong đó 5 dòng cuối là nhiễu. Slide 5 trình bày đoạn text nhận dạng từ vùng chữ để khán giả dễ theo dõi.

---

## 6. Checklist trước khi trình bày

- Mở `OCR_Preprocessing_New.pptx`, bật **Presenter View** để xem speaker notes.
- Kiểm tra slide 5 hiển thị đúng đoạn text tiếng Anh, slide 6 có 5 ảnh trung gian.
- Nhớ ba số: **63 / 22→10 / 15-3-45**.
- Không nói "EasyOCR là ground truth"; không nói "thắng toàn diện".
- Nếu bị hỏi 62, trả lời ngay: "62 là unfair/current, 63 mới là fair."
- Chuẩn bị sẵn slide 6 và slide 8 để quay lại khi giải thích Q&A.
