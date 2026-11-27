# TÀI LIỆU ĐẶC TẢ SẢN PHẨM, TÔN CHỈ VÀ NGHIỆP VỤ TOÀN DIỆN
## Hệ thống Công việc và Báo cáo TAG

> **Mục đích tài liệu:** Tài liệu này mô tả trọn vẹn mục đích, tôn chỉ vận hành, mô hình tổ chức, bộ luật nghiệp vụ, cấu trúc thông tin, công thức tính toán, hành vi của từng màn hình và các tình huống biên của **Hệ thống Công việc và Báo cáo TAG**. Tài liệu hoàn toàn độc lập với công nghệ lập trình — có thể bàn giao cho bất kỳ đội ngũ phát triển nào để thiết kế và xây dựng lại toàn bộ ứng dụng từ số 0 mà vẫn giữ nguyên 100% tinh thần, quy tắc và trải nghiệm sử dụng.

---

# PHẦN 1: TỔNG QUAN, MỤC ĐÍCH VÀ PHẠM VI SẢN PHẨM

## 1.1. Bối cảnh và Bài toán giải quyết
**Hệ thống Công việc và Báo cáo TAG** là nền tảng điều hành nội bộ dành cho doanh nghiệp vận hành theo mô hình dự án kết hợp phòng ban chuyên môn (văn phòng và công trường). Hệ thống giải quyết 4 bài toán cốt lõi:
1. **Đứt gãy giữa chiến lược và thực thi**: Kết nối xuyên suốt từ quyết định mở dự án của Hội đồng quản trị → kế hoạch giai đoạn của Ban Điều hành → hạng mục của từng phòng ban → đầu việc hằng ngày của từng cá nhân.
2. **Thiếu bức tranh tiến độ trung thực**: Loại bỏ tình trạng báo cáo cảm tính, rời rạc qua nhiều kênh trao đổi; mọi con số tiến độ, quá hạn và vướng mắc được tổng hợp tự động từ thực tế thực hiện.
3. **Mờ nhạt trách nhiệm đầu mối**: Đảm bảo mọi tầng công việc đều có duy nhất một người chịu trách nhiệm chính và đúng thẩm quyền phân công.
4. **Thất lạc lịch sử phối hợp**: Lưu giữ tập trung toàn bộ chỉ thị ban đầu, tài liệu giao việc, nhật ký hằng ngày, luồng trao đổi, lý do trả lại hay gỡ vướng để dễ dàng đối chiếu và kế thừa.

## 1.2. Ý nghĩa đối với từng cấp trong tổ chức
- **Hội đồng quản trị**: Nắm tổng thể danh mục dự án, chỉ định người điều hành phụ trách và theo dõi sức khỏe vận hành của toàn công ty.
- **Ban Điều hành**: Lập kế hoạch giai đoạn, phân bổ hạng mục cho đúng Trưởng phòng chuyên môn, theo dõi độ lệch tiến độ so với kế hoạch, xử lý lưu trữ và nghiệm thu giai đoạn/dự án.
- **Trưởng phòng / Trưởng ban**: Tiếp nhận hạng mục của phòng, chia nhỏ đầu việc cho nhân sự cùng phòng hoặc tự nhận thực hiện, xử lý tập trung các việc đang vướng mắc / chờ duyệt / quá hạn, nghiệm thu hạng mục.
- **Nhân viên**: Nắm rõ danh sách việc cần làm theo đúng thứ tự hạn chót và mức ưu tiên, hiểu việc mình đang nằm trong dự án nào, ghi nhật ký công việc hằng ngày, báo vướng mắc kịp thời, nộp sản phẩm bàn giao và lập báo cáo tuần.

## 1.3. Phạm vi cố ý KHÔNG xây dựng (Ranh giới sản phẩm)
Để giữ hệ thống gọn nhẹ, kỷ luật và đúng triết lý, phiên bản phát triển lại **không** bổ sung các cơ chế sau trừ khi có quyết định thay đổi nghiệp vụ chính thức:
- **Không có đầu việc lẻ / việc cá nhân ngoài hệ thống**: Mọi đầu việc bắt buộc phải thuộc một Hạng mục cụ thể.
- **Không có bước phê duyệt hay chấm điểm trên Báo cáo tuần**: Báo cáo tuần vận hành dựa trên niềm tin và tính tự giác; không có ô nhận xét duyệt hay nút xác nhận từ cấp trên.
- **Không có cơ chế tự đánh dấu thủ công "Việc hôm nay"**: Nhóm việc cần làm hôm nay được xác định hoàn toàn khách quan dựa trên **hạn chót thực tế** (đến hạn hôm nay hoặc đã quá hạn).
- **Không có chế độ xem biểu đồ tiến độ theo Quý hoặc Năm**: Biểu đồ Cây công việc chỉ xem theo **từng tháng** (chuyển tháng trước/sau/tháng này) để đảm bảo độ rõ ràng khi theo dõi hằng ngày.
- **Không có chức năng xuất tệp PDF/Excel giả lập**: Chỉ cung cấp chức năng in trình duyệt / lưu bản in cho Báo cáo tuần; không dựng nút xuất tệp nếu không tạo được tệp dữ liệu thật.
- **Không tự động gia hạn phiên đăng nhập ngầm**: Phiên làm việc có thời hạn cố định (7 ngày); hết hạn người dùng đăng nhập lại.

---

# PHẦN 2: TÔN CHỈ VÀ TRIẾT LÝ VẬN HÀNH

Hệ thống tuân thủ **7 nguyên tắc bất biến** xuyên suốt từ thiết kế nghiệp vụ đến trải nghiệm giao diện:

1. **Một nguồn sự thật duy nhất — Không hiển thị giả định**
   - Dữ liệu đã được hệ thống máy chủ xác nhận là nguồn sự thật duy nhất.
   - Khi người dùng thực hiện một thao tác ghi nhận (tạo mới, sửa, duyệt, lưu nhật ký...), giao diện **không** tự cập nhật lạc quan trước khi máy chủ xác nhận thành công. Nếu thao tác thất bại (lỗi mạng, thiếu quyền, vi phạm quy tắc), hệ thống thông báo rõ lý do và giữ nguyên trạng thái trước đó.
   - Không hiển thị bất kỳ kết luận định tính nào (như "không có việc gấp", "đúng kế hoạch") khi dữ liệu chưa tải xong hoàn toàn. Mọi nhãn và câu mô tả phải được sinh trực tiếp từ số liệu thực.

2. **Mỗi cấp một đầu mối chịu trách nhiệm**
   - Mỗi Dự án có 1 Điều hành phụ trách; mỗi Giai đoạn đi theo Điều hành của Dự án đó; mỗi Hạng mục có 1 Trưởng phòng của phòng ban đó phụ trách; mỗi Đầu việc có 1 người thực hiện thuộc phòng ban đó.

3. **Tách bạch Cấp bậc quản lý và Chức vụ Trưởng phòng**
   - Cấp bậc phản ánh vị trí trong cơ cấu quản trị chung; Trưởng phòng là chức vụ điều phối trong một hoặc nhiều phòng ban cụ thể và có thể kiêm nhiệm ở mọi cấp bậc (ví dụ: một thành viên Ban Điều hành kiêm Trưởng Ban Quản lý dự án).

4. **Không tự động kết thúc — Nghiệm thu bằng trách nhiệm con người**
   - Tầng cha (Hạng mục, Giai đoạn, Dự án) có thể tự động chuyển từ *Chưa bắt đầu* sang *Đang làm* khi có phần việc con bắt đầu triển khai, nhưng **không bao giờ tự động chuyển sang Chờ duyệt hay Đã xong** kể cả khi tiến độ đạt 100%. Mọi tầng đều phải được người có thẩm quyền trực tiếp nghiệm thu.

5. **Kỷ luật minh bạch đi đôi với niềm tin**
   - Trên đầu việc: Mọi thay đổi trạng thái, trao đổi, lý do trả về, báo vướng mắc và tệp kết quả đều được lưu giữ bất biến theo dòng thời gian, không thể sửa hay xoá.
   - Trên báo cáo tuần: Đề cao tính tự giác, không tạo rào cản phê duyệt hình thức.

6. **Bảo toàn hồ sơ — Lưu trữ thay cho xoá bỏ**
   - Dự án và Giai đoạn không còn vận hành được chuyển sang trạng thái **Lưu trữ** (chỉ đọc, ẩn khỏi màn hình làm việc thường ngày, có thể khôi phục) thay vì xoá mất. Quyền xoá vĩnh viễn chỉ giới hạn cho Quản trị hệ thống.

7. **Ngôn ngữ nhất quán tuyệt đối**
   - Toàn bộ giao diện, thông báo và báo cáo sử dụng tiếng Việt rõ ràng, thống nhất 1-1 cho 5 trạng thái và 4 mức ưu tiên — không dùng các từ đồng nghĩa gây nhầm lẫn giữa các màn hình.

---

# PHẦN 3: MÔ HÌNH TỔ CHỨC, VAI TRÒ VÀ PHÂN QUYỀN

