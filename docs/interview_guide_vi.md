# Hướng dẫn hiểu dự án và chuẩn bị phỏng vấn

**Dự án:** Global Retail Analytics: Customer Segmentation, Profitability and Business Intelligence
**Repo:** github.com/huynd2174/Global-Superstore-Analysis

Tài liệu này giúp bạn hiểu từng quyết định trong dự án đủ sâu để tự bảo vệ khi phỏng vấn. Mọi con số đều lấy từ `reports/metrics/key_metrics.json` sau khi chạy notebook trên toàn bộ dữ liệu.

---

## 1. Giải thích dự án cho người mới bắt đầu

Hãy tưởng tượng một công ty bán đồ văn phòng (bàn ghế, giấy bút, điện thoại, máy photocopy) ở 165 quốc gia. Mỗi lần khách mua hàng, hệ thống ghi lại một **dòng đơn hàng**: ai mua, mua gì, ở đâu, giá bao nhiêu, giảm giá bao nhiêu, lãi hay lỗ bao nhiêu. Trong 4 năm (2012-2015) có 51.802 dòng như vậy.

Dự án làm 5 việc:

1. **Làm sạch dữ liệu:** file gốc bị cố ý làm lỗi (chữ hoa chữ thường lộn xộn, số lưu dạng chữ "$31.10", ngày bị đảo ngày-tháng, dòng trùng). Mình sửa từng loại lỗi và ghi lại đã sửa bao nhiêu.
2. **Phân tích khám phá (EDA):** doanh thu tăng thế nào, thị trường nào lãi, sản phẩm nào lỗ, giảm giá ảnh hưởng ra sao.
3. **SQL:** trả lời các câu hỏi kinh doanh bằng 11 câu truy vấn trong DuckDB.
4. **Phân khúc khách hàng:** chia khách thành nhóm (RFM và K-Means) để biết nhóm nào đáng giữ.
5. **Dự báo:** ước lượng doanh thu các tháng tới và kiểm tra độ chính xác một cách trung thực.

Kết quả cuối là một notebook chạy từ đầu đến cuối trong khoảng 20 giây, 17 biểu đồ, các bảng kết quả, và bộ bảng dữ liệu dạng star schema để đưa vào Power BI.

### 1.1 Bản gốc làm gì và bản nâng cấp thay đổi gì

Bản gốc (5/2025) là đồ án Power BI: toàn bộ ETL nằm trong Power Query, logic nằm trong DAX, không có Python. Bản nâng cấp **không viết lại từ đầu** mà lấy chính model đó làm nền:

1. **Trích xuất code gốc** từ file `.pbix` ra `powerbi/original_model/`: 7 query Power Query (FactSales và 6 bảng Dim), 46 measure DAX, cột `CustomerSegment`.
2. **Port sang Python** (`original_model.py`) với đúng tên bảng, khóa, cột và ngưỡng. Kiểm tra trên dữ liệu lưu trong `.pbix`: khớp 100% Brand, Color, Price Tier, DiscountAmount_ETL, OriginalSales, CustomerSegment, bảng ngày.
3. **Chạy lại ETL gốc trên dữ liệu đã làm sạch** và đối chiếu: tổng doanh thu/lợi nhuận lệch < 0,03%, nhưng phát hiện 3 lỗi logic của bản gốc:
   * Ngày bị đảo ngày/tháng được nạp nguyên trạng: 128 dòng có thời gian giao hàng âm (thấp nhất -320 ngày).
   * Toàn bộ 109 đơn "giao trễ" (> 7 ngày, `Late Shipment Rate %` = 0,21%) đều là lỗi ngày. Sau khi làm sạch, mọi đơn giao trong 0-7 ngày, nên KPI này không có ý nghĩa.
   * `Total Customers` đếm 17.414 Customer ID, nhưng ID khách Mỹ có thêm chữ số vùng; số khách thật là 15.707.
