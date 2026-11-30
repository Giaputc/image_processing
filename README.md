# OCR & Image Preprocessing — cải thiện Tesseract trên ảnh poster có cấu trúc

## 1. Mục tiêu

Dự án thử nghiệm dùng thuật toán phân cụm ảnh để **hỗ trợ Tesseract OCR** trên poster/biểu mẫu có bố cục dạng dòng, logo, header, email, giá tiền.

Tiêu chí cải thiện **không phải CER/WER tổng thể**, mà là:

> Trên cùng một câu đã căn qua EasyOCR, bên nào có ít token/ký tự rác hơn thì thắng; bằng nhau thì hòa.

Hai hệ thống dùng **cùng engine Tesseract**. Đóng góp được kiểm tra là **tiền xử lý ảnh, tách vùng (ROI/cluster), và hậu xử lý**, không phải thay đổi model OCR.

## 2. Cấu trúc dự án

| File | Vai trò |
|---|---|
| `ocr_colab_(1)(1)(1).ipynb` | Notebook gốc của người dùng, giữ nguyên để đối chiếu. |
| `ocr_colab_fixed.ipynb` | Notebook chính dùng cho kết quả nghiệm thu. Cell 12 chứa pipeline xử lý/OCR; cell 13 chứa đánh giá cuối cùng căn qua EasyOCR. |
| `ocr_colab_clean.ipynb` | Phiên bản viết lại bằng **tiếng Anh**, có markdown giải thích chi tiết cho từng cell, có cell upload ảnh riêng, và **đã xóa hoàn toàn hậu xử lý ký tự**. |
| `TESSERACT.ipynb` | Notebook Tesseract trần gốc, 6 config và `quality_score`. **Không phải baseline trong CSV cuối**. |
| `eval_easy_anchor.py` | Script đánh giá chính, xuất `eval_easy_anchor.csv`. |
| `eval_ablation.py` | Script chạy một lượt OCR rồi tạo các biến thể `current`, `no_fixes`, `no_post`, `raw`, `fair`. |
| `patch_eval_cell.py` | Script patch cell 13 notebook theo rule chấm hiện tại. |
| `read.md` | Mô tả ý tưởng gốc. |
| `bao_cao_ocr.md` | Báo cáo dự án theo cấu trúc bài tập. |
| `image processing.docx` | Báo cáo môn học bằng tiếng Việt, viết lại theo pipeline và số liệu nghiệm thu hiện tại. |
| `image_processing_slides.pptx` | Slide thuyết trình bằng tiếng Anh, 11 slide; có slide output thật từ notebook và bảng kết quả/ablation. |
| `OCR Preprocessing & Pipeline.pptx` | Deck gốc 8 slide, giữ nguyên tiêu đề; bổ sung slide `Results` dùng ảnh `data/6.jpg` và slide `Acceptance / Evaluation`. |
| `OCR_Preprocessing_New.pptx` | Deck mới 10 slide, tạo từ đầu; slide 5 show đoạn text nhận dạng từ vùng chữ trên ảnh 6, có slide visualization ảnh → mask → components → regions → crop và bảng kết quả gộp fair/unfair/clean-raw; đã nhúng speaker notes. |
| `huong_dan_thuyet_trinh.md` | Script thuyết trình tiếng Việt cho 3 thành viên: phân công slide, thời lượng ~11 phút, số liệu cần nhớ, câu nói từng slide, Q&A và checklist. |
| `data/` | 8 ảnh: `1.jpg`, `2.jpg`, `3.jpg`, `4.jpg`, `5.jpg`, `6.jpg`, `7.jpg`, `8.jpg`. |
| `eval_easy_anchor.csv` | Kết quả từng câu; cột chính đã bỏ `, . : ;`, cột `_raw` giữ text gốc. |
| `eval_easy_anchor_summary.json` | Tổng hợp nghiệm thu chính. |
| `eval_easy_anchor_summary_per_image.csv` | Tổng hợp theo ảnh. |
| `ablation_summary.json` | Bảng so sánh các biến thể hậu xử lý. |
| `ablation_pair_diff.csv` | So sánh từng cặp `current` vs `no_fixes`. |
| `ablation_missing_diag.csv` | Chẩn đoán 16 đoạn algo ngắn hơn EasyOCR. |
| `eval_clean_no_post_summary.json` | Tổng hợp thử nghiệm bỏ hậu xử lý trên `ocr_colab_clean.ipynb`. |

