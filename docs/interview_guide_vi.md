# Phỏng vấn dự án Global Superstore

## Bài trình bày trong một phút

Dự án phân tích hai vấn đề của nhà bán lẻ. Nhóm hàng nào đang lỗ và nhóm khách hàng nào đáng để thử chiến dịch mua lại? Từ 51.802 dòng Excel, quy trình Python chuẩn hóa chuỗi, tiền và tỷ lệ, loại 512 dòng trùng và tách sáu dòng cần kiểm tra. SQLite tính KPI theo tháng. Phân tích cho thấy nhóm Tables lỗ 64.083,41 trên doanh thu 757.041,94. Phần tiếp theo dùng RFM và cohort để đề xuất thử nghiệm giữ khách. Hiệu quả thử nghiệm vẫn cần được đo.

## Cách diễn giải khi được hỏi sâu

1. **Vì sao không xóa trùng theo mã đơn?** Một đơn có thể có nhiều sản phẩm. So sánh Row ID và các trường phân tích đã chuẩn hóa. Nếu cùng Row ID còn dữ liệu mâu thuẫn, đưa các phiên bản ra ngoài để kiểm tra.
2. **Sáu dòng sai ở đâu?** Hai giá trị doanh thu và hai lợi nhuận lên tới hàng nghìn tỷ, hai giá trị doanh thu dưới một xu. Ngưỡng chỉ phục vụ kiểm tra bộ dữ liệu này. Cần đối chiếu hóa đơn trước khi sửa.
3. **Vì sao số đơn khác báo cáo Power BI?** Notebook đếm 25.734 cặp khách hàng và đơn hàng, còn tài liệu cũ ghi 25.273. Một số mã đơn được dùng cho nhiều tài khoản. Có 80 cặp có nhiều ngày nên tạm lấy ngày sớm nhất. Chưa đối chiếu đầy đủ các bước Power Query.
4. **Vì sao tính biên lợi nhuận bằng tỷ số của hai tổng?** Đơn giá trị cao cần có trọng số lớn hơn. Trung bình tỷ lệ từng dòng có thể làm sai lệch kết quả.
5. **SQL xử lý tháng bị thiếu như thế nào?** Truy vấn nối lại bảng tháng với chính nó bằng tháng liền trước và cùng kỳ năm trước. Nếu thiếu kỳ so sánh hoặc mẫu số bằng 0, kết quả tăng trưởng để trống.
6. **RFM nghĩa là gì?** R là số ngày kể từ lần mua cuối, F đếm số đơn riêng biệt và M là doanh thu. Thời điểm tham chiếu là ngày kế tiếp ngày cuối của bộ dữ liệu. Có 1.145 tài khoản mua lặp, doanh thu từ trung vị trở lên và số ngày từ lần mua cuối lớn hơn trung vị.
7. **Đọc cohort ra sao?** Nhóm theo tháng mua đầu tiên quan sát được. Tháng thứ nhất có 1,62% trong 16.890 tài khoản đủ thời gian theo dõi quay lại. Một người mua nhiều lần trong tháng chỉ tính một lần. Ô tương lai để trống.
8. **Giảm giá có gây ra thua lỗ?** Chưa đủ căn cứ. Nhóm Tables tại Asia Pacific giảm trên 40% lỗ 32.197,83. Cần kiểm tra cấu trúc chi phí, nguồn hàng và khác biệt giữa sản phẩm trước khi thử điều chỉnh giá.
9. **Đánh giá chiến dịch giữ khách thế nào?** Chọn tài khoản đủ điều kiện và có sự đồng ý phù hợp, chia ngẫu nhiên thành nhóm nhận ưu đãi và nhóm đối chứng. So sánh lợi nhuận sau chi phí trên mỗi tài khoản trong cùng thời hạn.
10. **Giới hạn lớn nhất là gì?** Tài khoản có thể khác cá nhân, không thấy lịch sử trước năm 2012, không xác minh được các ngày xung đột. Khi phỏng vấn hãy mô tả đúng phần mình tự làm, phần được hỗ trợ và các bước mình đã kiểm tra.
11. **Mô hình Power BI được tái tạo ra sao?** FactSales giữ một dòng cho từng mặt hàng được chấp nhận. Năm bảng chiều mô tả khách hàng, sản phẩm, địa lý, hình thức vận chuyển và ngày. Ngày đặt hàng là quan hệ chính. Khi đo doanh số theo ngày gửi hàng, dùng USERELATIONSHIP để kích hoạt quan hệ còn lại.
12. **Đối soát chênh lệch số đơn thế nào?** SQLite đếm được 25.723 mã đơn đã chuẩn hóa. Khi tách theo tài khoản, số đơn tăng 11, lên 25.734. Còn 450 đơn chênh so với số gốc 25.273 chưa thể giải thích nếu chưa biết bộ lọc và quy trình xử lý trong báo cáo gốc.
13. **Có thể kết luận đơn giao trễ không?** Dữ liệu chỉ cho ngày đặt và ngày gửi hàng. Sau khi tách 237 dòng có thời gian ngoài ngưỡng 0–30 ngày, Standard Class mất trung bình 5,00 ngày đến lúc gửi và First Class mất 2,18 ngày. Không có ngày nhận thực tế và ngày hứa giao để tính tỷ lệ trễ.
14. **Sáu trang gốc liên hệ với notebook ra sao?** Trang tổng quan đối chiếu KPI SQL, sản phẩm xếp hạng lợi nhuận, khách hàng giữ ba phân khúc gốc và bổ sung RFM, địa lý nhóm theo quốc gia và thị trường, chiết khấu so sánh biên lợi nhuận và vận hành kiểm tra thời gian gửi hàng.