## 3.1. Cơ cấu phòng ban chuẩn
Hệ thống hỗ trợ quản lý danh mục phòng ban có mã viết tắt, tên đầy đủ và thứ tự sắp xếp. Cơ cấu chuẩn của TAG gồm 6 đơn vị:
1. **HDQT** — Hội đồng quản trị
2. **DH** — Ban Điều hành
3. **QLDA** — Ban Quản lý dự án
4. **KTTM** — Kế toán - Thu mua
5. **NS** — Nhân sự
6. **BCT** — Ban công trường

Một người dùng có thể trực thuộc một hoặc nhiều phòng ban cùng lúc, và có thể là Trưởng phòng của một phòng trong khi là thành viên thường của phòng khác.

## 3.2. Phân loại Cấp bậc và Chức vụ
Hệ thống phân biệt rõ 3 khái niệm trên hồ sơ nhân sự:
1. **Cấp bậc** *(bắt buộc, chọn 1 trong 4)*:
   - **Quản trị hệ thống**: Toàn quyền vận hành và bảo trì dữ liệu.
   - **Hội đồng quản trị**: Cấp hoạch định chiến lược, mở dự án, chỉ định Điều hành và giám sát toàn công ty.
   - **Điều hành**: Cấp trực tiếp điều hành các dự án được giao và giám sát toàn công ty.
   - **Nhân viên**: Cấp thực thi chuyên môn và lập báo cáo tuần.
2. **Chức vụ Trưởng phòng** *(gắn theo từng phòng ban)*:
   - Xác định người dùng có phải là Trưởng phòng của phòng ban cụ thể đó hay không.
   - Độc lập với Cấp bậc: cả Nhân viên lẫn Điều hành đều có thể giữ chức vụ Trưởng phòng của một hay nhiều phòng ban.
3. **Chức danh công việc** *(tùy chọn, chỉ dùng để hiển thị nhận diện, không dùng để phân quyền)*: Ví dụ *Thành viên*, *Kế toán*, *Thu mua*, *HCNS*, *Thủ kho*, *Ban chỉ huy công trường*.

**Quy tắc hiển thị nhãn vai trò của một người dùng:**
- Nếu không làm Trưởng phòng của phòng nào: hiển thị tên Cấp bậc (ví dụ: *Hội đồng quản trị*, *Điều hành*, *Nhân viên*).
- Nếu là Nhân viên và làm Trưởng phòng: hiển thị *Trưởng phòng [Danh sách mã phòng]* (ví dụ: *Trưởng phòng KTTM*).
- Nếu là cấp bậc khác (ví dụ Điều hành) và kiêm Trưởng phòng: hiển thị ghép *[Cấp bậc] · Trưởng phòng [Danh sách mã phòng]* (ví dụ: *Điều hành · Trưởng phòng QLDA*).

## 3.3. Ma trận phân quyền toàn hệ thống
Mọi quyết định phân quyền phải được kiểm soát tập trung tại một lớp quy tắc duy nhất ở phía máy chủ. Giao diện chỉ phản ánh lại để ẩn/hiện nút bấm.

| Hành động nghiệp vụ | Quản trị hệ thống | Hội đồng quản trị | Ban Điều hành | Trưởng phòng *(ở mọi cấp bậc)* | Nhân viên *(không là Trưởng phòng)* |
|---|---|---|---|---|---|
| **Xem Cây công việc** | Toàn bộ | Toàn bộ | Toàn bộ | Toàn bộ T1–T3; T4 thuộc hạng mục mình phụ trách, của chính mình hoặc thuộc phòng mình làm trưởng | Chỉ T4 của chính mình + chuỗi T1–T3 cha ở chế độ ngữ cảnh chỉ đọc |
| **Tạo Dự án (T1)** | Có | Có | Không | Không | Không |
| **Tạo Giai đoạn (T2) & Hạng mục (T3)** | Có | Không | Có, **chỉ trong Dự án mình phụ trách** | Không *(trừ khi là Điều hành phụ trách dự án đó)* | Không |
| **Tạo Đầu việc (T4)** | Có | Không | Không *(trừ khi kiêm Trưởng phòng phụ trách hạng mục)* | Có, **chỉ trong Hạng mục mình phụ trách** | Không |
| **Sửa thông tin Dự án (T1)** | Có | Có | Có, trong Dự án mình phụ trách | Không | Không |
| **Sửa thông tin Giai đoạn (T2) & Hạng mục (T3)** | Có | Không | Có, trong Dự án mình phụ trách | Không | Không |
| **Sửa thông tin Đầu việc (T4)** | Có | Không | Không | Có, trong Hạng mục mình phụ trách | Chỉ cập nhật ghi chú / vướng mắc của việc mình làm |
| **Đổi người phụ trách Dự án (T1)** | Có | Có | Không *(không tự đổi)* | Không | Không |
| **Đổi người phụ trách Giai đoạn (T2)** | Không *(luôn đi theo Điều hành của Dự án)* | Không | Không | Không | Không |
| **Đổi người phụ trách Hạng mục (T3)** | Có | Không | Có, trong Dự án mình phụ trách | Không | Không |
| **Đổi người làm Đầu việc (T4)** | Có | Không | Không | Có, trong Hạng mục mình phụ trách | Không |
| **Bắt đầu / Báo xong Đầu việc (T4)** | Có | Không | Không | Chỉ với đầu việc **mình là người làm** | Chỉ với đầu việc **mình là người làm** |
| **Duyệt / Trả về / Gỡ vướng Đầu việc (T4)** | Có | Không | Không | Có, trong Hạng mục mình phụ trách | Không |
| **Nghiệm thu Hạng mục (T3)** | Có | Không | Không | Có, với Hạng mục mình phụ trách | Không |
| **Nghiệm thu Giai đoạn (T2) & Dự án (T1)** | Có | Không | Có, với Dự án mình phụ trách | Không | Không |
| **Lưu trữ / Khôi phục Dự án (T1)** | Có | Có | Có, với Dự án mình phụ trách | Không | Không |
| **Lưu trữ / Khôi phục Giai đoạn (T2)** | Có | Không | Có, với Dự án mình phụ trách | Không | Không |
| **Xoá vĩnh viễn bất kỳ tầng nào** | Có | Không | Không | Không | Không |
| **Thêm / Xoá tệp khi giao việc** | Có | T1 | T1–T3 trong Dự án mình phụ trách | T4 trong Hạng mục mình phụ trách hoặc việc do mình giao | Không *(gửi tệp kết quả qua Trao đổi)* |
| **Ghi Nhật ký hằng ngày (T4)** | Có | Không | Không | Có, với việc của mình hoặc trong Hạng mục mình phụ trách | Có, với đầu việc của chính mình |
| **Xoá Nhật ký hằng ngày** | Có | Không | Không | Có | Không |
| **Viết Báo cáo tuần** | Không | Không | Không *(kể cả khi kiêm Trưởng phòng)* | Có, **chỉ khi cấp bậc là Nhân viên** | Có |
| **Xem Báo cáo tuần người khác** | Toàn công ty | Toàn công ty | Toàn công ty | Nhân sự thuộc phòng mình làm trưởng | Chỉ xem của chính mình |
| **Xem Danh bạ & Tải việc thành viên** | Toàn công ty | Toàn công ty | Toàn công ty | Chỉ nhân sự thuộc phòng mình làm trưởng | Không |
| **Xem Lịch sử toàn hệ thống** | Có | Có | Có | Không *(chỉ xem lịch sử từng mục có quyền đọc)* | Không *(chỉ xem lịch sử đầu việc của mình)* |

---

# PHẦN 4: CẤU TRÚC DỮ LIỆU NGHIỆP VỤ

Phần này định nghĩa đầy đủ các thực thể thông tin mà hệ thống phải quản lý, hoàn toàn ở góc độ nghiệp vụ.

## 4.1. Phòng ban & Nhân sự
- **Phòng ban**: Mã phòng (duy nhất), Tên phòng ban, Thứ tự hiển thị.
- **Tài khoản người dùng**:
  - Tên đăng nhập (duy nhất, không phân biệt chữ hoa/thường), Mật khẩu (lưu dạng mã hoá an toàn).
  - Họ và tên đầy đủ, Thư điện tử (tùy chọn), Cấp bậc (*Quản trị hệ thống / Hội đồng quản trị / Điều hành / Nhân viên*), Chức danh hiển thị (tùy chọn), Chữ cái viết tắt đại diện, Ảnh đại diện (tùy chọn).
  - Trạng thái hoạt động (Đang hoạt động / Ngưng hoạt động).
  - Liên kết với một hoặc nhiều Phòng ban, kèm đánh dấu có phải **Trưởng phòng** của phòng đó hay không.
  - Thời điểm tạo và thời điểm cập nhật gần nhất.

## 4.2. Cây công việc 4 tầng
Mỗi mục trong cây 4 tầng đều có **Mã định danh hiển thị** (duy nhất trong phạm vi cấp cha trực tiếp; riêng Dự án là duy nhất toàn hệ thống), **Tiêu đề** (bắt buộc), **Mô tả / Chỉ thị**, **Người phụ trách**, **Người tạo**, **Ngày bắt đầu**, **Hạn chót**, **Trạng thái** (1 trong 5 trạng thái chuẩn), **Tiến độ (%)** (từ 0 đến 100), **Trạng thái thu gọn/mở rộng** trên cây, **Thời điểm tạo** và **Thời điểm cập nhật gần nhất**.

