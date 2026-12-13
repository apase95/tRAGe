# tRAGe v1 — keyword có bằng chứng, không khớp từ chung

**Đạt ngưỡng kỹ thuật Hit@5 ≥ 90% trên bộ thử mới (19/20), chưa nghiệm thu v1 chính thức.** Keyword chỉ truy xuất khi nhận diện được một tool hoặc một tín hiệu chẩn đoán có cấu trúc. Với câu chỉ khớp metadata chung, trả `insufficient_evidence` / `unsupported_keyword_intent`, không tự gọi vector hay chat.

## Phương pháp

- A/B trên cùng 400 run, 11.920 span và 5.528 chunk; FastAPI HTTP + PostgreSQL thật, 5 worker. Nhánh đối chứng là keyword song ngữ trước khi đổi, còn dùng OR fallback cho từ chung. Model, vector và schema không đổi; không gọi provider. Vector giả chỉ điền cột bắt buộc khi index thử, không tham gia keyword.
- [Tập phát triển](v1-keyword-dev.jsonl) chứa hồi quy từ các ca đã xem (câu bị động, đảo thứ tự, biến thể động từ). [20 câu mới](v1-grounding-recheck.jsonl) và [8 câu không có intent được hỗ trợ](v1-keyword-unknown.jsonl) khóa trước khi chạy A/B. Nhãn dựa trên metadata nguồn; chưa được người thứ hai rà độc lập. Corpus không đổi, bộ mới kiểm khái quát câu chữ, không kiểm tổng quát hóa sang dataset khác.
- Giữ nhánh vector, prompt và ngân sách phân trang như cũ. So các câu chẩn đoán trên bộ mới, các bộ đã xem chỉ dùng kiểm hồi quy.

| Tập / chỉ số | Trước | Sau | p95 bản sau |
| --- | ---: | ---: | ---: |
| 20 câu mới — Hit@5 | 10/20 (50%) | **19/20 (95%)** | 63,77 ms |
| 20 câu mới — MRR@5 / span Recall@5 | 0,50 / 10,59% | **0,95 / 18,82%** | — |
| 8 câu ngoài phạm vi — từ chối đúng | 4/8 | **8/8** | — |
| Replay bộ song ngữ trước — Hit@5 | 14/20 | **20/20** | 66,37 ms |
| Replay v1 gốc — Hit@5 | 20/20 | **20/20** | 65,83 ms |

- Còn một ca trượt ở bộ mới: cách diễn đạt bị động về việc lịch trình bị đổi. Không sửa alias theo câu này sau khi xem kết quả. Recall@5 thấp hơn Hit@5 vì nhiều câu có nhiều span đúng; truy vấn tìm nhanh chỉ cần ít nhất một span.
- 30 ca SQL/lookup/compare/abstention chung đạt trên từng lần replay, không có lỗi HTTP. Không tính ba lần replay là 90 câu độc lập. Kiểm lại audit: 890/890 span qua 9 trang, không trùng. Gate cố định 5×25 đối với truy vấn rộng vẫn chưa đạt.
- Không mở vector fallback để vượt gate. Ưu tiên một người rà độc lập và đo thêm từ chối nhầm trên câu ngoài từ điển trước khi đóng ticket #3/#4.

Tái lập trên API local chứa đúng corpus:

```bash
uv run --locked python -m benchmark.v1_suite \
  --manifest benchmark/v1-grounding-recheck.jsonl \
  --unknown benchmark/v1-keyword-unknown.jsonl
```

SHA-256: bộ mới `0fc982391dcc5c844cdb26263a2dc60ea8a11e2cb5a296bfe352e650dbbf3ecc`; bộ ngoài phạm vi `3568f006622dcab9b8473c40f50bcb06e33e421bcc1d1e6fee9f71e09b454749`.
