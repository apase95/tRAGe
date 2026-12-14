# Sản phẩm và phạm vi MVP

[Trang chủ](../../README.vi.md) · [English](../en/Trace-RAG-Business.md)

- **Dành cho:** Developer, QA và người vận hành AI Agent.
- **Mục tiêu:** Giảm thời gian từ triệu chứng đến bằng chứng. Mỗi kết luận về lần chạy cần trỏ về `trace_id` và `span_id` phù hợp.
- **Khi nên dùng:** Điều tra một run, tìm run có mẫu lỗi tương tự, so sánh cùng tác vụ giữa hai phiên bản, hoặc tra số liệu có định nghĩa rõ.
- **Phạm vi MVP:** Một nhóm, một agent tra cứu tài liệu với 2–3 tool. Chỉ đọc; hỗ trợ câu hỏi nối tiếp trong phiên.
- **Ngoài phạm vi:** Thay thế observability, sửa agent, chạy lại tool, hoặc khẳng định nguyên nhân gốc khi trace chưa đủ. Tool báo `ok` không có nghĩa tác vụ thành công.

Tiếp theo: [Kiến trúc và stack](Trace-RAG-Architecture.vi.md).
