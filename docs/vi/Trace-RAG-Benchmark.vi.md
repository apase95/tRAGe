# Kế hoạch benchmark

[Trang chủ](../../README.vi.md) · [English](../en/Trace-RAG-Benchmark.md)

- **Dữ liệu:** 100–300 trace, 40–60 câu có đáp án và nhãn run/span hoặc điều kiện từ chối. Có ca thành công, kết quả rỗng, timeout, retry và thiếu kiểm chứng. Chia dev/test theo họ tác vụ hoặc họ lỗi; không index đáp án.
- **So sánh:** Chạy baseline từ khóa/SQL và vector có filter trên cùng tập. Thêm hybrid khi triển khai. Báo riêng lookup, semantic, so sánh và ca thiếu bằng chứng.
- **Retrieval và correctness:** `Recall@5` ở cấp span, MRR nếu cần; tỷ lệ đáp án đúng, citation thực sự hỗ trợ kết luận, từ chối đúng và từ chối nhầm. Kiểm câu đếm bằng đáp án tính độc lập.
- **Độ trễ và tải:** p50/p95 end-to-end, thời gian từng bước, tỷ lệ lỗi, ingest throughput và độ trễ lên index. Ghi concurrency, kích thước corpus và trạng thái bộ nhớ đệm; thử 10k và 100k chunk riêng với đánh giá chất lượng.
- **Chi phí:** Ghi token input/output, embedding và số lần gọi model. Báo chi phí/1.000 query và phí indexing theo batch, tách chi phí hạ tầng; ghi ngày lấy giá.
- **Ca bắt buộc:** Câu nối tiếp; phiên hết hạn; quyền bị thu hồi; secret giả và prompt injection trong trace; câu đếm không gọi model; ID trích dẫn không hợp lệ.

**Mục tiêu thử, chưa phải kết quả:** `Recall@5 ≥ 0,80` cho nhóm semantic; p95 `≤ 5 giây` ở 5 truy vấn đồng thời trên cấu hình ghi rõ; không lộ dữ liệu ngoài quyền. Lưu kết quả kèm commit, tập test, model, prompt và cấu hình chạy.
