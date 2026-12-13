# Nghiệm thu v1 — bộ câu đã rà

**Chưa đóng nghiệm thu:** tìm bằng chứng, SQL, độ trễ và audit đạt; từ chối trên bộ người dùng duyệt còn 1 ca sai.

## Bộ đã khóa

- [Manifest duyệt](v1-reviewed-intents.jsonl): 20 câu tìm bằng chứng, 6 ca từ chối. Áp dụng 13 sửa đổi người dùng đã duyệt, gồm chỉnh outcome ở B01/B05 và diễn đạt theo sự kiện tool thay vì suy diễn từ đối số hoặc payload. SHA-256: `6811830635626804ae1d6c1aae09697253dd06c769029963777e941e5f99fc6f`.
- Đối chiếu trên 400 run τ²-Bench Airline, 11.920 span, 5.528 chunk; FastAPI và PostgreSQL/pgvector qua HTTP thật. Vector giả chỉ điền cột bắt buộc; keyword/SQL không đọc vector. Không chạy Google, OpenRouter hay vector thật trong lượt này. 30 kiểm thử hồi quy SQL/lookup/compare/abstention chạy riêng với 26 ca đã duyệt, tổng cộng 56 request ở 5 worker.

| Tiêu chí | Kết quả | Trạng thái |
| --- | --- | --- |
| Tìm nhanh, Hit@5 ≥ 90% | **18/20 (90%)**, MRR@5 **0,90**; span Recall@5 **10,48%** chỉ để đối chiếu | Đạt đúng ngưỡng |
| Từ chối đã duyệt, không trả bằng chứng sai | **5/6** | Chưa đạt |
| Đếm SQL, khớp 100% | **5/5**; lookup, compare và ca từ chối hồi quy đều đạt | Đạt |
| Fast path, p95 ≤5 giây | p95 cao nhất **72,03 ms** giữa các nhóm; không lỗi HTTP | Đạt trên cấu hình thử |
| Audit, không thiếu/trùng/sai span | **6/6** bộ lọc khớp tập nhãn đến hết trang | Đạt trên corpus cố định |

**Ca lỗi:** B04 (`flight's operational status`) và B16 (`certificate-issuing`) chưa nhận diện được tên tool từ câu chữ. N06 nhận diện `calculate` nhưng bỏ sót tín hiệu trong cụm **“kết quả trả rỗng”**. Điều kiện tìm kiếm vì thế bị nới từ “tool tính toán trả rỗng” thành “tool tính toán”. Metadata nguồn có **0 span calculate rỗng**. Giữ nguyên câu và nhãn, không sửa sau khi xem số đo; dùng các lỗi để tạo tập phát triển rồi xác nhận lại trên bộ câu mới.

**Xem trước không phải audit:** lọc tất cả span `search_direct_flight` trả 125/890 sau 5×25, có trang tiếp theo. Audit duyệt đủ 890/890 trong 9 trang (100 span/trang), không trùng hay sai. Runner dừng tối đa 20 trang và chỉ báo `complete_and_exact` nếu đã hết trang, khớp IDs và không trùng. Chỉ thị `list_recall_ge_80_percent_per_nonempty_case` trong JSON là số đo xem trước cũ, không phải gate audit đã duyệt.

```bash
uv run --locked python -m benchmark.v1_suite \
  --manifest benchmark/v1-reviewed-intents.jsonl --audit
```

Chạy lệnh khi API local chứa đúng 400 run và đã cấu hình `TRAGE_QUERY_TOKEN`. Không áp các điểm trên cho chat, vector hoặc dữ liệu ngoài Airline.