## 3. Pipeline thuật toán (`ocr_colab_fixed.ipynb`, cell 12)

1. `detect_polarity(gray, edge=0.03)` — dùng **median vùng biên** để xác định nền sáng/chữ tối hay ngược lại, thay vì `mask.mean()` hay `dark_ratio`.
2. `detect_mask(...)` — adaptive threshold + lọc nhiễu theo diện tích, có đảo màu theo polarity.
3. `cluster_objects_graph(...)` — gộp object thành cụm/dòng theo graph, tách dòng theo Y, lọc “cô lập” theo khoảng cách X. Tham số nghiệm thu: `min_area=4`, `mode_ratio=3.0`, `abs_cut_factor=1.5`, `jump_factor=2.5`, `enable_y_split=True`, `y_row_factor=1.5`.
4. `preprocess_for_ocr(crop, return_debug=True)` — scale theo chiều cao nét chữ ước lượng thay vì upscale cố định; `INTER_CUBIC`; unsharp mask; CLAHE nhẹ; adaptive block nhỏ hơn; không median blur.
5. `ocr_crop(...)` — thử `psm 6/7/13`, chọn confidence cao nhất. Debug: `invert`, `stroke_h`, `scale`, `ink_o`, `ink_a`, `chosen`, `best`, `conf`, `text`.
6. `clean_text(text)` — bỏ non-ASCII và `| [ ] ( ) { } - _ = + * / \ ~ \` ^`.
7. `post_process_text(text)` — regex AM/PM, `a1→at`, `1 month`, giá `$xx.xx`, dict typo cứng: `Moming→Morning`, `ctass→class`, `siilts→skills`, `Weking→Writing`, `Comrve→Course`, `Coureee→Course`, `Acvert→Advert`.

> Các rule mục 7 **có sẵn trong notebook gốc**, không phải do quá trình đánh giá thêm. Ablation cho thấy chúng **không kích hoạt** trên 8 ảnh này.

## 4. Baseline Tesseract trong nghiệm thu chính

`eval_easy_anchor.py` dùng **full-image Tesseract**, không dùng crop của thuật toán:

```python
g = ns["to_gray"](im)
inv = ns["detect_polarity"](g)
og = cv2.bitwise_not(g) if inv else g
full = cv2.copyMakeBorder(og, 15, 15, 15, 15, cv2.BORDER_CONSTANT, value=255)
full = cv2.resize(full, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
s_tess = pytesseract.image_to_string(full, lang="eng", config="--oem 1 --psm 6")
```

`TESSERACT.ipynb` dùng 6 config `--oem 3 --psm 3/6` trên gray/adaptive/otsu rồi chọn theo `quality_score = alnum + 0.5 * spaces + 2 * lines`.

→ Hai baseline **khác nhau**. Kết quả cuối dùng full-page `--oem 1 --psm 6`, không phải `quality_score`.

## 5. Căn câu và chấm điểm

### 5.1 EasyOCR là anchor

EasyOCR đọc ảnh, gom box thành dòng theo Y. Với mỗi câu Easy, tìm dòng Tess và dòng Algo sát nhất:

- one-to-one, không dùng lại câu đích,
- ngưỡng similarity `0.25`,
- chỉ tính cặp khi cả hai bên đều ghép được.

Tập này: **62 cặp / 71 câu Easy**, 9 câu bỏ qua. EasyOCR là **reference anchor, không phải ground truth con người**.

### 5.2 Similarity

```python
sim = 0.65 * token_jaccard + 0.35 * difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()
```

Trước đó: bỏ `, . : ;`, NFC normalize, gộp whitespace, token regex `[A-Za-zÀ-ỹ0-9']+`, lowercase ở cả hai vế. Không dùng Levenshtein. Sim **chỉ để căn câu**, không phá hòa.

