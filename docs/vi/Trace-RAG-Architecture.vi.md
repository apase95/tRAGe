# Kiến trúc và stack

[Trang chủ](../../README.vi.md) · [English](../en/Trace-RAG-Architecture.md)

## Kiến trúc MVP

- **[Indexing](Trace-RAG-IndexingPhase.vi.md):** Python batch đọc JSONL, kiểm tra bằng Pydantic, tạo chunk và ghi vector. Không cần LangGraph ở phase này.
- **[Query](Trace-RAG-QueryPhase.vi.md):** FastAPI nhận câu hỏi; LangGraph định tuyến theo rule đến SQL hoặc tìm kiếm vector. Không dùng agent loop.
- **Model:** LangChain gọi Google cho embedding và OpenRouter cho câu trả lời có cấu trúc. Kiểm tra quyền truy cập, số chiều vector, structured output, giá và chính sách dữ liệu trước khi chốt model ID. Dùng model nội bộ nếu không được gửi trace ra ngoài.
- **Storage:** PostgreSQL và `pgvector`, truy cập bằng `psycopg`. Bảng `runs`, `spans`, `chunks`, `ingest_batches` và `sessions`. JSONB cho payload đã lọc; cột riêng và B-tree cho trường hay lọc. Bắt đầu bằng cosine exact search; Docker Compose cho môi trường phát triển.
- **Ngữ cảnh phiên:** PostgreSQL giữ `trace_id`, phiên bản và filter theo user/project/session, có TTL. Không giữ lịch sử chat, tool output hay checkpoint workflow.

## Nâng cấp khi có số đo

- **Bỏ sót mã lỗi hoặc tên tool:** thử full-text + vector, gộp hạng RRF; chỉ thêm reranker nếu tăng chất lượng đủ bù chi phí và độ trễ.
- **Truy vấn chậm khi corpus tăng:** thử HNSW và đo lại recall với bộ lọc metadata trước khi chuyển.
- **Thiếu ngữ cảnh giữa các bước:** mở rộng từ run sang span cha/con và các bước lân cận, có giới hạn token.
- **Rule bỏ sót câu nhiều ý:** thêm nhánh hỏi lại hoặc classifier chọn action từ allowlist. Chỉ thêm checkpoint khi cần tạm dừng và tiếp tục workflow.
- **Index cập nhật chậm:** tách worker và queue có backpressure; thêm dead-letter và replay idempotent. Giữ PostgreSQL là nguồn sự thật.
- **Trace thiếu hoặc có dữ liệu không tin cậy:** đánh dấu độ đầy đủ, kiểm quyền ở DB, audit truy cập và kiểm thử prompt injection. Không suy diễn quan hệ nhân quả từ thứ tự sự kiện.

Thứ tự làm: ghi trace và kết quả kiểm chứng → SQL và bằng chứng → tìm kiếm semantic → [benchmark](Trace-RAG-Benchmark.vi.md) → chọn một nâng cấp.