Điểm đặc trưng riêng của từng tầng:
1. **Tầng 1 — Dự án**:
   - Không có mục cha.
   - Người phụ trách bắt buộc là một thành viên **Ban Điều hành**.
   - Tiến độ được tính tổng hợp từ các Giai đoạn đang hoạt động bên trong.
   - Có **Thời điểm lưu trữ** (để đánh dấu đã lưu trữ hay đang hoạt động).
2. **Tầng 2 — Giai đoạn**:
   - Bắt buộc thuộc một **Dự án**.
   - Người phụ trách luôn đồng bộ với **Điều hành phụ trách Dự án**.
   - Tiến độ được tính tổng hợp từ các Hạng mục bên trong.
   - Có thêm **Ghi chú điều hành** và **Cảnh báo điểm nghẽn** (tùy chọn).
   - Có **Thời điểm lưu trữ**.
3. **Tầng 3 — Hạng mục**:
   - Bắt buộc thuộc một **Giai đoạn**.
   - Bắt buộc gắn với một **Phòng ban** cụ thể.
   - Người phụ trách bắt buộc là **Trưởng phòng** của phòng ban đó.
   - Tiến độ được tính tổng hợp từ các Đầu việc bên trong.
4. **Tầng 4 — Đầu việc**:
   - Bắt buộc thuộc một **Hạng mục** (không tồn tại đầu việc rời).
   - Phòng ban tự động kế thừa theo phòng ban của Hạng mục chứa nó.
   - Người phụ trách (người làm) là chính Trưởng phòng phụ trách Hạng mục đó hoặc một Nhân viên thuộc cùng phòng ban.
   - Có **Người giao việc** (ghi nhận người đã tạo hoặc vừa điều chuyển đầu việc cho người làm khác).
   - Có **Mức độ ưu tiên**: *Khẩn cấp*, *Cao*, *Bình thường* (mặc định), *Thấp*.
   - Có **Ghi chú vướng mắc hiện tại** (1 dòng tóm tắt vướng mắc đang mở gần nhất để quản lý nhìn thấy ngay; tự động xoá trống khi được Gỡ vướng).
   - Tiến độ (0–100%) được cập nhật trực tiếp hoặc tự động đồng bộ từ Nhật ký hằng ngày.

## 4.3. Nhật ký công việc hằng ngày
- Gắn trực tiếp với một **Đầu việc (T4)**.
- Ràng buộc duy nhất: **Tối đa 1 bản ghi nhật ký cho mỗi cặp (Đầu việc, Ngày ghi nhận)**. Nếu ghi lại trong cùng một ngày, hệ thống cập nhật đè lên bản ghi của ngày đó.
- Các thông tin: Ngày nhật ký, Nội dung công việc đã làm *(bắt buộc)*, Kết quả đạt được, Khó khăn / vướng mắc phát sinh, Mức tiến độ tại thời điểm ghi (0–100%), Người ghi, Thời điểm ghi.

## 4.4. Dòng trao đổi & Yêu cầu hỗ trợ
- Gắn với một **Đầu việc (T4)**, sắp xếp theo dòng thời gian từ cũ đến mới.
- **Bất biến**: Không có chức năng sửa hay xoá tin nhắn đã gửi.
- Các thông tin: Nội dung trao đổi, Người gửi, Thời điểm gửi, **Loại tin** (1 trong 7 loại chuẩn):
  1. *Ghi chú*: Trao đổi tự do giữa người làm và Trưởng phòng.
  2. *Vướng mắc*: Thông báo gặp trở ngại cần hỗ trợ (có thêm trạng thái *Đã xử lý / Chưa xử lý*, Người xử lý, Thời điểm xử lý).
  3. *Bắt đầu*: Ghi nhận kèm thao tác bắt đầu làm việc.
  4. *Báo xong*: Ghi chú bàn giao kèm thao tác báo xong.
  5. *Hoàn thành*: Nhận xét kèm thao tác duyệt hoặc tự hoàn thành.
  6. *Trả về làm lại*: Lý do yêu cầu chỉnh sửa (bắt buộc nhập nội dung).
  7. *Gỡ vướng mắc*: Hướng xử lý kèm thao tác gỡ vướng.

## 4.5. Tài liệu đính kèm
- Gắn được cho **cả 4 tầng** (mỗi tệp thuộc đúng 1 mục ở Dự án, Giai đoạn, Hạng mục hoặc Đầu việc).
- Riêng với Đầu việc (T4), tệp được phân làm 2 loại rõ rệt:
  - **Tệp khi tạo / giao việc**: Gắn trực tiếp vào Đầu việc, không gắn tin trao đổi.
  - **Tệp trong luồng trao đổi**: Gắn vào một tin nhắn cụ thể trong dòng trao đổi (như tệp kết quả gửi lúc Báo xong, ảnh chụp vướng mắc, tệp hướng dẫn khi Trả về/Gỡ vướng).
- Thông tin lưu trữ: Tên tệp gốc, Định danh lưu trữ an toàn riêng biệt, Loại định dạng, Dung lượng (byte), Người tải lên, Thời điểm tải lên.

## 4.6. Báo cáo tuần
- Định danh duy nhất theo cặp **(Người viết, Ngày Thứ Hai đầu tuần)**.
- **Độc lập với cây công việc**: Không bắt buộc chọn mã đầu việc từ cây 4 tầng, cho phép nhân viên chủ động liệt kê cả các công việc phát sinh hoặc phối hợp ngoài kế hoạch.
- Các thông tin: Ngày đầu tuần (Thứ Hai), Ngày cuối tuần (Chủ Nhật), Thời điểm lưu gần nhất, và Danh sách các dòng công việc.
- Mỗi dòng công việc trong báo cáo gồm:
  - Tên công việc *(tối đa 200 ký tự)*
  - Kết quả đạt được *(tối đa 500 ký tự)*
  - Trạng thái *(chọn 1 trong 4: Hoàn thành, Đang làm, Chưa bắt đầu, Vướng mắc — mặc định Chưa bắt đầu)*
  - Vướng mắc / Đề xuất *(tối đa 500 ký tự)*

## 4.7. Hồ sơ lịch sử hệ thống (Audit Log)
- Ghi nhận tự động mọi sự kiện thay đổi quan trọng: tạo mới, cập nhật, đổi trạng thái, xoá, xử lý vướng mắc, lưu trữ/khôi phục, thêm/xoá tệp đính kèm, đăng nhập/đăng xuất.
- Thông tin mỗi dòng lịch sử: Loại đối tượng, Mã đối tượng, Hành động, Dữ liệu trước thay đổi, Dữ liệu sau thay đổi, Người thực hiện (lưu cả tên đăng nhập tại thời điểm đó để không mất dấu nếu tài khoản thay đổi), Địa chỉ truy cập, Thiết bị/trình duyệt, Thời điểm thực hiện.

---

# PHẦN 5: BỘ LUẬT NGHIỆP VỤ VÀ CÔNG THỨC TÍNH TOÁN

## 5.1. Luật Phân công & Điều chuyển người phụ trách
1. **Khi tạo Dự án (T1)**: Bắt buộc chọn 1 người thuộc cấp bậc *Điều hành*.
2. **Khi tạo Giai đoạn (T2)**: Người phụ trách tự động gán bằng Điều hành phụ trách Dự án; không cho chọn người khác.
3. **Khi đổi Điều hành phụ trách Dự án (T1)**: Toàn bộ các Giai đoạn (T2) thuộc Dự án đó tự động chuyển người phụ trách sang Điều hành mới.
4. **Khi tạo Hạng mục (T3)**: Bắt buộc chọn phòng ban và người phụ trách là **Trưởng phòng của phòng ban đó** (bất kể cấp bậc của người đó là Nhân viên hay Điều hành). Nếu một Trưởng phòng đứng đầu nhiều phòng ban, người tạo phải chọn rõ hạng mục thuộc phòng nào.
5. **Khi tạo hoặc đổi người làm Đầu việc (T4)**: Người được giao bắt buộc phải là chính **Trưởng phòng phụ trách Hạng mục** hoặc một **Nhân viên đang hoạt động thuộc phòng ban của Hạng mục**. Khi đổi sang người làm khác, người thực hiện thao tác đổi được ghi nhận là *Người giao việc* mới.

## 5.2. Luật Thời hạn & Múi giờ
1. **Thứ tự ngày hợp lệ**: Với mọi tầng, nếu có cả Ngày bắt đầu và Hạn chót thì bắt buộc `Ngày bắt đầu ≤ Hạn chót`. Áp dụng khi tạo mới và khi chỉnh sửa (kể cả khi chỉ sửa 1 trong 2 ngày).
2. **Nguyên tắc lồng nhau hai chiều (Cha – Con)**:
   - Khi tạo hoặc sửa mục con: `Ngày bắt đầu của con ≥ Ngày bắt đầu của cha` và `Hạn chót của con ≤ Hạn chót của cha`.
   - Khi sửa ngày của mục cha: Không được thu hẹp khoảng thời gian của mục cha khiến bất kỳ mục con nào đang có bị nằm ngoài khoảng ngày mới.
