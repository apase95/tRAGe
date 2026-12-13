# v1 — kiểm tra lại N06, B04 và B16

**Ba ca hồi quy đã qua.** Giữ nguyên manifest đã duyệt (`6811830635626804ae1d6c1aae09697253dd06c769029963777e941e5f99fc6f`). Ba cách diễn đạt từng trượt nằm trong [tập phát triển](v1-diagnostic-dev.jsonl); số sau khi sửa trên bộ đã duyệt là số **hồi quy**, không phải số đo mù mới.

- N06: “kết quả trả rỗng” được giữ như điều kiện `empty_result` cùng với tool `calculate`. Vì nguồn không có span `calculate` rỗng, API trả `insufficient_evidence / no_matching_evidence`, không nới filter sang kết quả thường.
- B04/B16: thêm alias hẹp nhận diện trạng thái hoạt động của chuyến bay và thao tác cấp chứng nhận. Các alias chỉ trỏ tool, không suy diễn trạng thái chuyến bay hay nội dung chứng nhận.

## Kiểm tra qua HTTP trên 400 run

Dùng đúng 11.920 span / 5.528 chunk, Uvicorn và PostgreSQL/pgvector thật, 5 worker cho truy vấn nhanh. Điền vector giữ chỗ; không chạy vector search, Google hay OpenRouter. Mỗi lượt gồm 30 ca hồi quy cấu trúc ngoài các câu semantic và từ chối bên dưới.

| Tập | Tìm thấy span đúng (Hit@5) | Từ chối đúng và không trả span | p95 cao nhất giữa các nhóm |
| --- | ---: | ---: | ---: |
| Bộ đã duyệt, chạy lại sau sửa | 18/20 → **20/20** | 5/6 → **6/6** | 64,67 ms |
| [12 câu mới](v1-diagnostic-recheck.jsonl), khóa trước khi đo | **8/8** | **4/4** | 26,94 ms |

Không lỗi HTTP; đếm SQL đúng 5/5 ở cả hai lượt. MRR@5 bằng 1,00 cho hai nhóm tìm nhanh. Bộ mới kiểm đúng nhóm biến thể vừa sửa, chưa được rà độc lập và không đủ để suy rộng sang mọi câu hỏi Airline.

**Audit vẫn đạt 6/6 bộ lọc:** 890/890 span của truy vấn rộng sau 9 trang, không thiếu, trùng hay sai. Xem trước 5×25 vẫn trả 125/890 và báo còn trang; không đổi ngân sách xem trước hay cách tính gate.

**Kiểm tra trước khi push:** CLI với `--audit --require-pass` chạy lại thành công trên manifest đã rà và đủ 400 run, p95 cao nhất **66,72 ms** ở 5 truy vấn đồng thời. Runner báo preview riêng, không đưa giới hạn 5×25 vào gate audit. Suite local: **45/45 test đạt**.

SHA-256 bộ câu mới: `88899f5a4a81e17665f39c26c7c666fbad11708072713640fc1c42d3605036a6`.

```bash
uv run --locked python -m benchmark.v1_suite \
  --manifest benchmark/v1-diagnostic-recheck.jsonl --audit
```

Chạy với API local đã nạp đúng 400 run và có `TRAGE_QUERY_TOKEN`. Không dùng phép thử này để tuyên bố chat, vector hay corpus ngoài Airline đã được nghiệm thu.
