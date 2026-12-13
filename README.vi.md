# tRAGe

[English](README.md) · **Tiếng Việt**

**tRAGe là trợ lý điều tra trace của AI Agent bằng ngôn ngữ tự nhiên.** Nó giúp developer và QA đi từ triệu chứng đến đúng lần chạy và bước thực thi, thay vì đọc từng dòng log.

- **Điều tra:** “Run R42 thất bại ở bước nào dù mọi tool đều báo OK?”
- **Tìm tiền lệ:** “Run nào cũng tìm kiếm lặp sau khi tool trả rỗng?”
- **So sánh:** “Cùng tác vụ, phiên bản mới khác bản cũ ở đâu?”
- **Đếm chính xác:** “Tuần trước có bao nhiêu run timeout?” — dùng SQL, không dùng LLM.

**Trạng thái:** MVP local đã hỗ trợ index trace Airline, truy vấn có bằng chứng và benchmark pilot. Chưa nghiệm thu chất lượng truy xuất bằng bộ câu hỏi được rà độc lập.

## Chạy local

```bash
uv sync --locked --python 3.12
docker compose up -d --wait db
uv run --locked uvicorn trage.api:app
```

- `GET /healthz` kiểm tra API; `GET /readyz` kiểm tra PostgreSQL và pgvector. DB Compose nghe trên `127.0.0.1:55433`.
- `uv run --locked pytest -q` chạy không cần key. Thêm `TRAGE_TEST_DB=1` để chạy cả test pgvector local.
- Để smoke test provider, đặt key và model ID theo `.env.example` vào `.env`, rồi chạy `uv run --locked --extra providers python -m trage.smoke_providers`. Lệnh chỉ gửi dữ liệu giả. Decision test dùng OpenRouter Decisions (`noul`, `choice`, `score`). Đặt `OPENROUTER_SMOKE_MODEL` để chạy thêm test structured output cho model chat riêng.

## Thử trên một trace

- Theo hướng dẫn [Indexing](docs/vi/Trace-RAG-IndexingPhase.vi.md) để migrate, adapt và ingest một mẫu nhỏ. Bước ingest dùng embedding của Google.
- Theo hướng dẫn [Query](docs/vi/Trace-RAG-QueryPhase.vi.md) để đặt Bearer token và gọi `POST /query`. Mặc định tìm bằng chứng theo từ khóa; chỉ gọi LLM giải thích khi có yêu cầu.
- Xem [kết quả pilot](benchmark/PILOT-AIRLINE.md) và [so sánh A/B retrieval](benchmark/RETRIEVAL-AB.md). Khi API đã nạp corpus pilot, chạy `uv run --locked python -m trage.evaluate benchmark/pilot-airline-cases.jsonl --mode keyword --concurrency 5` để benchmark không gọi model bên ngoài.

## Đọc tiếp

- [Sản phẩm và phạm vi MVP](docs/vi/Trace-RAG-Business.vi.md)
- [Kiến trúc, stack và hướng mở rộng](docs/vi/Trace-RAG-Architecture.vi.md)
- [Phase 1: Indexing](docs/vi/Trace-RAG-IndexingPhase.vi.md) · [Phase 2: Query](docs/vi/Trace-RAG-QueryPhase.vi.md)
- [Kế hoạch benchmark](docs/vi/Trace-RAG-Benchmark.vi.md) · [Kế hoạch triển khai](docs/vi/Trace-RAG-Planning.vi.md)