4. **Kiểm chứng 16 nhận định trong báo cáo gốc** (notebook 10.11): 12 đúng, 4 không đúng ("Central lãi nhất", "Furniture/Corporate được giảm giá sâu nhất", "Corporate mua thường xuyên nhất", "màu White ~$0,55M"). Phân tích lại Brand/Color/Price Tier mà Power Query gốc tách từ tên sản phẩm (notebook 10.12): 22 brand trong danh sách gốc chỉ phủ 46% doanh thu, màu chỉ 18%; sản phẩm giá thấp có biên lợi nhuận cao nhất (14,9%); 4 hãng bàn (Barricks, Bevis, Lesro, Chromcraft) lỗ vì giảm giá trung bình ~30%. Measure `FirstOrderDate` dùng `ALLEXCEPT(DimCustomer, ...)` nên không xóa bộ lọc ngày: khi lọc theo năm, nó trả về đơn đầu tiên *trong năm đó*. Vì vậy `New Customers Count` thực ra đếm mọi khách có mua trong năm (2015: 7.014, trong khi khách mới thật là 4.206), còn `Retained Customers Count` lại đếm khách *không* mua (8.693, trong khi khách quay lại thật là 2.808). Đã viết lại bằng SQL 11 và DAX sửa trong Power BI guide. Đây là kết luận suy ra từ quy tắc filter context của DAX, chưa chạy trực tiếp trong Power BI.
5. **Chạy lại đầy đủ report gốc** (notebook 10.13): toàn bộ measure DAX theo từng năm và dữ liệu sau mọi visual của 6 trang gốc (Overview, Product, Customer, Geographic, Discount, Operations). ASPTD của Tables tính lại từ dữ liệu trong .pbix ra đúng $1.309,76 như README gốc. Mục 10.14 trả lời câu hỏi bản gốc bỏ ngỏ: biên lợi nhuận theo quý dao động chủ yếu do mức giảm giá (r = -0,70), không phải do cơ cấu sản phẩm.
6. **So sánh phân khúc gốc** (DAX, ngưỡng cố định) với RFM và K-Means: ngưỡng gốc quá chặt, chỉ 1 Champion trên 17.414 ID (40 nếu tính theo Customer Key).
7. **Mở rộng**: SQL, cohort, ABC, phân tích giảm giá, dự báo, tests, CI, notebook Kaggle. Star schema xuất ra vẫn giữ đúng 7 bảng và tên cột gốc để report `.pbix` refresh được mà không sửa measure.

**Câu trả lời mẫu khi bị hỏi "bạn đã làm gì thêm so với đồ án cũ?":** "Em lấy model Power BI cũ làm nền, trích code Power Query và DAX ra, port sang Python và kiểm tra khớp 100%. Khi chạy lại trên dữ liệu đã làm sạch, em phát hiện KPI giao trễ của bản cũ thực ra đang đo lỗi nhập ngày, và số khách bị đếm trùng vì ID có mã vùng. Sau đó em mở rộng thêm SQL, phân khúc khách hàng, phân tích giảm giá và dự báo."

## 2. Bài toán kinh doanh

Doanh thu tăng 23,9%/năm nhưng **biên lợi nhuận đứng yên ở 11-12%**. Ban lãnh đạo muốn biết:

* Tăng trưởng có lãi thật không, hay chỉ bán nhiều hơn?
* Tiền bị mất ở đâu?
* Giảm giá có đáng không?
* Khách nào đáng giữ, bao nhiêu khách quay lại?
* Nên chuẩn bị bao nhiêu hàng cho các tháng tới?

**Câu trả lời ngắn:** tiền mất chủ yếu vì giảm giá sâu (dòng giảm giá trên 30% chỉ chiếm 20% số dòng nhưng gây ra 88% tổng khoản lỗ), và 70% khách chỉ mua đúng một lần.

## 3. Kiến trúc và luồng xử lý dữ liệu

```
File Excel gốc (51.802 dòng, có lỗi)
   → clean(): 7 loại lỗi, ghi log, validate()
   → add_customer_key() + add_features(): cột phân tích
   → [EDA pandas] [SQL DuckDB] [RFM + K-Means] [Cohort, ABC, Discount, Basket] [Forecast]
   → outputs/: biểu đồ PNG, bảng CSV, key_metrics.json, star schema cho Power BI
```

**Tại sao code nằm cả trong `src/` và trong notebook?** Kaggle chỉ chạy notebook, không có repo. Vì vậy `scripts/build_notebook.py` chép code từ `src/` vào notebook. Code trong `src/` được unit test; một test kiểm tra notebook và `src/` luôn giống nhau. Đây là cách giữ một "nguồn sự thật" duy nhất.