### 5.3 Garbage

1. Loại email/URL.
2. Bỏ `, . : ;`.
3. Token không hợp lệ nếu `zipf_frequency(w.lower(), "en") < 1.5`.
4. Ký tự lạ `[^\w\s'.]` trừ `-`, `!`, `?`, `'`, `"` đều tính rác.
5. `-` chỉ hợp lệ giữa hai chữ; `-` đầu/cuối tính rác.

### 5.4 Winner

```python
winner = "Tess" if gt < ga else ("Algo" if ga < gt else "Tie")
```

Không có ngưỡng Tie; Tie khi garbage bằng nhau chính xác. Không ưu tiên similarity.

## 6. Kết quả nghiệm thu chính

Bảng chính dùng cấu hình **công bằng**: cả Tesseract và thuật toán đều qua cùng bước `clean_text + post_process_text`.

| Chỉ số | Tesseract | Thuật toán |
|---|---:|---:|
| Câu EasyOCR | 71 | 71 |
| Cặp ghép được | 63 | 63 |
| Bỏ qua | 8 | 8 |
| **Tổng rác** | **22** | **10** |
| **Câu thắng** | 3 | **15** |
| **Hòa** | — | **45** |
| Sim TB (chỉ để căn) | 0.7766 | 0.7649 |

Cách diễn đạt nên dùng:

> Trên 63 cặp câu căn qua EasyOCR, khi cả hai bên dùng cùng bước hậu xử lý, phương pháp đề xuất giảm rác từ 22 xuống 10, thắng 15 câu, thua 3, hòa 45. Nếu chỉ thuật toán được hậu xử lý, chênh lệch là 66 xuống 10, 28/3/31.

### 6.1 Số liệu pipeline đầy đủ, chưa cân bằng hậu xử lý (đối chiếu)

Bảng dưới đây là kết quả ban đầu: `66 / 10`, `3 / 28 / 31`, với 62 cặp. Chạy lại ngày 30/11/2026 sau khi đổi thứ tự ảnh.

| Ảnh | Cặp | Rác Tess | Rác Algo | Tess thắng | Algo thắng | Hòa |
|---|---:|---:|---:|---:|---:|---:|
| 1.jpg | 6 | 4 | 3 | 2 | 2 | 2 |
| 2.jpg | 11 | 17 | 1 | 1 | 6 | 4 |
| 3.jpg | 7 | 4 | 1 | 0 | 3 | 4 |
| 4.jpg | 10 | 6 | 1 | 0 | 4 | 6 |
| 5.jpg | 7 | 13 | 1 | 0 | 5 | 2 |
| 6.jpg | 8 | 7 | 1 | 0 | 3 | 5 |
| 7.jpg | 10 | 10 | 1 | 0 | 4 | 6 |
| 8.jpg | 3 | 5 | 1 | 0 | 1 | 2 |

Tổng không đổi vì nội dung ảnh được đổi chỗ giữa `7.jpg` và `8.jpg` so với bản trước.

### 6.2 Thử nghiệm bỏ hậu xử lý ký tự (text thô cả hai bên)

Chạy lại `ocr_colab_clean.ipynb` sau khi **xóa hoàn toàn** `clean_text` / `post_process_text` khỏi notebook, nên cả Tesseract lẫn thuật toán chỉ dùng text thô:

| Chỉ số | Tesseract | Thuật toán |
|---|---:|---:|
| Câu EasyOCR | 71 | 71 |
| Cặp ghép được | 39 | 39 |
| Bỏ qua | 32 | 32 |
| **Tổng rác** | **45** | **14** |
| **Câu thắng** | 3 | **19** |
| **Hòa** | — | 17 |

Kết quả này được lưu trong `eval_clean_no_post_summary.json`. So với pipeline nghiệm thu (`ocr_colab_fixed.ipynb`) chạy chế độ `raw` trong ablation: `66 / 14`, `5 / 28 / 29` trên **62 cặp**. Con số của notebook sạch chỉ có 39 cặp vì phần clustering được viết lại đơn giản hơn; không nên dùng để thay bảng nghiệm thu chính, nhưng nó cho thấy thuật toán vẫn ít rác hơn ngay cả khi **không bên nào được hậu xử lý**.

