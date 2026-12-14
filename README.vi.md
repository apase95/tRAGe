# tRAGe

[English](README.md) · **Tiếng Việt**

## Introduction

**tRAGe** giúp lập trình viên và QA điều tra các lần chạy của AI agent mà không cần đọc từng dòng trace. Bạn có thể tìm bước gọi tool bị lỗi, so sánh các lần chạy giữa hai phiên bản agent hoặc đếm số lần thất bại. Kết quả dẫn về `trace_id` và `span_id` để bạn kiểm tra bằng chứng gốc.

Dự án hiện hỗ trợ một dự án dùng trace τ²-Bench Airline. SQL và tìm kiếm từ khóa là mặc định. Tìm kiếm vector và giải thích bằng LLM chỉ chạy khi được yêu cầu. Chưa xác nhận khả năng phân quyền nhiều dự án, chịu tải production hay chất lượng nội dung do LLM sinh ra.

## Key features

| Bạn muốn làm gì? | Dùng gì? |
| --- | --- |
| Tra cứu hoặc so sánh lần chạy | Tra theo `trace_id` hoặc so sánh các lần chạy cùng tác vụ giữa hai phiên bản agent. Phân trang nếu cần xem thêm span. |
| Tìm bằng chứng tương tự | Tìm theo tên tool được hỗ trợ và các tín hiệu như kết quả rỗng, lỗi hoặc retry. Nếu không nhận diện được ý định tìm kiếm, API trả `insufficient_evidence` thay vì tự chuyển sang vector. |
| Đếm lỗi hoặc kiểm tra toàn bộ span khớp bộ lọc | Dùng SQL cho các câu đếm được hỗ trợ và danh sách có bộ lọc. Duyệt theo `page.next_offset` đến khi nhận `null` để lấy đủ kết quả nếu dữ liệu không đổi. |
| Hỏi tiếp về lần chạy đang xem | Dùng lại `session_id` để giữ lần chạy đã chọn trong 30 phút mà không lưu lịch sử chat trong phiên. |
| Tìm bằng vector hoặc yêu cầu giải thích | Dùng `retrieval: "vector"` để tìm qua pgvector hoặc `explain: true` để gọi LLM. ID trích dẫn hợp lệ không chứng minh kết luận có căn cứ. |

## Architecture

<p align="center">
  <img src="public/trage-architecture.svg" width="480" alt="Luồng lập chỉ mục và truy vấn của tRAGe dùng chung PostgreSQL và pgvector">
</p>

| Giai đoạn | Cách hoạt động |
| --- | --- |
| [Indexing](docs/vi/Trace-RAG-IndexingPhase.vi.md) | Adapter τ²-Bench chỉ giữ metadata được phép, bỏ hội thoại, đối số và kết quả tool thô. Các lần chạy đã kết thúc được chia thành chunk; Google tạo embedding cho nội dung đã lọc khi chưa có trong cache. PostgreSQL và pgvector lưu bằng chứng và vector. |
| [Query](docs/vi/Trace-RAG-QueryPhase.vi.md) | FastAPI xác thực request; LangGraph định tuyến sang SQL hoặc tìm kiếm bằng chứng. SQL và tìm theo từ khóa mặc định không gọi model. Tìm bằng vector gọi Google để tạo embedding cho câu hỏi; nhánh giải thích tùy chọn gửi bằng chứng đã lọc tới model chat qua OpenRouter. |

Xem [thiết kế hệ thống](docs/vi/Trace-RAG-Architecture.vi.md) để biết vai trò từng thành phần và luồng dữ liệu.

## Benchmark

Kết quả trên **400 lần chạy Airline, 11.920 span và 5.528 chunk**.

| Chỉ số | Kết quả | p95 |
| --- | --- | ---: |
| Từ khóa · Hit@5 | **20/20** câu tìm được ít nhất một span đã gán nhãn trong 5 kết quả đầu | 141 ms |
| Vector · Hit@5 | **18/20** câu tìm được ít nhất một span đã gán nhãn trong 5 kết quả đầu | 1,32 giây |
| Đếm SQL | **5/5** câu trả đúng số đếm | 11 ms |
| Từ chối trên bộ câu đã rà soát | **6/6** câu được báo thiếu bằng chứng đúng | 16 ms |
| Kiểm tra toàn bộ kết quả | **6/6** bộ lọc khớp tập tham chiếu; ca lớn nhất lấy đủ **890/890** span | — |

- Cả **76 request** trong nhóm truy vấn nhanh đều hoàn thành mà không có lỗi HTTP
- Cả 10 câu giải thích có ID trích dẫn hợp lệ, p95 **10,96 giây**
- Bộ câu đã rà soát được chạy lại sau khi sửa lỗi, nên đây là kết quả hồi quy, không phải đánh giá mù mới.

Xem [báo cáo đầy đủ](benchmark/FULL-BASELINE-c205a98.vi.md) và [số liệu từng ca](benchmark/baselines/c205a98.json).

## Install

Cần Python 3.12, [`uv`](https://docs.astral.sh/uv/) và Docker Compose.

```sh
git clone https://github.com/apase95/tRAGe.git
cd tRAGe
uv sync --locked --python 3.12
docker compose up -d --wait db
uv run --locked python -m trage.indexing migrate
```

## Chạy thử

**1. Nạp trace mẫu.**
- Tải [dữ liệu τ²-Bench Airline](data/tau2-airline/README.md) và làm theo [lệnh lập chỉ mục mẫu](docs/vi/Trace-RAG-IndexingPhase.vi.md)
- Cài extra `providers` rồi export `GOOGLE_API_KEY` trong terminal chạy lệnh nạp để tạo embedding thật

**2. Khởi động API.**

```sh
export TRAGE_QUERY_TOKEN='replace-with-a-local-token'
uv run --locked uvicorn trage.api:app
```

**3. Liệt kê lỗi tool.**

```sh
curl -fsS http://127.0.0.1:8000/query \
  -H "Authorization: Bearer $TRAGE_QUERY_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"question":"List tool errors","listing":{"status":"error","limit":5}}'
```

Dùng `/healthz` để kiểm tra tiến trình API và `/readyz` để kiểm tra PostgreSQL và pgvector.

## Phát triển

```sh
uv run --locked pytest -q
TRAGE_TEST_DB=1 uv run --locked pytest -q

uv run --locked python -m benchmark.v1_suite \
  --manifest benchmark/v1-reviewed-intents.jsonl --audit --require-pass
```

## Contact

- [GitHub Issues](https://github.com/apase95/tRAGe/issues) — báo lỗi và đề xuất tính năng.
- Người duy trì: [@apase95](https://github.com/apase95).

## License

Mã nguồn dự án được phát hành theo [giấy phép MIT](LICENSE). Dữ liệu benchmark đến từ dự án bên ngoài; xem [ghi chú nguồn dữ liệu](data/tau2-airline/README.md) trước khi sử dụng hoặc phân phối lại.