3. **Chuẩn ngày địa phương**: Ngày "Hôm nay" dùng để tính hạn chót, quá hạn, nhật ký và tuần hiện tại luôn lấy theo **ngày thực tế tại múi giờ địa phương** (không lấy theo giờ quốc tế UTC để tránh lỗi ghi nhầm sang ngày hôm qua vào khung giờ 00:00–07:00 sáng tại Việt Nam).

## 5.3. Luật Vòng đời 5 trạng thái & Nghiệm thu
Toàn hệ thống chỉ dùng 5 trạng thái: **Chưa bắt đầu**, **Đang làm**, **Chờ duyệt**, **Đang vướng**, **Đã xong**.

### Bảng chuyển đổi trạng thái hợp lệ:
| Trạng thái hiện tại | Các trạng thái được phép chuyển tới |
|---|---|
| **Chưa bắt đầu** | Đang làm, Đang vướng |
| **Đang làm** | Chờ duyệt, Đang vướng, Chưa bắt đầu |
| **Chờ duyệt** | Đã xong, Đang làm |
| **Đang vướng** | Đang làm, Chưa bắt đầu |
| **Đã xong** | *(Không có — trạng thái kết thúc vĩnh viễn, không ai được đổi kể cả Quản trị hệ thống)* |

### Phân quyền chuyển đổi:
- **Người làm đầu việc (T4)**: Chỉ được thực hiện 4 chuyển đổi:
  - *Chưa bắt đầu → Đang làm* (Bắt đầu)
  - *Đang làm → Chờ duyệt* (Báo xong)
  - *Đang làm → Đang vướng* (Báo gặp vướng mắc nghiêm trọng)
  - *Đang vướng → Chưa bắt đầu* (Thu hồi trạng thái bị chặn)
- **Trưởng phòng phụ trách Hạng mục (cho T3, T4)**, **Điều hành phụ trách Dự án (cho T1–T3)**, **Quản trị hệ thống**: Được chuyển theo toàn bộ bảng chuyển đổi hợp lệ ở trên, ngoại trừ việc chuyển T1–T3 sang *Đã xong* bắt buộc phải đi qua thao tác **Nghiệm thu**.
- **Trường hợp Trưởng phòng tự làm đầu việc trong hạng mục mình phụ trách**: Khi bấm hoàn thành từ *Đang làm*, đầu việc chuyển thẳng sang **Đã xong** (nút hiển thị nhãn **"Hoàn thành"** thay vì **"Báo xong"**).

### Thao tác xử lý của Trưởng phòng trên Đầu việc (T4):
- **Duyệt**: Chỉ áp dụng khi đầu việc đang *Chờ duyệt* → chuyển sang *Đã xong* (cho phép kèm nhận xét và tệp).
- **Trả về**: Chỉ áp dụng khi đầu việc đang *Chờ duyệt* → chuyển về *Đang làm* (**bắt buộc nhập lý do**, cho phép kèm tệp).
- **Gỡ vướng**: Xoá ghi chú vướng mắc hiện tại, đánh dấu *Đã xử lý* cho toàn bộ tin vướng mắc đang mở của đầu việc đó, và nếu trạng thái đang là *Đang vướng* thì chuyển về *Đang làm* (cho phép kèm ghi chú hướng xử lý và tệp).

### Luật Nghiệm thu mục cha (T1, T2, T3):
- Khi có ít nhất 1 mục con đang hoạt động có trạng thái khác *Chưa bắt đầu* hoặc tiến độ > 0%, mục cha đang ở *Chưa bắt đầu* sẽ tự động chuyển sang *Đang làm*.
- Không được phép đổi tay trạng thái mục cha sang *Đã xong* trong form chỉnh sửa thông thường.
- Thao tác **Nghiệm thu** chỉ thành công khi:
  - Đúng người có thẩm quyền (T3: Trưởng phòng phụ trách hạng mục; T2 & T1: Điều hành phụ trách dự án; hoặc Quản trị hệ thống).
  - Mục đó không nằm trong nhánh đã lưu trữ.
  - **100% các mục con trực tiếp đang hoạt động bên trong đều đã ở trạng thái Đã xong** (với Dự án T1, các Giai đoạn đã Lưu trữ được loại trừ khỏi điều kiện kiểm tra này). Nếu còn bất kỳ mục con nào chưa xong, hệ thống từ chối và thông báo rõ còn bao nhiêu mục con chưa hoàn tất.

## 5.4. Công thức tính toán cốt lõi

### 1. Tiến độ tổng hợp (Từ dưới lên)
- **Đầu việc (T4)**: Tiến độ lấy theo giá trị cập nhật trực tiếp hoặc giá trị tiến độ trong Nhật ký hằng ngày mới ghi (0–100%).
- **Hạng mục (T3)**: Bằng trung bình cộng (làm tròn số nguyên gần nhất) tiến độ của tất cả **Đầu việc** trực tiếp bên trong. Nếu chưa có đầu việc thì bằng 0%.
- **Giai đoạn (T2)**: Bằng trung bình cộng (làm tròn) tiến độ của tất cả **Hạng mục** trực tiếp bên trong.
- **Dự án (T1)**: Bằng trung bình cộng (làm tròn) tiến độ của tất cả **Giai đoạn đang hoạt động (chưa lưu trữ)** trực tiếp bên trong.
- **Thời điểm tính lại**: Thực hiện tức thì và đồng bộ toàn chuỗi (T4 → T3 → T2 → T1) mỗi khi: thay đổi tiến độ T4, ghi nhật ký làm đổi tiến độ T4, tạo mới mục con, xoá mục con, hoặc lưu trữ/khôi phục một Giai đoạn.

### 2. Định nghĩa thống nhất các trạng thái tính toán
- **Việc đang mở**: Là công việc có trạng thái khác *Đã xong* và khác *Chờ duyệt*.
- **Số ngày còn lại**: Hiệu số ngày giữa `Hạn chót` và `Ngày hôm nay` (số âm nghĩa là đã quá hạn bao nhiêu ngày).
- **Quá hạn**: Là mục có `Hạn chót < Ngày hôm nay` VÀ thuộc nhóm **Đang mở** (tức là khác *Đã xong* và khác *Chờ duyệt*). Mục chưa đặt hạn chót không tính là quá hạn.
- **Tới hạn hôm nay / Quá hạn & hôm nay**: Là mục thuộc nhóm **Đang mở** và có `Hạn chót ≤ Ngày hôm nay`.
- **Cần hỗ trợ / Đang có vướng mắc**: Là mục chưa *Đã xong* VÀ (`Trạng thái là Đang vướng` HOẶC `Có ghi chú vướng mắc hiện tại chưa được gỡ` HOẶC `Có cảnh báo điểm nghẽn ở cấp Giai đoạn`).
  > *Quy tắc quan trọng:* Việc nhân viên báo vướng mắc qua tin nhắn chỉ gắn ghi chú vướng mắc lên đầu việc chứ **không tự đổi trạng thái** sang *Đang vướng*. Do đó mọi bộ lọc, thẻ đếm và cảnh báo "Cần hỗ trợ" bắt buộc phải kiểm tra cả 2 điều kiện (trạng thái *Đang vướng* hoặc có ghi chú vướng mắc).

### 3. Tiến độ kế hoạch & Cảnh báo chậm tiến độ
- Với một mục có đủ `Ngày bắt đầu` và `Hạn chót` (và `Ngày bắt đầu ≤ Hạn chót`):
  - Nếu `Hôm nay < Ngày bắt đầu`: Tiến độ kế hoạch = **0%**.
  - Nếu `Hôm nay ≥ Hạn chót`: Tiến độ kế hoạch = **100%**.
  - Ngược lại: Tiến độ kế hoạch = Làm tròn của $\frac{\text{Số ngày đã trôi qua tính cả ngày bắt đầu}}{\text{Tổng số ngày của khoảng thời gian tính cả hai đầu}} \times 100\%$.
- **Độ chậm kế hoạch**: `Tiến độ kế hoạch − Tiến độ thực tế` (chỉ tính cho mục đang mở, không tính mục *Đã xong* hoặc *Chờ duyệt*).
- **Ngưỡng đưa vào danh sách "Cần chú ý"**: Độ chậm kế hoạch **từ 10 điểm % trở lên**.

### 4. Thống kê tải việc thành viên
- Chỉ tính cho những người làm đầu việc (Nhân viên và Trưởng phòng ở mọi cấp bậc; Điều hành kiêm Trưởng phòng chỉ tính trong phòng mình làm trưởng).
- Chỉ tính các đầu việc thuộc Dự án và Giai đoạn **chưa lưu trữ**.
- Trả về các con số thực (không bịa % đúng hạn hay % tải việc): Tổng số việc, Số việc đang mở, Số việc quá hạn, Số việc cần hỗ trợ.

## 5.5. Luật Lưu trữ & Xoá dữ liệu
- **Lưu trữ / Khôi phục**: Chỉ áp dụng ở cấp **Dự án (T1)** và **Giai đoạn (T2)**.
  - Cờ lưu trữ kế thừa xuống toàn bộ nhánh con bên dưới.
  - Mọi mục nằm trong nhánh lưu trữ chuyển sang chế độ **chỉ đọc tuyệt đối**: không thể tạo con, không thể sửa, không thể đổi trạng thái, không thể nghiệm thu, không thể thêm/xoá tệp.
  - Nhánh lưu trữ bị ẩn khỏi mọi màn hình làm việc thường ngày (chỉ hiện trên Cây công việc khi người có quyền bật chế độ xem *Mục lưu trữ*) và bị loại khỏi mọi phép tính tiến độ, KPI, tải việc thành viên và điều kiện nghiệm thu.
