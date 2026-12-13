# Nghiệm thu tRAGe MVP v1 nội bộ

**Đã chấp thuận phạm vi bàn giao:** một nhóm, một project, trace τ²-Bench Airline; dùng SQL và keyword có dẫn chứng, từ chối khi thiếu bằng chứng, audit có phân trang. Bản này là mốc so sánh để nâng cấp, không phải tuyên bố sẵn sàng cho production nhiều project.

- **Mốc Git dự kiến bàn giao:** `mvp-v1-baseline`. Phép đo đầy đủ dùng phiên bản runtime `c205a985365787731b80c25905840111be753257`; xem [báo cáo](FULL-BASELINE-c205a98.vi.md) và [số đo JSON](baselines/c205a98.json).
- **Corpus:** 400 run, 11.920 span, 5.528 chunk; [manifest đã rà](v1-reviewed-intents.jsonl), checksum `6811830635626804ae1d6c1aae09697253dd06c769029963777e941e5f99fc6f`. Bộ đã rà được dùng lại để kiểm hồi quy sau khi sửa; không coi đây là holdout mù mới.
- **Gate v1:** keyword Hit@5 20/20 sau hồi quy; từ chối 6/6; SQL 5/5; audit 6/6 đúng đủ span, không trùng; p95 keyword khoảng 141 ms ở 5 worker. Xem trước có thể trả một phần và chỉ rõ còn trang. Chat và vector không chặn nghiệm thu nội bộ.
- **Ngoài phạm vi:** ACL nhiều project, chất lượng từng claim của chat, SLA production, phí hóa đơn và tổng quát hóa ngoài Airline. Theo dõi dưới dạng công việc nâng cấp, không diễn giải việc đóng milestone v1 là đã nghiệm thu các mục này.

Kiểm lại trên bản bàn giao (API local đã nạp đúng corpus và đặt `TRAGE_QUERY_TOKEN`):

```bash
uv run --locked python -m benchmark.v1_suite \
  --manifest benchmark/v1-reviewed-intents.jsonl --audit --require-pass
```

Đường chuẩn trên không gọi model. Đợt baseline đầy đủ đo Google và OpenRouter riêng, bằng input đã lọc. Ưu tiên vòng nâng cấp sau: đo và giảm chi phí đọc/ghi khi replay run không đổi; sau đó đo độ hỗ trợ của từng claim và chất lượng truy xuất trên câu hỏi chưa dùng để chỉnh rule.
