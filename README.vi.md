# tRAGe

[English](README.md) · **Tiếng Việt**

**tRAGe là trợ lý điều tra trace của AI Agent bằng ngôn ngữ tự nhiên.** Nó giúp developer và QA đi từ triệu chứng đến đúng lần chạy và bước thực thi, thay vì đọc từng dòng log.

- **Điều tra:** “Run R42 thất bại ở bước nào dù mọi tool đều báo OK?”
- **Tìm tiền lệ:** “Run nào cũng tìm kiếm lặp sau khi tool trả rỗng?”
- **So sánh:** “Cùng tác vụ, phiên bản mới khác bản cũ ở đâu?”
- **Đếm chính xác:** “Có bao nhiêu lần chạy thất bại?” — dùng SQL, không dùng LLM. Chưa hỗ trợ đếm timeout hoặc lọc theo khoảng thời gian tùy ý.

**Trạng thái:** [Đã nghiệm thu MVP v1 nội bộ](benchmark/MVP-V1-SIGNOFF.vi.md) cho một project Airline. [Baseline](benchmark/FULL-BASELINE-c205a98.vi.md) ghi lại số đo SQL, keyword, từ chối và audit đến hết trang. Kết quả không chứng nhận chat, vector, phân quyền nhiều project hay tải production.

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
- Xem [lượt nghiệm thu đã rà](benchmark/V1-REVIEWED-ACCEPTANCE.vi.md) và [kiểm tra hồi quy](benchmark/V1-DIAGNOSTIC-RECHECK.vi.md). Khi API đã nạp đúng 400 run, chạy `uv run --locked python -m benchmark.v1_suite --manifest benchmark/v1-reviewed-intents.jsonl --audit --require-pass` để kiểm các ngưỡng không gọi model. Kết quả xem trước và audit đến hết được báo riêng.

## Đọc tiếp

- [Sản phẩm và phạm vi MVP](docs/vi/Trace-RAG-Business.vi.md)
- [Kiến trúc, stack và hướng mở rộng](docs/vi/Trace-RAG-Architecture.vi.md)
- [Phase 1: Indexing](docs/vi/Trace-RAG-IndexingPhase.vi.md) · [Phase 2: Query](docs/vi/Trace-RAG-QueryPhase.vi.md)
- [Kế hoạch benchmark](docs/vi/Trace-RAG-Benchmark.vi.md) · [Kế hoạch triển khai](docs/vi/Trace-RAG-Planning.vi.md)