- **Xoá vĩnh viễn**: Chỉ Quản trị hệ thống mới có quyền. Khi xoá một mục cha, các mục con và tệp đính kèm vật lý liên quan được dọn dẹp đồng bộ; trước khi xoá một Đầu việc (T4), toàn bộ Nhật ký hằng ngày và Dòng trao đổi của đầu việc đó phải được sao chụp lưu vào Hồ sơ lịch sử để giữ truy vết.

---

# PHẦN 6: XÁC THỰC, PHIÊN LÀM VIỆC VÀ BẢO MẬT NGHIỆP VỤ

1. **Đăng nhập**:
   - Người dùng đăng nhập bằng *Tên đăng nhập* (không phân biệt chữ hoa/thường, tự động cắt khoảng trắng đầu cuối) và *Mật khẩu* (có nút ẩn/hiện mật khẩu).
   - Khi sai tài khoản hoặc sai mật khẩu, chỉ hiển thị thông báo lỗi chung *"Sai tài khoản hoặc mật khẩu"* để tránh lộ thông tin tài khoản tồn tại.
   - Mỗi lần đăng nhập tạo một phiên làm việc có hiệu lực **7 ngày**. Hết 7 ngày, người dùng phải đăng nhập lại.
2. **Đăng xuất**:
   - Thu hồi hiệu lực phiên hiện tại ở phía máy chủ và đưa người dùng về màn hình Đăng nhập.
3. **Đổi mật khẩu (ngay trên màn hình Đăng nhập)**:
   - Người dùng có thể chuyển đổi qua lại giữa biểu mẫu *Đăng nhập* và *Đổi mật khẩu*.
   - Yêu cầu nhập: Tên đăng nhập, Mật khẩu hiện tại, Mật khẩu mới, Xác nhận mật khẩu mới.
   - Quy tắc kiểm tra:
     - Phải điền đủ 4 trường.
     - Mật khẩu mới và Xác nhận phải trùng khớp.
     - Mật khẩu mới phải khác mật khẩu hiện tại.
     - Sai tên đăng nhập hoặc mật khẩu hiện tại trả thông báo lỗi chung *"Sai tài khoản hoặc mật khẩu hiện tại"*.
   - Không ép đăng xuất các phiên đang hoạt động trên thiết bị khác.
   - Sau khi đổi thành công, hiển thị thông báo thành công, xoá trắng các ô mật khẩu và tự động chuyển về màn hình Đăng nhập (điền sẵn tên đăng nhập vừa đổi).
4. **Kiểm soát quyền truy cập**:
   - Mọi yêu cầu đọc, tạo, sửa, duyệt, tải tệp, xem báo cáo, xem lịch sử đều phải xác thực phiên và kiểm tra phân quyền ở phía máy chủ.

---

# PHẦN 7: ĐẶC TẢ CHI TIẾT CÁC MÀN HÌNH CHÍNH

## 7.1. Thanh điều hướng đầu trang (Header)
Hiển thị cố định ở đầu màn hình sau khi đăng nhập:
- **Trái**: Biểu trưng nhận diện + Tên hệ thống *"Hệ thống công việc và báo cáo TAG"* (bấm vào quay về tab mặc định đầu tiên của vai trò).
- **Giữa**: Thanh chuyển đổi giữa các không gian làm việc theo đúng phân quyền vai trò:
  - *Hội đồng quản trị & Ban Điều hành (không kiêm Trưởng phòng)*: **Cây công việc**, **Báo cáo**.
  - *Trưởng phòng (ở mọi cấp bậc) & Quản trị hệ thống*: **Cây công việc**, **Giao việc nhóm**, **Việc của tôi**, **Báo cáo**.
  - *Nhân viên*: **Việc của tôi**, **Cây công việc**, **Báo cáo**.
  - Trên tab **Giao việc nhóm** hiển thị huy hiệu đỏ đếm số lượng đầu việc đang cần hỗ trợ (nếu > 0).
- **Phải**:
  - Thông tin phòng ban trực thuộc.
  - Biểu tượng Chuông thông báo điều hành (bấm vào mở nhanh tab *Giao việc nhóm*, có chấm đỏ nhấp nháy khi có việc cần hỗ trợ; vô hiệu hóa nếu vai trò không có tab *Giao việc nhóm*).
  - Nút tài khoản (ảnh/chữ đại diện, Họ tên, Nhãn vai trò) mở bảng thả xuống hiển thị: Họ tên, `@tên đăng nhập`, Chức danh, Nhãn vai trò, Danh sách phòng ban được phép truy cập, và nút **Đăng xuất**.
- **Trên màn hình điện thoại**: Thanh tab tự động xuống hàng thứ hai và hỗ trợ cuộn ngang mượt mà.

## 7.2. Màn hình 1: Cây công việc (Biểu đồ tiến độ 4 tầng)
- **Thanh công cụ trên cùng**:
  - Tiêu đề *"Cây công việc"* kèm chuỗi mô tả *Dự án → Giai đoạn → Hạng mục → Đầu việc*.
  - Bộ chuyển tháng: Nút *Tháng trước*, nhãn *"Tháng N/YYYY"*, nút *Tháng sau*, và nút *"Tháng này"* (chỉ hiện khi đang xem tháng khác tháng hiện tại).
  - Nút *Thu gọn tất cả / Mở rộng tất cả* (thu gọn sẽ ẩn Tầng 3 và Tầng 4 để nhìn tổng quan T1–T2).
  - Nút *Mục lưu trữ* (chỉ hiển thị cho Quản trị hệ thống, Hội đồng quản trị, Ban Điều hành): bật/tắt hiển thị các dự án và giai đoạn đã lưu trữ trong cây.
  - Nút *Thêm công việc mới* (hiển thị cho những vai trò có quyền tạo ít nhất 1 tầng).
- **Khu vực chỉ số nhanh & Tìm kiếm**:
  - Thống kê chỉ tính các mục **đang hoạt động** (không tính mục lưu trữ): Tiến độ trung bình các Dự án gốc, số lượng mục từng tầng, số mục đang có vướng mắc, tỷ lệ Hạng mục (T3) đúng hạn.
  - Ô tìm kiếm theo tên, mã hoặc tên người phụ trách (có độ trễ nhẹ khi gõ để mượt mà): khi một mục con khớp từ khoá, hệ thống **tự động giữ nguyên toàn bộ chuỗi mục cha** phía trên để không bị đứt cấu trúc cây.
- **Cấu trúc bảng cây & Biểu đồ theo tháng**:
  - Cột trái: Cây phân cấp sắp xếp đúng quan hệ cha → con, các mục cùng cấp sắp theo Mã tăng dần. Mỗi dòng có nút thu gọn/mở rộng riêng, nhãn tầng, mã, tiêu đề, người phụ trách, trạng thái, tiến độ %.
  - Cột phải: Lưới ngày trong tháng (28–31 cột, mỗi cột 1 ngày, tô nền nhẹ cho Thứ Bảy và Chủ Nhật). Đường kẻ dọc đánh dấu **"Hôm nay"** chỉ hiển thị khi đang xem tháng hiện tại.
  - Thanh tiến độ phân màu rõ ràng theo 4 tầng, nổi bật màu đỏ khi *Đang vướng*, có chấm cảnh báo với mức *Ưu tiên cao/Khẩn cấp*, và tông màu trung tính cho ngữ cảnh *Chỉ đọc* (với Nhân viên).
  - **Xử lý công việc nằm ngoài tháng đang xem**: Thay vì vẽ thanh bị kẹp giả ở mép biểu đồ, hiển thị ghi chú rõ ràng như *"← kết thúc dd/mm"* hoặc *"bắt đầu dd/mm →"*.
  - Chú thích màu sắc hiển thị khớp 100% với màu thanh đang vẽ.
  - Bấm vào bất kỳ dòng nào sẽ mở **Hộp thoại Chi tiết công việc**.

## 7.3. Màn hình 2: Giao việc nhóm
*Dành cho Trưởng phòng (mọi cấp bậc) và Quản trị hệ thống — hiển thị các Đầu việc (T4) thuộc các Hạng mục mình phụ trách (hoặc toàn bộ đối với Quản trị hệ thống).*
- **Đầu trang**:
  - Tiêu đề *"Giao việc nhóm"* và dòng tóm tắt số liệu thực: `X việc đang mở · Y quá hạn · Z chờ duyệt · W có vướng mắc`.
  - Nút **"Giao việc"**: Mở hộp thoại tạo mới ở chế độ Giao việc (cố định Tầng 4, bắt buộc chọn người làm).