## 7. Ablation và cảnh báo công bằng

| Biến thể | Tess rác | Algo rác | Thắng T / A / Hòa |
|---|---:|---:|---:|
| `current` — như nghiệm thu cũ | 66 | 10 | 3 / 28 / 31 |
| `no_fixes` — bỏ dict typo cứng | 66 | 10 | 3 / 28 / 31 |
| `no_post` — bỏ luôn AM/PM, giá, typo | 66 | 10 | 3 / 28 / 31 |
| `raw` — bỏ cả `clean_text` | 66 | 14 | 5 / 28 / 29 |
| `fair` — Tess cũng qua `clean_text + post_process` | 22 | 10 | 3 / 15 / 45 |

Bảng ablation đã chạy lại ngày 30/11/2026 sau khi đổi thứ tự ảnh; số liệu không đổi. File chẩn đoán giờ dùng bộ ảnh `1.jpg`–`7.jpg`, `8.jpg`.

Kết luận:

- Dict typo cứng **không đổi số liệu** (`0/62` cặp đổi garbage).
- Regex AM/PM/giá không khớp cụm nào trên 8 ảnh này.
- `clean_text` làm algo giảm 4 rác; đây là phần hậu xử lý có tác động thật.
- Nghiệm thu cũ **không cân bằng**: chỉ algo qua `clean_text + post_process`. Khi san bằng (`fair`), Tess giảm `66 → 22`; algo vẫn thắng `10 vs 22`, nhưng chỉ `15 thắng / 3 thua / 45 hòa`.

→ Không nói thuật toán “thắng Tesseract nói chung”. Nên nói **ít token/ký tự không hợp lệ hơn trên dòng poster đã căn câu**.

## 8. Đoạn ngắn (`Get Acces`, `Presentat`)

- `filter_noise_by_row_area()` **có định nghĩa nhưng không được gọi**.
- Bộ lọc thật là “xóa cô lập” theo khoảng cách trong `cluster_objects_graph`.
- 16 đoạn algo ngắn hơn EasyOCR có độ phủ bbox cụm/Easy `0.086–0.558`, nhưng raw OCR trong cụm ghép có token recall `1.0` ở 15/16 cặp.
- → Chữ thiếu nằm ngoài cụm được ghép hoặc do EasyOCR gộp nhiều box header thành một dòng, không phải Tesseract đọc sai cụm đã khớp.

Ví dụ `1.jpg`: Easy box `Presentation` ở `(100, 446, 1104, 598)`; cluster 21 `(110, 460, 861, 579)` raw = `Presentat`; cluster 22 `(872, 460, 895, 480)` raw = `o`; cluster 24 `(872, 491, 1087, 579)` raw = `on`. Vùng chữ không mất mà bị **tách thành nhiều cụm/dòng**.

## 9. Giới hạn khi báo cáo

- EasyOCR là anchor, không phải ground truth; 9/71 câu không ghép được.
- `Borcelle` là tên riêng nhưng bị `wordfreq` tính rác ở **cả hai bên**; giải thích phần lớn 10 rác còn lại của algo.
- CER/WER trước đó vẫn ủng hộ Tess trần (`0.3902 vs 0.5748`) → **không dùng làm tiêu chí nghiệm thu**.
- Luôn báo cáo kèm bảng ablation để tránh hiểu lầm về hậu xử lý không đối xứng.

## 10. Chạy lại local

```bash
export PATH=/home/phamvangiap/.local/share/tesseract-local/usr/bin:$PATH
export LD_LIBRARY_PATH=/home/phamvangiap/.local/share/tesseract-local/usr/lib
export TESSDATA_PREFIX=/home/phamvangiap/.local/share/tesseract-local/usr/share/tessdata

.venv/bin/python eval_easy_anchor.py
.venv/bin/python eval_ablation.py
.venv/bin/python patch_eval_cell.py
```

EasyOCR `1.7.2`, model cache tại `~/.EasyOCR/model/` (`craft_mlt_25k.pth`, `latin_g2.pth`).
