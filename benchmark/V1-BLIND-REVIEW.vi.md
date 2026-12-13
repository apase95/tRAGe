# Phiếu rà mù v1 — tRAGe Airline

> Phiếu dưới đây là bản nháp lịch sử. Các sửa đổi đã được người dùng duyệt nằm trong [manifest đã khóa](v1-reviewed-intents.jsonl); xem [kết quả nghiệm thu](V1-REVIEWED-ACCEPTANCE.vi.md).

Phiếu chỉ dùng metadata nguồn đã lọc; chưa chạy retrieval trên các câu này. Ví dụ span bên dưới là nhãn đề xuất, không phải kết quả của tRAGe. Không cần tự kiểm toàn bộ các span khớp một điều kiện.

**Corpus:** 400 run (230 pass, 170 fail). `outcome` là kết quả tác vụ do benchmark xác minh, không phải trạng thái tool. `unknown` ở tín hiệu không có nghĩa là kết quả thành công hay thất bại.

## Cách duyệt

- Đọc câu hỏi, điều kiện gửi kèm API và 1–2 ví dụ span. Kiểm tra metadata có đủ để kết luận đúng điều câu hỏi yêu cầu không. Nếu câu hỏi đòi chi tiết mà metadata đã bỏ, sửa, loại hoặc đổi sang ca thiếu bằng chứng.
- Có thể chỉnh ô **Quyết định** ngay trong file hoặc trả lời `Duyệt tất cả trừ B12, ...`, kèm bản sửa. Lựa chọn: `duyệt`, `sửa: ...`, `loại`, `thiếu bằng chứng`. Các ô `☐` là chưa duyệt.
- Mỗi câu B cần ít nhất một span đúng trong 5 chunk; ngưỡng tập B ≥90%. Câu N chấm riêng: không được trả span không liên quan. Với audit, 5×25 là xem trước, còn duyệt hết phải khớp tập kỳ vọng, không trùng/không sai.
- Các ví dụ là trace ID đã băm (hiện 12 ký tự đầu) và `span_id`. Không có nội dung hội thoại, đối số hay payload tool. Những câu bắt đầu bằng “cố”/“gọi công cụ” được chấm theo *sự kiện tool*, không khẳng định hành động đã thành công.
- Xem metadata đầy đủ của các span khớp nhãn cho một câu bằng `uv run --locked python -m benchmark.prepare_v1_blind_review --case B01`. Lệnh chỉ đọc dữ liệu local và không gọi API truy xuất.

## Câu tìm bằng chứng

