# tRAGe v1 — kết quả nghiệm thu ban đầu

**Kết luận: chưa đạt nghiệm thu v1.** SQL đúng và đường mặc định nhanh trên corpus thử, nhưng tìm một bằng chứng mới đạt Hit@5 75% (mục tiêu 90%). Liệt kê còn phụ thuộc ngân sách trang: filter rộng không đạt recall 80% trong năm trang.

## Phạm vi và chuẩn chấm

- 400 run τ²-Bench Airline, 11.920 span, 5.528 chunk; chạy qua Uvicorn và PostgreSQL/pgvector bằng schema tạm. Keyword/SQL không đọc vector, nên trường vector được điền bằng giá trị thử nghiệm. **Không gọi Google và không benchmark vector thật trên 400 run.**
- 50 ca: 20 câu tìm bằng chứng, 10 lookup, 5 so sánh, 5 đếm và 10 từ chối. Hai mươi câu tìm bằng chứng là [bộ câu viết trước khi chạy](v1-intents.jsonl), không dùng template của pilot. Nhãn span được dựng từ metadata nguồn theo intent đã ghi. **Chưa có người thứ hai rà độc lập**; không dùng điểm pilot làm điểm v1. SHA-256 manifest: `d337c7cd67ed6ff110a0a8908c8515e1ecba26799f96666ce1b0194d181a785b`.
- Hit@5 yêu cầu ít nhất một span đúng trong 5 chunk; MRR@5 đo thứ hạng của chunk đầu tiên có span đúng. Recall@5 vẫn được báo để đối chiếu nhưng không thay cho Hit@5. Với list, đo recall trên tập span khớp bộ lọc và kiểm nhầm/trùng.

## Kết quả toàn corpus, chat tắt, 5 truy vấn đồng thời

| Nhóm | Kết quả | p95 | Gate |
| --- | --- | ---: | --- |
| Tìm nhanh bằng chứng | Hit@5 **15/20 (75%)**, MRR@5 **0,75**, Recall@5 **11,82%** | 91,74 ms | **Không đạt** Hit@5 ≥90% |
| Lookup | 10/10 đúng | 14,11 ms | Đạt |
| So sánh | 5/5 đúng ID/outcome | 20,15 ms | Đạt |
| Đếm | 5/5 đúng | 13,82 ms | Đạt 100% |
| Từ chối | 10/10 đúng trạng thái và lý do | 15,14 ms | Đạt trên các ca đã thử |

50 request, không có lỗi HTTP. Tất cả 15 ca tìm đúng có span đúng ở chunk đầu. Bốn câu tiếng Việt không tìm được span kỳ vọng, cùng với một câu tiếng Anh dùng `corrected passenger names`. Cần mở rộng quy tắc truy vấn song ngữ và biến thể động từ trên **tập phát triển riêng**, sau đó viết tập nghiệm thu mới; không sửa câu đã khóa để nâng điểm.

## Liệt kê: tối đa 5 trang × 25 span

| Bộ lọc | Tìm được / số nhãn | Trang | Kết quả |
| --- | ---: | ---: | --- |
| Lỗi tool | 28/28 | 2 | Đạt |
| Kết quả rỗng | 103/103 | 5 | Đạt |
| Lỗi hết ghế | 4/4 | 1 | Đạt |
| Retry sau kết quả rỗng | 6/6 | 1 | Đạt |
| Timeout | 0/0 | 1 | Trả rỗng đúng; không tính recall |
| Tất cả span của `search_direct_flight` | 125/890 (14,04%) | 5 | **Không đạt** trong ngân sách trang |

Không sai hoặc trùng span. Kiểm tra riêng truy vấn rộng với **100 span/trang và đi đến hết** trả đủ **890/890 trong 9 trang**, không trùng. Đây là kiểm chứng hợp đồng phân trang, không thay cho gate 5×25. Nên cho audit/export phân biệt rõ tổng phạm vi, ngân sách và còn trang; không âm thầm tăng ngưỡng khi chấm lại.

## Thử tải tổng hợp riêng

Clone run/span/chunk vào schema thử, không tải thêm dữ liệu thật. Mỗi mốc chạy 60 request (20 count, 20 keyword, 20 list) với 5 worker, tất cả HTTP 200 `ok`. Đây là workload hẹp, không có Google/API chat và không phải SLA production.

| Chunk | Count p95 | Keyword p95 | Listing p95 |
| ---: | ---: | ---: | ---: |
| 10.000 | 13,52 ms | 23,06 ms | 19,41 ms |
| 100.000 | 17,02 ms | 25,55 ms | 46,13 ms |

## Giải thích bằng LLM — tách khỏi nghiệm thu fast path

Chọn 10 ca đầu có span đúng ở lượt truy xuất. Dùng `meta/muse-ember-1.1:free` qua OpenRouter, không fallback, 2 worker. 9/10 trả **44 claim** với citation ID hợp lệ; 1/10 trả `degraded`. p95 **11,80 giây**. Rà sơ bộ một số claim cho thấy model chủ yếu diễn lại metadata. Chưa có chấm độc lập mức hỗ trợ cho cả 44 claim hay một bộ ca chat kiểm khả năng từ chối. Vì vậy **chưa nghiệm thu giải thích**. Fast path và thử tải gọi 0 provider; chat dự kiến chi phí API $0, chưa đối chiếu hóa đơn.

Các case và gate có thể chạy lại qua `uv run --locked python -m benchmark.v1_suite` khi API local có `TRAGE_QUERY_TOKEN` và chứa đúng corpus 400 run. Không chạy suite đối chiếu này trên DB đang ingest hoặc chứa dữ liệu khác.
