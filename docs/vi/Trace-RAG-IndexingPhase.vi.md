# Phase 1 — Indexing

[Trang chủ](../../README.vi.md) · [Kiến trúc](Trace-RAG-Architecture.vi.md) · [English](../en/Trace-RAG-IndexingPhase.md)

```mermaid
flowchart TD
    A([Trace JSONL đã lọc ở nguồn]) --> B[Kiểm schema và che secret]
    B --> C[Lưu run và span vào PostgreSQL]
    C --> D[Tạo chunk theo run và nhóm span]
    D --> E[LangChain tạo embedding theo batch]
    E --> F[(Lưu chunk và vector trong pgvector)]
    classDef focus fill:#f6e7e1,stroke:#bf4520,color:#2d3142
    class D focus
```

## Chạy mẫu τ²-Bench

```bash
uv sync --locked --extra providers
docker compose up -d --wait db
uv run --locked python -m trage.indexing migrate
sample=$(mktemp)
uv run --locked python -m trage.indexing adapt \
  data/tau2-airline/gpt-4.1.json --source gpt-4.1 --limit 1 > "$sample" &&
uv run --locked --extra providers python -m trage.indexing ingest "$sample"
rm -f "$sample"
```

- `adapt` chạy offline, chỉ xuất metadata được phép. Không giữ hội thoại, đối số tool, kết quả thô, đáp án benchmark hoặc tên tool ngoài allowlist. `ingest` gửi **văn bản chunk đã lọc** tới Google; cần `GOOGLE_API_KEY`, có thể đặt `GOOGLE_EMBEDDING_MODEL`.
- JSONL phải có header run trước các span. Để gửi span đến trễ, lặp lại header đúng của run rồi gửi các span bổ sung. Run chưa kết thúc được lưu nhưng không lập chỉ mục. Bản ghi lỗi làm lệnh trả mã lỗi; ingestion commit theo từng run, không rollback các run đã thành công trước đó.
- Chạy E2E offline với DB thật bằng `TRAGE_TEST_DB=1 uv run --locked pytest -q`. Embedding được thay bằng fixture trong suite; smoke test Google là bước riêng.

## Giới hạn của adapter hiện tại

- Mới hỗ trợ τ²-Bench Airline. Chunk dùng metadata; chỉ giữ dấu hiệu tool trả rỗng, mã timeout/lỗi trong allowlist và số retry khi đối số trùng khớp sau kết quả lỗi hoặc rỗng. Không suy diễn tín hiệu từ câu chữ tự do; không lưu đối số hay fingerprint. Chạy lại `migrate`, `adapt`, `ingest` để cập nhật dữ liệu đã index. Chưa có gold set độc lập.
- Đọc streaming theo run, nhưng vẫn giữ một run trong RAM. Chưa có checkpoint theo file, queue, retry/backoff do pipeline quản lý, xóa span theo snapshot hay quy trình chuyển index giữa các model. Vector giữ chung bảng; khi truy xuất phải lọc đúng embedding model.

## Đầu vào

- Thu JSONL từ wrapper quanh model/tool; mỗi dòng là một `run` hoặc `span`. Không thu suy luận nội bộ của model. Có thể thêm adapter Langfuse hoặc OpenTelemetry sau.
- **Run:** `trace_id`, `task_id`, phiên bản agent, timestamp, outcome và kết quả kiểm chứng. Ghi rõ `unknown` nếu chưa kiểm chứng.
- **Span:** `span_id`, parent, sequence, thời gian, tên model/tool, thời lượng, trạng thái, retry và input/output đã lọc.

```jsonl
{"schema_version":1,"type":"run","trace_id":"r42","task_id":"t17","agent_version":"v2","outcome":"failed","verification":{"status":"verified","reason":"Thiếu dẫn nguồn"}}
{"schema_version":1,"type":"span","trace_id":"r42","span_id":"s03","sequence":3,"kind":"tool","name":"search_docs","duration_ms":183,"status":"ok","output_summary":"0 kết quả"}
```

## Tạo và lưu index

- Đọc từng dòng; chuẩn hóa timestamp sang UTC và validate schema, ID, enum, kích thước. Che secret/PII trước khi lưu hoặc gọi provider. Cách ly bản ghi sai bằng ID và lý do; không log payload thô.
- Chỉ index run đã kết thúc. Tạo một `run_summary` theo template, thêm `span_group` cho lỗi, timeout, retry, kết quả rỗng hoặc bước quyết định. Thử 250–500 token/chunk, ưu tiên ranh giới span; đánh dấu output đã cắt.
- Embed nội dung mô tả tác vụ, tool và triệu chứng. Giữ ID, thời gian và phiên bản ở metadata. Lưu `chunk_id`, `trace_id`, danh sách span, hash văn bản, model và phiên bản chunker cùng vector.
- Dùng ID ổn định và hash để chỉ embed chunk mới hoặc đổi nội dung. Cập nhật metadata dù text giữ nguyên; thay tập chunk của một run trong một transaction và xóa chunk cũ.

## Khi batch quá lớn

- Đọc streaming, checkpoint theo batch/cursor, commit theo nhóm nhỏ, retry có backoff. Span đến muộn chỉ làm mới run liên quan. Đo backlog và độ trễ lên index.
- Gộp log lặp và retry; không embed heartbeat hoặc payload nhị phân. Giữ lỗi hiếm và mẫu thành công đối chứng. Không sampling dữ liệu dùng để đếm chính xác. Áp dụng retention và xóa cả chunk dẫn xuất.
- Đổi embedding model thì tạo index song song và kiểm tra trước khi chuyển; không trộn vector từ hai model.