## 4. Giải thích từng kỹ thuật

### 4.1 Làm sạch dữ liệu

| Lỗi | Cách sửa | Tại sao làm vậy |
|---|---|---|
| Khoảng trắng thừa | gộp và cắt khoảng trắng | "AB-15137  " và "AB-15137" phải là một |
| Chữ hoa/thường (845 cách viết Ship Mode) | chọn cách viết phổ biến nhất có cả hoa lẫn thường | giữ "Same Day", sửa "sAMe dAY" |
| Số dạng chữ ("$31.10", "20%", "3 value") | parse_number() | để tính toán được |
| 512 dòng trùng Row ID | xóa sau khi **chứng minh** chúng giống hệt nhau | không xóa dữ liệu thật |
| 115 ngày đặt hàng đảo ngày-tháng | lấy ngày từ 5 chữ số cuối của Order ID (số serial ngày của Excel) | có nguồn kiểm chứng độc lập; cả 115 trường hợp đều khớp khi đảo |
| 122 ngày giao hàng sai | đảo ngày-tháng nếu khoảng cách giao hàng ngoài 0-7 ngày | sau khi sửa không còn trường hợp sai |
| 10 ô số bị hỏng (Sales = 7,8 nghìn tỷ) | đặt thành thiếu rồi tính lại từ giá trung vị của chính sản phẩm đó | ảnh hưởng không đáng kể vì chỉ 10 ô |

**Điểm đáng kể khi phỏng vấn:** phát hiện Order ID chứa ngày đặt hàng. Thay vì đoán ngày nào sai, mình có một nguồn sự thật thứ hai để kiểm tra.

### 4.2 Customer Key

`Customer ID` của khách Mỹ có thêm một chữ số vùng (1402, 1404...), nên một người có thể có tới 4 ID. Phần giữa của Order ID (`AB10015140`) là "mã khách + mã quốc gia", không có số vùng. Dùng nó cho ra đúng **793 khách ở Mỹ**, khớp với số khách nổi tiếng của bộ US Superstore. Vì vậy trong dự án, "khách hàng" = **một tài khoản khách tại một quốc gia** (15.707 tài khoản).

### 4.3 RFM

* **R (Recency):** số ngày từ lần mua cuối đến 01/01/2016. Càng nhỏ càng tốt.
* **F (Frequency):** số đơn hàng.
* **M (Monetary):** tổng doanh thu.

R và M chấm điểm 1-5 theo ngũ phân vị (mỗi điểm ~20% khách). F dùng ngưỡng cố định (1, 2, 3, 4-5, 6+ đơn) vì 70% khách chỉ có 1 đơn, nếu chia ngũ phân vị thì những khách hành vi giống hệt nhau lại nhận điểm khác nhau.

Sáu nhóm: Champions, Loyal, Promising High-Value, Need Attention, At Risk, Hibernating. Quy tắc viết rõ trong `rfm_segment()` để marketing đọc và sửa được.

### 4.4 K-Means

* Thuật toán: chọn k tâm cụm, gán mỗi khách vào tâm gần nhất, dời tâm về trung bình cụm, lặp lại đến khi ổn định.
* **Log** cho F và M vì dữ liệu lệch phải (vài khách mua rất nhiều sẽ kéo lệch tâm cụm).
* **Chuẩn hóa (StandardScaler)** vì Recency đo bằng ngày (0-1.400) sẽ lấn át các biến khác trong khoảng cách Euclid.
* **Chọn k:** Elbow (tổng bình phương trong cụm) và **Silhouette** (mức độ một điểm gần cụm của nó hơn cụm khác, từ -1 đến 1). Silhouette cao nhất ở k=2 (0,37) nhưng k=2 chỉ tách "còn mua" và "đã ngừng", quá thô để hành động. Trong khoảng 3-6, k=3 tốt nhất (0,35).
* **PCA** chỉ để vẽ 2D (2 thành phần giải thích 85% phương sai), không dùng để phân cụm.

### 4.5 So sánh RFM và K-Means

