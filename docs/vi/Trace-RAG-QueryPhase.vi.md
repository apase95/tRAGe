# Phase 2 — Query

**MVP hiện tại:** `POST /query`, xác thực Bearer bằng `TRAGE_QUERY_TOKEN` cho một project. Chạy `uv run --locked python -m trage.indexing migrate` trước. Gửi JSON có `question`, tùy chọn `trace_id`, `session_id` (UUID), `outcome`, `retrieval` (`keyword`/`vector`). Session giữ run đã chọn trong 30 phút. Mặc định tìm từ khóa và trả bằng chứng, không gọi LLM. Để dùng vector, gửi `retrieval: "vector"`, cài `--extra providers` và cấu hình Google. Chỉ gọi model chat khi request có `explain: true` và đã đặt `OPENROUTER_QUERY_MODEL` (không dùng decision model). Nếu chat lỗi, trả bằng chứng với trạng thái `degraded`, không tạo kết luận.

Lookup và compare nhận `span_offset` (mặc định 0) và `span_limit` (mặc định 20, tối đa 100 cho mỗi run). Đọc `evidence_pages[].next_offset` để lấy trang sau; `null` nghĩa là hết span của run đó. Keyword lọc theo lỗi tool, mã lỗi, kết quả rỗng và retry khi nhận diện được điều kiện tường minh.

Để liệt kê đầy đủ theo bộ lọc, gửi `{"question":"Liệt kê lỗi tool","listing":{"status":"error","limit":25}}`, sau đó giữ nguyên filter và đặt `listing.offset` bằng `page.next_offset`. `null` nghĩa là hết trang. Thêm `listing.include_total: true` ở trang đầu để nhận `page.total_matches` và dự trù số trang; kể cả trang trống vẫn trả tổng số khớp. Nhánh này chỉ dùng SQL, kiểm giá trị thuộc allowlist và yêu cầu ít nhất một filter hoặc phạm vi trace/outcome. Không cập nhật corpus giữa các lượt nếu cần kết quả audit nhất quán.

Keyword chỉ truy xuất khi nhận diện được tool hoặc tín hiệu chẩn đoán từ câu hỏi. Nếu chỉ khớp các từ chung như `booking` hay `tool`, API trả `insufficient_evidence` với lý do `unsupported_keyword_intent`; không tự gọi vector hoặc chat.

Sơ đồ và các ghi chú bên dưới mô tả luồng dự kiến; xem [nghiệm thu MVP](../../benchmark/MVP-ACCEPTANCE.md) để biết phần đã kiểm chứng và phần còn thiếu.

[Trang chủ](../../README.vi.md) · [Kiến trúc](Trace-RAG-Architecture.vi.md) · [English](../en/Trace-RAG-QueryPhase.md)

```mermaid
flowchart TD
    A([Câu hỏi + session ID]) --> B[FastAPI kiểm quyền và nạp ngữ cảnh]
    B --> R{LangGraph chọn nhánh}
    R -->|ID, so sánh, đếm| S[SQL có tham số]
    R -->|Tìm tiền lệ| V[Embedding và pgvector có filter]
    R -->|Thiếu tham chiếu| H[Hỏi lại]
    S -->|Chỉ cần số liệu| O([Trả kết quả])
    S -->|Cần giải thích| F[Lọc span gốc và che secret]
    V --> F
    F --> L[LangChain gọi LLM và kiểm trích dẫn]
    L --> O
    classDef focus fill:#f6e7e1,stroke:#bf4520,color:#2d3142
    class R focus
```

- **Định tuyến:** `trace_id` → lookup; đếm hoặc so sánh cùng `task_id` → SQL template; tìm mẫu tương tự → vector search; tham chiếu mơ hồ → hỏi lại. Không sinh SQL tùy ý.
- **Nhớ trong phiên:** Dùng run, phiên bản và filter đang chọn cho câu nối tiếp. Filter mới ghi đè filter cũ nhưng không vượt quyền. Khi phiên hết hạn, hỏi lại. Lấy lại bằng chứng và kiểm quyền ở mỗi lượt.
- **Truy xuất:** Embed phần mô tả bằng cùng model/cấu hình với indexing. Lọc quyền, thời gian, tool, phiên bản trước khi xếp hạng cosine. Thử top 20 ứng viên, khử chunk trùng run khi tìm nhiều run, lấy 4–6 nhóm phù hợp làm context.
- **Lọc trước LLM:** Mở span gốc đã lọc và bước lân cận cần thiết. Kiểm quyền lại, chỉ giữ trường allowlist, che secret/PII, sắp theo sequence và giới hạn token. Gán `E1`, `E2` cho bằng chứng, giữ liên kết về run/span. Coi tool output là dữ liệu, không phải lệnh.
- **Trả lời:** Câu đếm trả trực tiếp từ SQL, kèm phạm vi đo. Câu giải thích dùng structured output (`answer`, `citations`, `insufficient_evidence`). Kiểm ID trích dẫn trước khi trả, tách quan sát khỏi giả thuyết và báo rõ nếu thiếu bằng chứng. ID hợp lệ chưa chứng minh nội dung đúng; kiểm điều đó trong [benchmark](Trace-RAG-Benchmark.vi.md).
