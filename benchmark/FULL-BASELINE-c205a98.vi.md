# Baseline toàn hệ thống tRAGe — `c205a98`

**Kết luận:** Đạt các tiêu chí v1 cho một project nội bộ (SQL, keyword, từ chối và audit). Vector và chat đã có số đo thật để so sánh khi nâng cấp, không phải tiêu chí mở chặn v1. [Số liệu JSON theo nhóm và theo câu](baselines/c205a98.json).

## Cấu hình và phạm vi

- Code `c205a985365787731b80c25905840111be753257`, corpus τ²-Bench Airline đầy đủ: **400 run, 11.920 span, 5.528 chunk**, toàn bộ vector thật **3.072 chiều**. Manifest [26 câu đã rà](v1-reviewed-intents.jsonl), SHA-256 `6811830635626804ae1d6c1aae09697253dd06c769029963777e941e5f99fc6f`; thêm 30 ca lookup/compare/count/từ chối hồi quy.
- Uvicorn HTTP local và PostgreSQL/pgvector thật, schema cách ly; Fast path **5 worker**. Embedding `gemini-embedding-001`; giải thích `meta/muse-ember-1.1:free` qua OpenRouter **2 worker**, không fallback. Chỉ gửi chunk đã lọc hoặc câu benchmark; không gửi trace thô. Schema thử được dọn sau lượt đo.
- Bộ câu đã rà cũng được dùng để hồi quy sau khi sửa một số lỗi v1. Không coi kết quả là holdout mù mới. Audit và tải thực hiện tách khỏi phép đo quality/latency fast path.

## Fast path và chất lượng truy xuất

| Nhánh | Số câu | Kết quả | p50 | p95 |
| --- | ---: | --- | ---: | ---: |
| Keyword (mặc định) | 20 | Hit@5 **20/20**, MRR@5 **1,000**, Recall@5 **14,82%** | 21,14 ms | 140,85 ms |
| Vector với embedding thật qua HTTP | 20 | Hit@5 **18/20**, MRR@5 **0,802**, Recall@5 **12,62%** | 915,72 ms | 1.316,71 ms |
| Lookup | 10 | **10/10** đúng | 10,72 ms | 11,86 ms |
| So sánh | 5 | **5/5** đúng | 11,56 ms | 11,90 ms |
| Đếm SQL | 5 | **5/5** đúng | 9,03 ms | 10,83 ms |
| Từ chối đã rà | 6 | **6/6** đúng | 9,18 ms | 15,82 ms |
| Từ chối hồi quy | 10 | **10/10** đúng | 7,13 ms | 8,76 ms |

- **76 request, 0 lỗi HTTP**, không bật chat. Vector có 2 ca không thấy span nhãn (`B02`, `B19`) dù API trả `ok`. Embedding query p95 **1.272,34 ms**. Hit@5 đo ít nhất một bằng chứng hữu ích; span Recall@5 thấp khi có nhiều span đúng, không phải ngưỡng thay thế cho audit.
- **Audit 6/6** chính xác, 15 request trang, không thiếu, trùng hay sai ID. Ca rộng lấy **890/890 trong 9 trang**; xem trước 5×25 chỉ lấy **125/890** và báo còn trang. p95 theo trang cao nhất giữa các bộ lọc là **15,69 ms** (mẫu ít, không phải SLA).

## Ingest, cache và quota

- Prefill theo **478 văn bản chunk phân biệt** (loại trùng chéo run), **18 batch thành công**, giới hạn thử 84 văn bản/61 giây. Google prefill mất **311,08 giây**, gồm chờ quota; ghi PostgreSQL từ cache prefill mất **35,79 giây**. Tổng khoảng **5 phút 47 giây**. Đây là harness gom lô trước; không dùng thời gian này như số đo CLI ingest mặc định chạy theo từng run.
- Chạy lại 400 run trên cùng schema tạo **0 embedding mới** nhưng vẫn mất **79,17 giây**. Cache vector không bỏ qua các thao tác DB của run không đổi. Chưa phân tích nguyên nhân vì sao replay chậm hơn lượt ghi từ cache; nên đo SQL/lock/write trước khi tối ưu.
- Có **478 input embedding khi index + 20 query embedding**; keyword, SQL, audit và thử tải không gọi provider. Lượt thử dùng Free Tier của người dùng và model OpenRouter `:free`, **chi phí API kỳ vọng $0**, chưa đối chiếu hóa đơn, token hay số retry ở tầng provider. Đếm văn bản và số batch riêng; không coi chúng là cùng một đơn vị quota.

## Chat tùy chọn

- Chọn trước 10 câu tìm bằng chứng đầu tiên trong manifest (`B01–B10`) và 2 câu ngoài phạm vi (`N01–N02`). **10/10** câu có giải thích, tổng **52 claim**; 10 câu đều có citation ID hợp lệ. Hai ca ngoài phạm vi đều từ chối và **không gọi chat**. Chat p50 **7,93 giây**, p95 **10,96 giây**. OpenRouter báo quota còn 41 → 38; số đếm này không thay thế số lượt app gọi (10) hay số tiền thực tế.
- Chưa chấm độc lập xem trích dẫn có hỗ trợ từng claim hay không. Khung span lân cận có thể chứa tool khác cùng lúc; không suy ra hai span là một cặp call/result chỉ vì xuất hiện cạnh nhau. Giữ chat tùy chọn và không áp mục tiêu p95 của fast path cho chat.

## Thử tải tổng hợp riêng

Clone run/span/chunk vào cùng schema tạm. Chunk giả dùng vector giữ chỗ và **không chạy truy vấn vector** trong phase tải. Mỗi mốc 20 count, 20 keyword, 20 listing (có `include_total`), 5 worker, tất cả trả HTTP 200 `ok`.

| Chunk | Count p95 | Keyword p95 | Listing + total p95 |
| ---: | ---: | ---: | ---: |
| 10.000 | 16,11 ms | 24,33 ms | 29,21 ms |
| 100.000 | 27,97 ms | 38,73 ms | 97,09 ms |

Không đại diện cho tải production, vector ANN, nhiều project hoặc cập nhật corpus đồng thời. **45/45 test local** qua DB/E2E đạt trên code baseline.

## Ưu tiên nâng cấp từ số đo này

1. **Thông lượng ingest:** đưa batching các nội dung phân biệt vào workflow thật và đo lại bằng cùng 400 run; sau đó tối ưu no-op replay, vẫn giữ tính idempotent và atomic theo run.
2. **Giải thích đáng tin:** gán nhãn hỗ trợ từng claim, tách cặp call/result rõ hơn khi nguồn có ID, và kiểm tra model có trả lời đúng câu hỏi thay vì chỉ liệt kê metadata. Đo riêng generation, lỗi và chi phí.
3. **Chưa thay keyword mặc định:** trên bộ hiện tại keyword tốt hơn vector về Hit@5 và latency. Thử fallback/hybrid trên tập mới do người khác rà, có câu ngoài từ điển và corpus ngoài Airline trước khi đổi mặc định.
4. **Tải và chi phí:** đo riêng vector trên corpus lớn, phân rã thời gian `include_total`, và đối chiếu token/hóa đơn trước khi kết luận phí trên 1.000 query. ACL nhiều project chưa được nghiệm thu.