**Adjusted Rand Index (ARI) = 0,49:** 0 là trùng hợp ngẫu nhiên, 1 là giống hệt. Hai cách đồng ý ở hai đầu (100% Champions và Loyal nằm trong cụm giá trị cao; 83% Hibernating nằm trong cụm đã ngừng mua) và khác nhau ở giữa. Kết luận: dùng RFM cho chiến dịch vì dễ giải thích; dùng K-Means để kiểm tra ngưỡng RFM có hợp với cấu trúc tự nhiên của dữ liệu không.

### 4.6 Cohort retention

Nhóm khách theo năm (hoặc quý) mua lần đầu, rồi đo tỷ lệ nhóm đó mua lại ở năm/quý sau. Ví dụ: cohort 2012 có 24% mua lại năm 2013. Trung bình chỉ 5,5% một cohort quý mua lại ngay quý sau; 19% khách mua đơn thứ hai trong 365 ngày.

### 4.7 Pareto và ABC

* Pareto: 20% khách lớn nhất tạo 66% doanh thu; 20% sản phẩm lớn nhất tạo 70%.
* ABC: nhóm A = các sản phẩm tạo 80% doanh thu đầu tiên (1.066 sản phẩm, 28%), B = 15% tiếp, C = 5% cuối. Thú vị: nhóm C có biên lợi nhuận cao nhất (16,1%), nên vấn đề không nằm ở "đuôi dài" mà ở 222 sản phẩm nhóm A bị lỗ.

### 4.8 Phân tích giảm giá

1. **Theo băng giảm giá:** không giảm giá → biên 25,3%; 21-30% → -5,5%; trên 50% → -111%.
2. **Trong từng sub-category:** mọi sub-category đều lãi 21-32% khi không giảm giá, kể cả Tables. Vậy Tables lỗ là do giảm giá, không phải do sản phẩm.
3. **Hồi quy OLS có fixed effects:** `margin ~ Discount + sub-category + market`. Fixed effects loại bỏ khác biệt biên lợi nhuận trung bình giữa sản phẩm và thị trường. Kết quả: +10 điểm % giảm giá đi kèm -18,6 điểm % biên lợi nhuận (95% CI -18,8 đến -18,4). Dùng sai số HC1 vì phương sai không đồng nhất.

**Tại sao không nói "giảm giá gây ra lỗ"?** Vì giảm giá không được phân bổ ngẫu nhiên: có thể công ty giảm giá cho hàng tồn khó bán. Muốn kết luận nhân quả cần thí nghiệm (A/B test).

### 4.9 Market basket

Với các đơn có ít nhất 2 sub-category (12.237 đơn): support = tỷ lệ đơn có cả A và B; confidence = P(B|A); lift = confidence / P(B). Lift = 1 nghĩa là mua cùng nhau đúng bằng mức ngẫu nhiên. Lift cao nhất chỉ 1,05 → **không có tín hiệu bán chéo**. Mình báo cáo kết quả âm này thay vì cố đề xuất "combo".

### 4.10 Dự báo doanh thu

* 5 mô hình đơn giản, dễ giải thích: naive, seasonal naive, seasonal naive × tăng trưởng 12 tháng, hồi quy log-linear (xu hướng + tháng), Holt-Winters.
* **Rolling origin:** tại mỗi tháng, mô hình chỉ thấy quá khứ và dự báo 1-3 tháng tới.
* **Chọn mô hình trên 2014, báo cáo trên 2015.** 2015 không được dùng để chọn.
* **WAPE** = tổng |thực tế − dự báo| / tổng thực tế. Kết quả: 11,9% trên 2015, so với 20,8% của seasonal naive.

## 5. Lý do chọn công nghệ

| Công nghệ | Lý do |
|---|---|
| pandas | chuẩn ngành cho dữ liệu bảng cỡ vừa (51k dòng chạy trong vài giây) |
| DuckDB | SQL chạy ngay trong Python, không cần server, đọc thẳng DataFrame, có đầy đủ window functions; chạy được trên Kaggle |
| scikit-learn | K-Means, PCA, silhouette, ARI: chuẩn, ổn định, có random_state |
| statsmodels | hồi quy có fixed effects và sai số robust; Holt-Winters |
| Matplotlib/Seaborn | xuất PNG chất lượng cao cho README |
| Plotly | bản đồ tương tác |
| pytest + nbclient | kiểm thử logic và chạy notebook từ kernel sạch |
| Power BI | giữ dashboard gốc; notebook xuất star schema để dashboard và Python cùng một con số |