- **Hộp "Cần bạn xử lý"**:
  - Gom các đầu việc chưa xong cần Trưởng phòng ra quyết định. Mỗi đầu việc chỉ xuất hiện **duy nhất 1 lần** theo lý do quan trọng nhất theo thứ tự:
    1. **Vướng mắc** (hiển thị nội dung vướng mắc gần nhất và số vướng mắc chưa xử lý nếu > 1) → Nút thao tác: **Gỡ vướng** (bấm vào tên việc mở thẳng tab *Trao đổi*).
    2. **Chờ duyệt** (hiển thị ngày báo xong & hạn chót) → Nút thao tác: **Trả về**, **Duyệt**.
    3. **Quá hạn** (hiển thị hạn chót, số ngày trễ, tiến độ %) → Nút thao tác: **Điều chỉnh** (đổi người làm hoặc dời hạn chót).
  - Nếu trống: hiển thị thông báo rõ *"Không có việc nào cần bạn duyệt, gỡ vướng hay xử lý quá hạn."*
- **Bảng toàn bộ công việc nhóm**:
  - Bộ lọc trạng thái: *Đang mở* (mặc định), *Tất cả*, *Chưa bắt đầu*, *Đang làm*, *Có vướng mắc*, *Chờ duyệt*, *Đã xong*.
  - Bộ lọc theo Thành viên (hiển thị tên thành viên kèm số việc mở/quá hạn), theo Mức độ ưu tiên (*Tất cả / Khẩn cấp / Cao / Bình thường / Thấp*) và ô tìm kiếm theo mã, tiêu đề, tên hạng mục, tên người làm.
  - Sắp xếp được theo cột: *Hạn chót* (mặc định tăng dần), *Người làm*, *Trạng thái* (ưu tiên Đang vướng → Chờ duyệt → Đang làm → Chưa bắt đầu → Đã xong), *Tiến độ*. Khi cùng giá trị cột sắp xếp, tự động ưu tiên mức độ ưu tiên cao hơn rồi đến Mã.
  - Bấm vào từng dòng mở **Hộp thoại Chi tiết công việc**.

## 7.4. Màn hình 3: Việc của tôi
*Dành cho Nhân viên, Trưởng phòng (mọi cấp bậc) và Quản trị hệ thống — hiển thị các Đầu việc (T4) mà chính người đang đăng nhập là người thực hiện.*
- **Đầu trang & 4 thẻ số liệu**:
  - Lời chào cá nhân hoá kèm nhãn vai trò và `@tên đăng nhập`. (Nếu là Trưởng phòng, hiển thị dòng hướng dẫn ngắn: tạo đầu việc và hỗ trợ nhân viên thực hiện ở tab *Giao việc nhóm*.)
  - 4 thẻ số liệu dùng chung định nghĩa với bộ lọc bên dưới: **Cần làm** (kèm số đang làm / chưa bắt đầu), **Quá hạn & hôm nay** (kèm số quá hạn / tới hạn hôm nay), **Chờ duyệt**, **Đã nghiệm thu**.
- **Bộ lọc & Sắp xếp**:
  - 3 nhóm chính phân hoạch trọn vẹn danh sách: **Cần làm** (mặc định, mọi việc chưa báo xong), **Chờ duyệt**, **Đã nghiệm thu**.
  - 2 lối tắt lọc nhanh bên trong nhóm *Cần làm*: **Quá hạn & hôm nay** (dựa hoàn toàn vào hạn chót ≤ hôm nay) và **Đang vướng** (bao gồm cả việc đang có ghi chú vướng mắc).
  - Bộ lọc Mức độ ưu tiên (*Khẩn cấp / Cao / Bình thường / Thấp*).
  - Quy tắc sắp xếp cố định ở mọi nhóm: **Hạn chót gần nhất lên trước** (việc quá hạn tự động nổi lên đầu, việc không có hạn xuống cuối) → cùng hạn thì **Mức ưu tiên cao hơn lên trước** → sau đó theo Mã.
- **Danh sách đầu việc & Ghi nhật ký hằng ngày tại chỗ**:
  - Mỗi đầu việc hiển thị: Mã, Tiêu đề, Hạng mục cha, Mức ưu tiên, Hạn chót (đánh dấu đỏ nếu quá hạn), Trạng thái, Số lần báo vướng mắc / tin trao đổi / tệp đính kèm, và nút thao tác nhanh theo trạng thái:
    - Khi *Chưa bắt đầu*: nút **Bắt đầu** (chuyển ngay sang *Đang làm*).
    - Khi *Đang làm*: nút **Báo xong** (hoặc **Hoàn thành** nếu là Trưởng phòng tự làm việc trong hạng mục mình) → mở hộp thoại nhập ghi chú kết quả & đính kèm tệp bàn giao.
  - Mở rộng ngay tại dòng để **Ghi nhật ký hôm nay** gồm 4 trường: *Mô tả công việc hôm nay* (bắt buộc khi lưu), *Kết quả đạt được*, *Vướng mắc (nếu có)*, và *Thanh kéo tiến độ (0–100%)*.
  - **Bảo vệ bản nháp**:
    - Nội dung chỉ thị ban đầu của người giao **tuyệt đối không** bị điền sẵn vào ô "Mô tả công việc hôm nay".
    - Bản nháp chưa lưu được tự động lưu tạm theo từng người dùng và từng ngày (đổi tab hay tải lại trang không mất; sang ngày mới tự động làm mới để không lưu nhầm).
    - Thanh công cụ hiển thị số nhật ký đang soạn chưa lưu, cảnh báo nếu có nháp thiếu mô tả, nút **Lưu tất cả nhật ký** và nút **Bỏ nháp** (có hộp thoại xác nhận).
    - Cảnh báo trình duyệt nếu người dùng định đóng trang khi vẫn còn nháp chưa lưu.
  - Xem nhanh **Lịch sử nhật ký 7 ngày gần nhất** (không gồm hôm nay) ngay bên dưới từng đầu việc.

## 7.5. Màn hình 4: Báo cáo
Gồm 3 phân hệ con (hiển thị đúng phân hệ theo vai trò):

### Phân hệ A: Báo cáo tổng quan *(Dành cho Quản trị hệ thống, HĐQT, Ban Điều hành, Trưởng phòng)*
*Hội đồng quản trị và Ban Điều hành mặc định mở phân hệ này khi vào tab Báo cáo.*
- Tiêu đề *"Báo cáo tổng quan"* kèm thời điểm thực tế hiện tại.
- **Thẻ chỉ số tổng hợp**: Tiến độ trung bình Tầng 1 (Dự án), Tầng 2 (Giai đoạn kèm tiến độ từng giai đoạn), Tầng 3 (Hạng mục kèm tỷ lệ đúng hạn), và tổng số mục đang có vướng mắc.
- **Danh sách "Cần chú ý"**:
  - Quét toàn bộ mục chưa *Đã xong* ở cả 4 tầng; mỗi mục lấy lý do nghiêm trọng nhất theo thứ tự: **Vướng mắc** > **Quá hạn** (trễ nhiều ngày nhất lên trước) > **Chậm kế hoạch từ 10 điểm % trở lên** (chậm nhiều nhất lên trước).
  - Hiển thị mặc định 10 dòng đầu, có nút xem toàn bộ; bấm vào từng dòng mở Chi tiết công việc.
- **Tiến độ Dự án & Giai đoạn**:
  - Danh sách từng Dự án và các Giai đoạn trực thuộc; mỗi dòng có thanh tiến độ thực tế kèm **vạch mốc tiến độ kế hoạch (%)** và cảnh báo màu cam nếu chậm ≥ 10 điểm %. Bấm vào mở Chi tiết công việc.
- **Tổng hợp theo Phòng ban** *(dành cho Quản trị hệ thống, HĐQT, Ban Điều hành)*:
  - Bảng thống kê từng phòng ban: Số việc đang mở, Quá hạn, Đang vướng, Tỷ lệ đã nộp Báo cáo tuần trong tuần hiện tại (hiển thị tên những người chưa nộp). Sắp xếp phòng có nhiều quá hạn & vướng mắc lên đầu; bấm mở rộng để xem tải việc từng thành viên trong phòng.
- **Phân bổ tải việc thành viên** *(dành cho Trưởng phòng cấp nhân viên trong phạm vi phòng mình)*:
  - Thanh tải việc so sánh tương đối với người đang có nhiều việc mở nhất, kèm số việc mở, quá hạn, đang vướng.
- **Hoạt động nhân viên hôm nay**:
  - Tổng hợp các Nhật ký công việc đã ghi trong ngày hôm nay (thu gọn theo phòng ban ở góc nhìn toàn công ty).

### Phân hệ B: Báo cáo tuần của tôi *(Dành cho Nhân viên và Trưởng phòng cấp nhân viên)*
- **Thanh công cụ**: Hiển thị tuần đang chọn (Thứ Hai – Chủ Nhật), nút *Tuần trước*, *Tuần sau* (khóa không cho đi sang tuần tương lai), nút *Lịch sử* (liệt kê tối đa 26 tuần gần nhất thực sự có dữ liệu kèm số đầu việc và số vướng mắc), nút *In / PDF*, và nút **Lưu báo cáo** (chỉ bật khi đang ở tuần hiện tại và có thay đổi chưa lưu).
- **Bảng nhập liệu**:
  - 4 cột: *Tên công việc*, *Kết quả*, *Trạng thái* (Hoàn thành / Đang làm / Chưa bắt đầu / Vướng mắc), *Vướng mắc / Đề xuất*.
  - Cho phép thêm dòng mới, xoá dòng (luôn giữ tối thiểu 1 dòng trống).
  - **Cơ chế chống mất dữ liệu**: Chặn chuyển tuần nếu đang có thay đổi chưa lưu và nhắc người dùng lưu trước; cảnh báo trình duyệt nếu đóng trang khi chưa lưu.
  - **Khóa sổ tự động**: Khi mở các tuần quá khứ, toàn bộ bảng tự động ở chế độ chỉ đọc; ô trống hiển thị dấu `—`.