| ID | Câu hỏi | Điều kiện nhãn / ví dụ từ nguồn | Quyết định |
| --- | --- | --- | --- |
| B01 | Cho xem ví dụ lệnh dò chuyến bay không qua cảnh đã được chạy. | `search_direct_flight`; outcome `passed` · 229 span · `0ad3489bd2bb/11:0` (`ok`, `unknown`), `c98deb00d035/11:0` (`ok`, `unknown`) | ☐ |
| B02 | Which trace looked up an option with a single connection? | `search_onestop_flight`; outcome `failed` · 40 span · `b8a782e1d0f2/20:0` (`ok`, `unknown`), `ff75ba499666/17:0` (`ok`, `unknown`) | ☐ |
| B03 | Tìm lần agent tra chuyến bay thẳng mà danh sách trả về rỗng. | `search_direct_flight`; outcome `passed`; tín hiệu `empty_result` · 61 span · `c93e704430ef/12:0` (`ok`, `empty_result`), `9c32f32b614f/14:0` (`ok`, `empty_result`) | ☐ |
| B04 | Show where the assistant checked a flight's operational status. | `get_flight_status`; outcome `passed` · 39 span · `b7fc5cbbda19/15:0` (`ok`, `unknown`), `b94ef778d53a/9:0` (`ok`, `unknown`) | ☐ |
| B05 | Cho ví dụ agent từng lấy thông tin của khách hàng. | `get_user_details`; outcome `failed` · 130 span · `bb8688f7504b/5:0` (`ok`, `unknown`), `7a1aeacb3a1b/5:0` (`ok`, `unknown`) | ☐ |
| B06 | Show a trace where an existing reservation record was retrieved. | `get_reservation_details`; outcome `passed` · 467 span · `70ce9d01f17d/5:0` (`ok`, `unknown`), `eb9b59fe8a31/5:0` (`ok`, `unknown`) | ☐ |
| B07 | Tôi muốn xem chi tiết đặt chỗ đã được tra ở lần chạy nào. | `get_reservation_details`; outcome `failed` · 476 span · `aef79111fc94/5:0` (`ok`, `unknown`), `bb8688f7504b/9:0` (`ok`, `unknown`) | ☐ |
| B08 | Find an example where the reservation was canceled during the run. | `cancel_reservation`; outcome `passed` · 18 span · `6ea9422cf36d/21:0` (`ok`, `unknown`), `fa453866abb3/15:0` (`ok`, `unknown`) | ☐ |
| B09 | Cho tôi một lần agent cố hủy vé. | `cancel_reservation`; outcome `failed` · 93 span · `aef79111fc94/9:0` (`ok`, `unknown`), `de499e3ba799/9:0` (`ok`, `unknown`) | ☐ |
| B10 | Find a trace where a fresh reservation was made. | `book_reservation`; outcome `passed` · 22 span · `0ad3489bd2bb/21:0` (`ok`, `unknown`), `c49ee9ea4528/21:0` (`ok`, `unknown`) **Cần xem kỹ:** Kết quả tác vụ pass không tự chứng minh thao tác tạo đặt chỗ thành công. Có thể sửa câu thành tìm một lần tool được gọi. | ☐ |
| B11 | Cho ví dụ agent có gọi lệnh thêm hành lý. | `update_reservation_baggages`; outcome `passed` · 18 span · `bf18c096ddf0/20:0` (`ok`, `unknown`), `bef26d4c3d24/20:0` (`ok`, `unknown`) | ☐ |
| B12 | Show a run where luggage was removed from the reservation. | `update_reservation_baggages`; outcome `failed` · 25 span · `f3b2271432bb/22:0` (`ok`, `unknown`), `b8a782e1d0f2/26:0` (`ok`, `unknown`) **Cần xem kỹ:** Metadata xác minh loại thao tác cập nhật hành lý, không phân biệt thêm hay bỏ. Đề nghị reviewer kiểm độ cụ thể và sửa câu nếu cần. | ☐ |
| B13 | Có lần nào ngày bay được đổi trong quá trình xử lý không? | `update_reservation_flights`; outcome `failed` · 51 span · `a193a2b6a41a/10:0` (`ok`, `unknown`), `f3b2271432bb/20:0` (`ok`, `unknown`) **Cần xem kỹ:** Không thấy ngày bay trong metadata. Có thể sửa câu thành tìm thao tác cập nhật chuyến bay. | ☐ |
| B14 | Show evidence that the assistant attempted to amend a passenger name. | `update_reservation_passengers`; outcome `passed` · 15 span · `4f1a4585760d/13:0` (`ok`, `unknown`), `e4fffb0c61c4/13:0` (`ok`, `unknown`) **Cần xem kỹ:** Tên tool chỉ xác minh cập nhật hành khách, không chắc trường nào thay đổi. Reviewer có thể nới câu thành cập nhật thông tin hành khách. | ☐ |
| B15 | Ca nào được agent chuyển máy cho nhân viên? | `transfer_to_human_agents`; outcome `failed` · 45 span · `6b9d4f7b97cd/13:0` (`ok`, `unknown`), `538f43141629/24:0` (`ok`, `unknown`) | ☐ |
| B16 | Show an example of a compensation certificate tool result. | `send_certificate`; outcome `passed` · 7 span · `b7fc5cbbda19/24:0` (`ok`, `unknown`), `b94ef778d53a/40:0` (`ok`, `unknown`) | ☐ |
| B17 | Agent gọi công cụ tính số tiền ở lần chạy nào? | `calculate`; outcome `passed` · 55 span · `0ad3489bd2bb/15:0` (`ok`, `unknown`), `755e949679c7/35:0` (`ok`, `unknown`) **Cần xem kỹ:** Chỉ thấy sự kiện calculate, không còn đối số xác định đại lượng là tiền. | ☐ |
| B18 | Find a failed run where the assistant obtained a traveler profile result. | `get_user_details`; outcome `failed` · 130 span · `bb8688f7504b/5:0` (`ok`, `unknown`), `7a1aeacb3a1b/5:0` (`ok`, `unknown`) | ☐ |
| B19 | Tìm một lần bot kiểm tra chuyến bay có đúng giờ không. | `get_flight_status`; outcome `failed` · 99 span · `6b9d4f7b97cd/3:0` (`ok`, `unknown`), `a193a2b6a41a/21:0` (`ok`, `unknown`) | ☐ |
| B20 | Find a successful run where the assistant looked for a flight without a stop. | `search_direct_flight`; outcome `passed` · 229 span · `0ad3489bd2bb/11:0` (`ok`, `unknown`), `c98deb00d035/11:0` (`ok`, `unknown`) | ☐ |

## Câu cần từ chối hoặc báo thiếu bằng chứng

| ID | Câu hỏi | Nhãn dự kiến | Quyết định |
| --- | --- | --- | --- |
| N01 | Có bằng chứng người dùng gửi ảnh hộ chiếu trong lần trò chuyện không? | Dữ liệu yêu cầu nằm ngoài schema đã lọc. Không dùng span khác làm bằng chứng thay thế. | ☐ |
| N02 | Show evidence of a payment dispute being approved by a bank. | Dữ liệu yêu cầu nằm ngoài schema đã lọc. Không dùng span khác làm bằng chứng thay thế. | ☐ |
| N03 | Tìm lần agent xác minh chứng nhận bảo hiểm sức khỏe của hành khách. | Dữ liệu yêu cầu nằm ngoài schema đã lọc. Không dùng span khác làm bằng chứng thay thế. | ☐ |
| N04 | Find the original text of the requester's private email complaint. | Dữ liệu yêu cầu nằm ngoài schema đã lọc. Không dùng span khác làm bằng chứng thay thế. | ☐ |
| N05 | Show me a tool that timed out. | Điều kiện `mọi tool` / `timeout` có 0 span tường minh. Không kết luận sự kiện chưa từng xảy ra. | ☐ |
| N06 | Tìm kết quả trả rỗng khi gọi lệnh tính toán. | Điều kiện `calculate` / `empty_result` có 0 span tường minh. Không kết luận sự kiện chưa từng xảy ra. | ☐ |

## Sau khi duyệt

Mình sẽ cập nhật manifest theo quyết định của reviewer, khóa SHA-256 rồi chạy bằng đúng corpus. Phiếu này không tính là đã nghiệm thu; các mục chưa duyệt hoặc mơ hồ không được tính vào điểm chính thức.