**Không dùng** deep learning, Spark hay Airflow: dữ liệu 51k dòng và bài toán mô tả/phân khúc không cần chúng. Nói được điều này khi phỏng vấn là một điểm cộng.

## 6. Cách đọc các metrics

| Metric | Ý nghĩa | Giá trị |
|---|---|---|
| Profit margin | lợi nhuận / doanh thu | 11,6% |
| CAGR | tốc độ tăng trưởng kép hằng năm | 23,9% |
| Silhouette | 0,35 = cụm tách nhau ở mức vừa phải; dữ liệu khách hàng thực tế hiếm khi > 0,5 | 0,35 |
| ARI | mức đồng thuận giữa hai cách phân nhóm, đã trừ phần ngẫu nhiên | 0,49 |
| Lift | > 1: mua cùng nhiều hơn ngẫu nhiên | tối đa 1,05 |
| WAPE | sai số tuyệt đối có trọng số theo doanh thu | 11,9% |
| Bias | dự báo thấp hơn thực tế ~3% năm 2015 | -3,05% |
| R² | hồi quy giải thích 74% biến thiên biên lợi nhuận | 0,74 |

## 7. Những lỗi thường gặp (và dự án đã tránh thế nào)

1. **Lấy trung bình của tỷ lệ:** trung bình biên lợi nhuận từng dòng khác với Σlợi nhuận/Σdoanh thu. Dự án luôn dùng cách thứ hai.
2. **Dùng Customer ID thô:** sẽ đếm một khách Mỹ thành nhiều khách.
3. **Xóa trùng mà không kiểm tra:** dự án chứng minh 512 dòng trùng giống hệt nhau trước khi xóa.
4. **Chọn mô hình trên tập test:** log-linear tốt hơn trên 2015 nhưng mình không đổi sang nó.
5. **Kết luận nhân quả từ tương quan:** mọi kết luận giảm giá đều ghi là "association".
6. **Biểu đồ hai trục y:** tránh, dùng hai panel riêng.
7. **Báo cáo số từ dữ liệu mẫu:** chế độ QUICK_RUN không ghi vào `reports/`.

## 8. Hạn chế

* Dữ liệu tổng hợp (synthetic): tên khách lặp lại ở mọi quốc gia, thời gian giao hàng cố định theo ship mode, lợi nhuận có vẻ được sinh từ mức giảm giá.
* Không có giá vốn, tồn kho, chi phí marketing, ngày cam kết giao hàng.
* 48 tháng là chuỗi ngắn cho dự báo.
* Bản hiện tại (đã port model Power BI gốc) chạy thành công trên Kaggle (private, CPU, 83,9 giây, ngày 16/12/2026), kết quả khớp local. Notebook chưa public nên chưa có link Kaggle.

## 9. Có thể cải tiến

* A/B test chính sách trần giảm giá và ước lượng độ co giãn giá.
* CLV xác suất (BG/NBD + Gamma-Gamma).
* Dự báo phân cấp theo thị trường × danh mục.
* Chuyển SQL sang dbt trên data warehouse.

## 10. Câu hỏi phỏng vấn và câu trả lời mẫu

**1. Hãy giới thiệu dự án.**
Xem phần 11 (60 giây).

**2. Dữ liệu có những lỗi gì, bạn xử lý ra sao?**
Bảy loại: khoảng trắng, chữ hoa/thường, số dạng chữ, dòng trùng, ngày đảo ngày-tháng, ngày giao hàng sai, số bị hỏng. Điểm em thích nhất là phát hiện 5 chữ số cuối Order ID là ngày đặt hàng theo serial Excel, nên em sửa ngày dựa trên một nguồn độc lập; cả 115 ngày sai đều khớp khi đảo ngày-tháng.

**3. Làm sao bạn biết 512 dòng trùng là trùng thật?**
Em chuẩn hóa khoảng trắng, chữ hoa/thường và định dạng số, sau đó so sánh: cả 512 cặp giống hệt nhau. Nếu có khác biệt em sẽ không xóa mà điều tra.

