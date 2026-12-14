# Kế hoạch triển khai tRAGe

[Trang chủ](../../README.vi.md) · [Kiến trúc](Trace-RAG-Architecture.vi.md) · [English](../en/Trace-RAG-Planning.md)

## Quyết định đã chốt

- **Môi trường local:** Docker Compose chạy PostgreSQL + pgvector; Python/FastAPI chạy trên máy bằng `uv`.
- **Model:** Dùng Google cho embedding và OpenRouter cho LLM trả lời qua LangChain. LangGraph định tuyến Query; Python batch xử lý Indexing. Cấu hình model qua biến môi trường; chọn model mà key thực tế truy cập được và kiểm thử structured output trước khi chốt.
- **Credentials:** Key đã được người dùng đặt trong `.env`. Khi triển khai, kiểm tra tên biến mà không in giá trị; dùng `GOOGLE_API_KEY` và `OPENROUTER_API_KEY` làm tên chuẩn trong ứng dụng. `.env.example` chỉ có placeholder, `.env` phải được Git bỏ qua. Không in key vào log hoặc báo lỗi.
- **Dữ liệu gửi ra ngoài:** Smoke test chỉ dùng fixture giả lập. Chưa gửi trace τ²-Bench cho nhà cung cấp trước khi kiểm tra allowlist, che secret/PII và quyền gửi dữ liệu.

## Mốc 1 — Nền local chạy được

- [ ] Tạo dự án `uv`, lock dependency và cấu hình mẫu; bật PostgreSQL + pgvector qua Compose.
- [ ] Khởi động FastAPI và thêm kiểm tra readiness cho kết nối DB và extension `vector`.
- [ ] Smoke test tạo vector thử và chạy truy vấn khoảng cách cosine. Test mặc định không gọi API model.
- [ ] Thêm smoke test provider chạy theo yêu cầu: Google embed một câu giả lập, OpenRouter trả một object theo schema. Báo provider/model và trạng thái, không ghi key hoặc request body.
- [ ] Chốt mốc khi API khởi động, kết nối DB, pgvector truy vấn được và smoke test local pass. Báo riêng kết quả kiểm tra hai provider; lỗi API không được che thành thành công.

## Các mốc tiếp theo

- **Mốc 2 — Indexing:** Đọc một mẫu nhỏ từ [τ²-Bench](../../data/tau2-airline/README.md), chuyển sang run/span JSONL, kiểm tra redaction và ingest idempotent. Chỉ mở rộng lên 400 trace sau khi mẫu đạt.
- **Mốc 3 — Query:** SQL cho lookup/đếm; pgvector cho tìm run tương tự; LangGraph điều phối, LangChain sinh câu trả lời có trích dẫn khi cần. Giữ ngữ cảnh phiên tối thiểu.
- **Mốc 4 — Đánh giá:** Gán nhãn span bằng chứng và chạy [benchmark](Trace-RAG-Benchmark.vi.md) cho correctness, retrieval, latency và cost.

Tài liệu này là kế hoạch, chưa xác nhận môi trường hoặc API key đã hoạt động.