### Phân hệ C: Tổng hợp báo cáo tuần *(Dành cho Quản trị hệ thống, HĐQT, Ban Điều hành, Trưởng phòng)*
- Phạm vi tự động theo vai trò: Trưởng phòng xem nhân sự thuộc phòng mình làm trưởng; HĐQT, Ban Điều hành và Quản trị hệ thống xem toàn công ty.
- Thanh chọn tuần (*Tuần trước / Tuần sau*, không cho xem tuần tương lai) và nút *In / PDF* (có tiêu đề bản in chuẩn).
- Dòng tổng kết nhanh: `X/Y đã lập · Z chưa lập · W vướng mắc`.
- Bảng danh sách gồm **tất cả người thuộc diện viết báo cáo tuần** trong phạm vi (kể cả người chưa nộp, hiển thị mờ hơn để dễ nhận biết): STT, Họ tên (kèm nhãn Trưởng phòng nếu có), Phòng ban, Số đầu việc, Số vướng mắc, Tình trạng nộp, Thời điểm cập nhật gần nhất.
- Bấm vào bất kỳ người nào sẽ mở chi tiết báo cáo tuần của người đó ở chế độ **chỉ đọc** (có nút quay lại danh sách).

---

# PHẦN 8: ĐẶC TẢ CÁC HỘP THOẠI TƯƠNG TÁC CHÍNH

## 8.1. Hộp thoại Thêm công việc mới / Giao việc
Hỗ trợ 2 chế độ:
- **Chế độ Lập kế hoạch** (mở từ *Cây công việc*): Cho phép chọn tầng trong phạm vi các tầng vai trò hiện tại được quyền tạo.
- **Chế độ Giao việc** (mở từ *Giao việc nhóm*): Khóa cố định ở Tầng 4 (Đầu việc) và bắt buộc chọn người làm.

**Hành vi thông minh của biểu mẫu:**
1. **Chọn mục cha**: Chỉ liệt kê các mục cấp trên trực tiếp đang hoạt động mà người dùng có quyền tạo con bên dưới. Nếu không có mục cha nào hợp lệ, hiển thị thông báo rõ.
2. **Tự động gợi ý thời hạn**: Khi chọn mục cha, Ngày bắt đầu và Hạn chót mặc định được tính sao cho nằm gọn trong khoảng ngày của mục cha. Kiểm tra lỗi ngay lập tức nếu `Ngày bắt đầu > Hạn chót` hoặc nằm ngoài khung ngày của mục cha.
3. **Lọc người phụ trách hợp lệ theo tầng**:
   - Tầng 1: Chỉ liệt kê thành viên *Ban Điều hành*.
   - Tầng 2: Tự động kế thừa Điều hành của Dự án (không cho chọn).
   - Tầng 3: Chỉ liệt kê các *Trưởng phòng* (ở mọi cấp bậc); nếu người được chọn làm Trưởng nhiều phòng, hiển thị thêm ô chọn Phòng ban cho Hạng mục.
   - Tầng 4: Chỉ liệt kê Trưởng phòng phụ trách Hạng mục đó và Nhân viên thuộc cùng phòng ban.
4. **Đính kèm tệp ngay khi tạo**: Cho phép chọn một hoặc nhiều tệp ở cả 4 tầng; tệp được tải lên ngay sau khi mục công việc được tạo thành công.
5. **Chỉ đóng hộp thoại khi lưu thành công**: Khi đang gửi dữ liệu, khoá nút bấm và không cho đóng hộp thoại đột ngột.

## 8.2. Hộp thoại Chi tiết công việc
Hiển thị dưới dạng hộp thoại lớn **2 cột** (tự động chuyển thành toàn màn hình trên điện thoại), hỗ trợ mở trực tiếp qua đường dẫn chia sẻ.

### Cột trái (Nội dung & Tương tác):
1. **Chỉ thị / Mô tả công việc**: Hiển thị đầy đủ nội dung yêu cầu (và *Ghi chú điều hành*, *Cảnh báo điểm nghẽn* nếu là Giai đoạn T2).
2. **Tài liệu khi tạo / giao việc**: Hiển thị ở cả 4 tầng. Người có quyền được tải thêm tệp mới hoặc xoá tệp giao việc; mọi người có quyền xem đều tải xuống được.
3. **Khu vực chuyển tab (riêng Đầu việc T4)**:
   - **Tab Trao đổi** *(mặc định)*: Hiển thị toàn bộ dòng trao đổi từ cũ đến mới (kèm nhãn loại tin, thời điểm địa phương, người gửi và tệp đính kèm từng tin). Có khung nhập tin mới ngay bên dưới để gửi *Ghi chú* hoặc *Báo vướng mắc* (có thể đính kèm tệp).
   - **Tab Lịch sử**: Dòng thời gian gộp gồm các mốc thay đổi thực tế (tạo mới, đổi trạng thái, cập nhật, nhật ký hằng ngày, xử lý vướng mắc, đính kèm tệp...) được diễn đạt bằng câu tiếng Việt dễ hiểu.

### Cột phải (Trạng thái, Thao tác & Thuộc tính):
1. **Trạng thái hiện tại & Cụm nút thao tác theo vai trò**:
   - *Người làm đầu việc (T4)*: Nút **Bắt đầu** (khi *Chưa bắt đầu*), nút **Báo xong** hoặc **Hoàn thành** (khi *Đang làm*).
   - *Trưởng phòng phụ trách (T4)*: Nút **Duyệt** và **Trả về** (khi *Chờ duyệt*), nút **Gỡ vướng mắc** (khi đang vướng hoặc có ghi chú vướng mắc).
   - Khi bấm *Báo xong / Hoàn thành / Duyệt / Trả về / Gỡ vướng*: Mở khung nhập ghi chú và chọn tệp **ngay tại chỗ trong cột phải** (không bật thêm hộp thoại chồng lên nhau). Riêng *Trả về* bắt buộc nhập lý do.
   - *Nghiệm thu mục cha (T1–T3)*: Hiển thị nút **Nghiệm thu** cho người có thẩm quyền; nếu còn mục con chưa xong thì vô hiệu hóa và giải thích rõ còn bao nhiêu mục con chưa hoàn tất.
2. **Thuộc tính chi tiết**: Mức ưu tiên (T4), Người phụ trách, Người giao việc (nếu khác người làm), Phòng ban, Ngày bắt đầu, Hạn chót (kèm số ngày còn lại hoặc số ngày quá hạn), Thanh tiến độ (%).
3. **Nút Chỉnh sửa**: Chuyển các trường hợp lệ sang chế độ sửa (tôn trọng ràng buộc ngày cha–con, không cho chọn tay trạng thái *Đã xong* ở T1–T3, chỉ thoát chế độ sửa sau khi máy chủ lưu thành công).
4. **Nút Lưu trữ / Khôi phục** *(chỉ T1 và T2, đúng thẩm quyền)*: Hiển thị rõ trạng thái nếu mục đang thuộc nhánh lưu trữ.

---

# PHẦN 9: QUY TẮC TỆP ĐÍNH KÈM VÀ HIỂN THỊ THỜI GIAN

## 9.1. Quy chuẩn tệp đính kèm
- **Định dạng chấp nhận**:
  - Hình ảnh: JPG, JPEG, PNG, GIF, WEBP.
  - Tài liệu: PDF, Word (.doc, .docx), Excel (.xls, .xlsx), PowerPoint (.pptx).
- **Dung lượng tối đa**: **25 MB** mỗi tệp. Không nhận tệp rỗng.
- **Kiểm tra an toàn hai lớp**: Kiểm tra cả phần mở rộng tên tệp lẫn cấu trúc nội dung thực bên trong tệp để chặn tệp đổi đuôi giả mạo.
- **Bảo mật tải xuống**: Không công khai đường dẫn tệp trực tiếp; mọi lượt tải xuống đều phải đi qua bước kiểm tra quyền xem mục công việc chứa tệp đó.
- **Quyền xoá tệp**:
  - Tệp gắn trong tin nhắn *Trao đổi*: **Không ai được xoá** (bảo toàn chứng cứ trao đổi).
  - Tệp *khi tạo / giao việc*: Chỉ người đã tải lên hoặc Quản trị hệ thống (trong phạm vi quyền đính kèm của mục) mới được xoá, và không được xoá khi mục đã Lưu trữ.

## 9.2. Quy chuẩn hiển thị ngày và giờ
- **Ngày**: Định dạng Việt Nam `dd/mm/yyyy` (hoặc `dd/mm` ở các cột bảng gọn).
- **Ngày giờ**: Mọi mốc thời gian hệ thống (lúc tạo, lúc báo xong, lúc gửi trao đổi, lúc lưu báo cáo tuần) phải được quy đổi và hiển thị theo **giờ địa phương của người xem** ở định dạng `dd/mm/yyyy HH:mm`, không hiển thị giờ quốc tế thô gây lệch múi giờ.

---