**4. Tại sao không dùng Customer ID?**
Vì ID của khách Mỹ có thêm số vùng nên một khách có tới 4 ID, và 11 đơn hàng lẫn hai ID. Em lấy mã khách trong Order ID, cho ra 793 khách Mỹ, khớp với bộ dữ liệu US Superstore gốc.

**5. Phát hiện quan trọng nhất là gì?**
Giảm giá sâu: dòng giảm trên 30% chỉ chiếm 20% số dòng nhưng chiếm 88% tổng lỗ. Không giảm giá thì biên 25%, trên 20% thì âm.

**6. Bạn có chắc giảm giá gây ra lỗ không?**
Không thể chắc từ dữ liệu quan sát. Em kiểm tra thêm trong từng sub-category và hồi quy có fixed effects, quan hệ vẫn mạnh. Nhưng giảm giá có thể nhắm vào hàng khó bán, nên em đề xuất thử nghiệm trần giảm giá ở một thị trường trước khi áp dụng rộng.

**7. Fixed effects là gì?**
Là thêm biến giả cho từng sub-category và thị trường, để so sánh giảm giá *bên trong* cùng một nhóm sản phẩm và thị trường, loại bỏ khác biệt biên lợi nhuận trung bình giữa các nhóm.

**8. Tại sao F không chia ngũ phân vị?**
70% khách có 1 đơn. Chia ngũ phân vị sẽ cho các khách giống hệt nhau điểm khác nhau chỉ vì thứ tự xếp hạng. Ngưỡng cố định có ý nghĩa kinh doanh hơn.

**9. Chọn k cho K-Means thế nào?**
Dùng elbow và silhouette với k từ 2 đến 8. k=2 có silhouette cao nhất nhưng chỉ tách khách còn mua/đã ngừng. Em giới hạn k trong 3-6 để có nhóm hành động được, k=3 tốt nhất với 0,35. Quy tắc này viết trong code (`choose_k`), không chọn tay sau khi xem kết quả.

**10. Silhouette 0,35 có thấp không?**
Ở mức vừa phải. Dữ liệu hành vi khách hàng thường liên tục, không có ranh giới rõ, nên hiếm khi vượt 0,5. Vì vậy em không coi cụm là "sự thật" mà dùng để kiểm tra RFM.

**11. Tại sao chuẩn hóa và log trước K-Means?**
K-Means dùng khoảng cách Euclid. Recency tính bằng ngày sẽ lấn át số đơn. Log giảm ảnh hưởng của vài khách chi tiêu cực lớn.

**12. RFM và K-Means khác nhau thế nào? Bạn chọn cái nào?**
RFM là quy tắc do người đặt, dễ giải thích, ổn định. K-Means tìm nhóm theo dữ liệu. ARI 0,49: giống nhau ở hai đầu, khác ở giữa. Em chọn RFM để chạy chiến dịch và K-Means để kiểm tra.

**13. Làm sao đảm bảo dự báo không bị leakage?**
Rolling origin: mỗi thời điểm chỉ dùng dữ liệu trước đó. Có unit test thay đổi dữ liệu tương lai và kiểm tra dự báo trước đó không đổi. Chọn mô hình trên 2014, báo cáo trên 2015.

**14. Log-linear tốt hơn trên 2015, sao không chọn nó?**
Vì như vậy là chọn mô hình dựa trên tập test, con số báo cáo sẽ lạc quan giả tạo. Em giữ lựa chọn đã định trước, nên 11,9% là ước lượng trung thực.

**15. Tại sao dùng WAPE thay vì MAPE?**
MAPE chia theo từng tháng, tháng doanh thu nhỏ sẽ phóng đại sai số. WAPE tính theo tổng, gần với ý nghĩa kinh doanh: sai bao nhiêu phần trăm doanh thu.

**16. Tại sao dùng DuckDB?**
Chạy SQL ngay trong notebook, không cần server, đọc trực tiếp DataFrame, hỗ trợ window functions. Các file SQL có thể chạy lại trên warehouse thật.

**17. Kể một window function bạn đã dùng.**
`SUM(revenue) OVER (PARTITION BY YEAR(month) ORDER BY month)` cho doanh thu lũy kế từ đầu năm; `AVG ... ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` cho trung bình trượt 3 tháng; `LAG(revenue, 12)` cho tăng trưởng YoY.

