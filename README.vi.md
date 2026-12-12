# tRAGe

[English](README.md) · **Tiếng Việt**

**tRAGe là trợ lý điều tra trace của AI Agent bằng ngôn ngữ tự nhiên.** Nó giúp developer và QA đi từ triệu chứng đến đúng lần chạy và bước thực thi, thay vì đọc từng dòng log.

- **Điều tra:** “Run R42 thất bại ở bước nào dù mọi tool đều báo OK?”
- **Tìm tiền lệ:** “Run nào cũng tìm kiếm lặp sau khi tool trả rỗng?”
- **So sánh:** “Cùng tác vụ, phiên bản mới khác bản cũ ở đâu?”
- **Đếm chính xác:** “Tuần trước có bao nhiêu run timeout?” — dùng SQL, không dùng LLM.

**Trạng thái:** Thiết kế MVP. Chưa có bản chạy, hướng dẫn cài đặt hay kết quả benchmark công bố.

## Đọc tiếp

- [Sản phẩm và phạm vi MVP](docs/vi/Trace-RAG-Business.vi.md)
- [Kiến trúc, stack và hướng mở rộng](docs/vi/Trace-RAG-Architecture.vi.md)
- [Phase 1: Indexing](docs/vi/Trace-RAG-IndexingPhase.vi.md) · [Phase 2: Query](docs/vi/Trace-RAG-QueryPhase.vi.md)
- [Kế hoạch benchmark](docs/vi/Trace-RAG-Benchmark.vi.md) · [Kế hoạch triển khai](docs/vi/Trace-RAG-Planning.vi.md)