# PHẦN 10: ĐIỀU HƯỚNG, CHIA SẺ LIÊN KẾT VÀ TRẢI NGHIỆM NGƯỜI DÙNG

1. **Chia sẻ liên kết trực tiếp & Nút Quay lại**:
   - Mỗi màn hình chính và phân hệ báo cáo có đường dẫn riêng biệt, hỗ trợ nút Quay lại / Tiến tới của trình duyệt.
   - Các bộ lọc đang chọn (trạng thái, thành viên, mức ưu tiên, tháng trên Cây công việc, chế độ xem mục lưu trữ), mục công việc đang mở trong hộp thoại chi tiết và tab đang mở (*Trao đổi / Lịch sử*) đều được lưu trên đường dẫn — giúp người dùng sao chép liên kết gửi cho đồng nghiệp mở ra đúng ngữ cảnh đó.
   - Nếu người dùng truy cập đường dẫn không hợp lệ hoặc không thuộc quyền xem của vai trò mình, hệ thống tự động chuyển hướng về trang mặc định của vai trò đó.
2. **Phản hồi người dùng rõ ràng**:
   - Thông báo nổi (toast) hỗ trợ xếp hàng nhiều thông báo liên tiếp với 3 sắc thái rõ ràng: *Thành công*, *Cảnh báo*, *Lỗi* (không dùng màu cảnh báo thay cho lỗi).
   - Mọi hộp thoại đều hỗ trợ nhấn phím `Esc` để đóng (trừ khi đang trong quá trình gửi dữ liệu), giữ tiêu điểm bàn phím bên trong hộp thoại khi mở.
3. **Chuẩn đọc tiếng Việt & Đa thiết bị**:
   - Cỡ chữ tối thiểu trên toàn bộ ứng dụng là **12px** để đảm bảo dấu thanh tiếng Việt luôn đọc rõ nét.
   - Tương thích hoàn chỉnh từ màn hình máy tính rộng đến điện thoại di động (hộp thoại chi tiết mở toàn màn hình, bảng có cuộn ngang, thanh điều hướng không bị tràn).

---

# PHẦN 11: CÁC TÌNH HUỐNG BIÊN BẮT BUỘC KIỂM SOÁT

Đội ngũ phát triển lại cần đặc biệt đảm bảo các tình huống biên sau được xử lý chính xác tuyệt đối:

1. **Ghi nhật ký vào sáng sớm (00:00 – 07:00)**: Phải ghi nhận đúng ngày địa phương hôm nay, không bị lệch về ngày hôm qua do múi giờ quốc tế.
2. **Ghi nhật ký nhiều lần trong cùng một ngày (hoặc gửi đồng thời)**: Không bao giờ tạo 2 bản ghi trùng ngày cho cùng 1 đầu việc; luôn cập nhật đè an toàn và tính lại tiến độ toàn chuỗi cha.
3. **Thu hẹp thời hạn mục cha**: Phải kiểm tra tất cả mục con bên dưới và chặn lưu nếu có bất kỳ mục con nào có ngày bắt đầu sớm hơn hoặc hạn chót trễ hơn khung mới của mục cha.
4. **Nghiệm thu Dự án có Giai đoạn đã Lưu trữ**: Giai đoạn đã Lưu trữ không làm chặn việc nghiệm thu Dự án (chỉ yêu cầu 100% Giai đoạn *đang hoạt động* đã xong).
5. **Báo vướng mắc không đổi trạng thái**: Nhân viên chỉ ghi vướng mắc trong Trao đổi mà trạng thái vẫn là *Đang làm* thì đầu việc đó **vẫn phải** xuất hiện ở hộp *Cần bạn xử lý*, bộ lọc *Có vướng mắc*, huy hiệu đỏ trên thanh điều hướng và *Báo cáo tổng quan*.
6. **Điều hành kiêm Trưởng phòng**:
   - Xem được toàn công ty (quyền Điều hành) VÀ có đủ 4 tab kể cả *Giao việc nhóm* và *Việc của tôi* (quyền Trưởng phòng).
   - **Không** phải viết Báo cáo tuần (vì cấp bậc là Điều hành, không phải Nhân viên).
   - Khi xuất hiện trong danh sách tải việc thành viên, chỉ tính ở phòng ban mà người đó làm Trưởng phòng.
7. **Mất kết nối hoặc hết hạn phiên khi đang thao tác**: Tuyệt đối không báo "Thành công" giả; giữ nguyên dữ liệu trên biểu mẫu/bản nháp để người dùng không bị mất công nhập liệu.
8. **Trưởng phòng tự làm việc trong hạng mục mình phụ trách**: Nút kết thúc hiển thị *"Hoàn thành"* và chuyển thẳng sang *Đã xong* không qua bước *Chờ duyệt*.
9. **Đầu việc đang Chờ duyệt quá ngày hạn chót**: Không bị đánh dấu *Quá hạn* trên bất kỳ màn hình, thẻ số liệu hay báo cáo nào.
10. **Truy cập lịch sử trái phép**: Nhân viên không thể xem lịch sử thay đổi của đầu việc thuộc người khác; Trưởng phòng cấp nhân viên không thể xem lịch sử đầu việc thuộc phòng ban khác.

---

# PHẦN 12: DỮ LIỆU KHỞI TẠO MẪU VÀ BỘ KỊCH BẢN NGHIỆM THU

Để xác nhận hệ thống xây dựng mới đáp ứng đúng 100% đặc tả, cần chuẩn bị 2 chế độ khởi tạo dữ liệu và kiểm thử qua 8 kịch bản đầu-cuối:

## 12.1. Hai chế độ khởi tạo dữ liệu
1. **Khởi tạo tổ chức sạch**: Chỉ tạo 6 phòng ban chuẩn và danh sách tài khoản nhân sự theo cơ cấu thực (Quản trị hệ thống, Hội đồng quản trị, Ban Điều hành kiêm Trưởng ban QLDA, các Trưởng phòng chuyên môn KTTM / NS / BCT, và các Nhân viên từng phòng), chưa có dự án mẫu.
2. **Khởi tạo kèm dữ liệu trình diễn**: Tạo thêm dự án mẫu có đủ 4 tầng (Dự án → Giai đoạn → Hạng mục theo từng phòng → Đầu việc), nhật ký hằng ngày và báo cáo tuần; các mốc ngày tự động dịch theo ngày hiện tại để dự án luôn ở trạng thái đang triển khai thực tế.

## 12.2. Tám kịch bản kiểm thử nghiệm thu bắt buộc
1. **Luồng phân cấp chuẩn từ trên xuống**: HĐQT tạo Dự án giao Điều hành → Điều hành tạo Giai đoạn và Hạng mục giao Trưởng phòng → Trưởng phòng tạo Đầu việc giao Nhân viên cùng phòng. Xác nhận sai vai trò hoặc sai phòng ban đều bị chặn.
2. **Luồng thực thi & duyệt đầu việc**: Nhân viên bấm *Bắt đầu* → ghi *Nhật ký* cập nhật tiến độ (kiểm tra tiến độ Hạng mục / Giai đoạn / Dự án tự động tăng đúng trung bình cộng) → bấm *Báo xong* kèm tệp kết quả → Trưởng phòng *Trả về* (kiểm tra bắt buộc nhập lý do) → Nhân viên *Báo xong* lại → Trưởng phòng *Duyệt* (kiểm tra *Đã xong* không đổi ngược được nữa).
3. **Luồng vướng mắc & gỡ vướng**: Nhân viên gửi *Vướng mắc* → kiểm tra xuất hiện ngay ở hộp *Cần bạn xử lý* và huy hiệu đỏ → Trưởng phòng bấm *Gỡ vướng* → kiểm tra ghi chú vướng mắc được xoá và tin vướng mắc chuyển *Đã xử lý*.
4. **Luồng nghiệm thu cha**: Thử nghiệm thu Hạng mục/Giai đoạn khi còn 1 mục con chưa xong (phải bị chặn) → hoàn tất toàn bộ mục con → nghiệm thu thành công.
5. **Luồng thời hạn hai chiều**: Thử tạo mục con vượt ngày cha (bị chặn) → thử thu hẹp ngày cha làm lọt mục con (bị chặn).
6. **Luồng lưu trữ & khôi phục**: Điều hành lưu trữ 1 Giai đoạn → kiểm tra nhánh đó biến mất khỏi mọi view thường ngày, không tính vào tiến độ Dự án, không chỉnh sửa được → bật *Mục lưu trữ* trên Cây công việc → khôi phục lại hoạt động bình thường.
7. **Luồng báo cáo tuần**: Nhân viên và Trưởng phòng cấp nhân viên soạn & lưu báo cáo tuần hiện tại → kiểm tra tuần quá khứ là chỉ đọc, không sang được tuần tương lai → kiểm tra Điều hành (dù kiêm Trưởng phòng) không có màn hình viết báo cáo tuần → kiểm tra HĐQT/Điều hành xem được tổng hợp toàn công ty, Trưởng phòng chỉ xem được phòng mình.
8. **Luồng đổi mật khẩu & bảo mật phiên**: Đổi mật khẩu từ màn hình đăng nhập → đăng nhập lại bằng mật khẩu mới → kiểm tra đăng xuất huỷ hiệu lực phiên cũ.