**18. Market basket cho kết quả gì?**
Lift cao nhất 1,05, tức gần như ngẫu nhiên. Em báo cáo đây là kết quả âm và không đề xuất combo, vì đề xuất không có bằng chứng sẽ làm mất uy tín phân tích.

**19. Dự án có hạn chế gì?**
Dữ liệu tổng hợp, không có giá vốn/tồn kho, phân tích giảm giá là quan sát, chuỗi thời gian ngắn. Notebook Kaggle đang để private.

**20. Nếu có thêm thời gian bạn làm gì?**
Thiết kế A/B test trần giảm giá, làm CLV xác suất, dự báo theo thị trường × danh mục, và đưa SQL vào dbt.

## 11. Giới thiệu trong 60 giây

"Em phân tích 4 năm dữ liệu bán lẻ toàn cầu, khoảng 51 nghìn dòng đơn hàng. Doanh thu tăng gần 24% mỗi năm nhưng biên lợi nhuận đứng yên ở 11-12%. Em làm sạch dữ liệu có 7 loại lỗi, trong đó sửa ngày dựa trên mã đơn hàng, rồi phân tích bằng Python và SQL trên DuckDB. Phát hiện chính: các dòng giảm giá trên 30% chỉ chiếm 20% số dòng nhưng gây 88% khoản lỗ, và 70% khách chỉ mua một lần. Em phân khúc khách bằng RFM và K-Means, và dự báo doanh thu tháng với sai số 11,9% trên năm kiểm tra chưa dùng để chọn mô hình. Toàn bộ chạy lại được trong một notebook khoảng 20 giây, có 56 test."

## 12. Giới thiệu trong 3 phút

1. **Bối cảnh (30s):** công ty bán đồ văn phòng ở 165 nước, 2012-2015. Tăng trưởng tốt nhưng biên lợi nhuận không cải thiện. Câu hỏi: tiền mất ở đâu, khách nào đáng giữ, nên dự trù bao nhiêu.
2. **Dữ liệu (40s):** bản có lỗi cố ý. Kể 2-3 lỗi và cách sửa ngày bằng Order ID. Kết quả: 51.290 dòng sạch, tổng $12,64M doanh thu khớp với dashboard Power BI cũ.
3. **Phân tích (60s):** giảm giá (biên từ 25% xuống âm; 88% khoản lỗ; kiểm tra trong từng sub-category và hồi quy fixed effects; Tables lãi 23% khi không giảm giá). Thị trường (APAC lớn nhất nhưng biên thấp nhất). Khách hàng (70% mua một lần; Champions 8,7% khách tạo 29% doanh thu; RFM vs K-Means, ARI 0,49).
4. **Dự báo (30s):** rolling origin, chọn trên 2014, báo cáo trên 2015: 11,9% WAPE so với 20,8% baseline; giải thích vì sao không đổi sang mô hình tốt hơn trên 2015.
5. **Khuyến nghị và giới hạn (30s):** trần giảm giá 20% thử nghiệm theo thị trường; chương trình mua lần hai 90 ngày; dữ liệu tổng hợp nên đây là liên hệ, không phải nhân quả.

## 13. Trình bày đóng góp cá nhân một cách trung thực

* **Phiên bản gốc (tháng 3-5/2025):** em tự làm báo cáo Power BI (star schema, DAX, 8 trang) cho môn học. Đây là phần em làm hoàn toàn trong thời gian học.
* **Phiên bản nâng cấp (tháng 12/2026):** pipeline Python/SQL, notebook, phân khúc, dự báo, tài liệu và test được xây dựng với sự hỗ trợ của trợ lý AI (Claude). Hãy nói rõ điều này nếu được hỏi, và chứng minh hiểu biết bằng cách giải thích được *tại sao* từng quyết định được đưa ra (phần 4 và 10).
* Trước khi phỏng vấn, hãy tự chạy notebook, đổi thử một tham số (ví dụ ngưỡng giảm giá 30% thành 20%, hoặc k trong K-Means) và xem kết quả thay đổi thế nào. Người phỏng vấn thường hỏi "nếu thay X thì sao?".
* Không nói dự án đã tạo ra tác động kinh doanh thực tế: đây là phân tích trên dữ liệu mẫu.
