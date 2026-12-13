# tRAGe v1 — A/B song ngữ và dự trù phân trang

**Chưa đạt cổng nghiệm thu Hit@5 ≥ 90% trên bộ mới.** Công cụ đã cải thiện rõ, nhưng không dùng điểm replay bộ đã xem làm điểm nghiệm thu.

## Phương pháp

- Cùng 400 run Airline, 11.920 span, 5.528 chunk; HTTP Uvicorn và PostgreSQL/pgvector thật; 5 worker. Đối chứng thay đúng module nhận diện từ khóa cũ, giữ nguyên Query và dữ liệu. Chỉ chạy SQL/keyword; vector giả chỉ để đáp ứng schema lưu trữ và không được đọc. Không gọi Google hoặc OpenRouter.
- [20 câu song ngữ viết mới](v1-bilingual-recheck.jsonl), khóa trước khi đo (SHA-256 `03f9c5ab0df1ed6c2fb0d5bb04ad21ff1d8eb075772f87c82d60a884c5b79af0`). Nhãn span suy ra từ intent và metadata, không dựa vào kết quả retrieval. Câu hỏi chưa có người thứ hai rà hoặc viết độc lập; corpus không đổi. Bộ v1 cũ chỉ dùng để kiểm hồi quy.

| Semantic keyword | Hit@5 trước → sau | MRR@5 trước → sau | Recall@5 trước → sau | p95 sau |
| --- | ---: | ---: | ---: | ---: |
| Replay bộ v1 cũ | 15/20 → 20/20 | 0,75 → 1,00 | 11,82% → 15,72% | 55,17 ms |
| Bộ câu song ngữ mới | 4/20 → 14/20 (70%) | 0,20 → 0,70 | 4,62% → 11,04% | 63,06 ms |

- Bộ mới: tiếng Việt **8/10**, tiếng Anh **6/10**. Trong 6 ca trượt có 4 ca không có bằng chứng và 2 ca trả bằng chứng không thuộc nhãn. Các lỗi tập trung vào diễn đạt không theo mẫu: chuyển tiếp cho tổng đài theo trật tự đảo, sửa tên gián tiếp, động từ tiếng Anh chia dạng và câu bị động. Không chỉnh alias theo từng câu sau khi xem kết quả.
- Mỗi bộ đo có 30 câu lookup/compare/count/abstention; toàn bộ đạt, không lỗi HTTP. Các câu tìm một bằng chứng không dùng Recall@5 làm ngưỡng chính; nhiều câu có tập nhãn rộng.

## Liệt kê và dự trù trang

`listing.include_total: true` trả số dòng khớp bằng đúng bộ lọc SQL, trong cùng snapshot với trang hiện tại. Không tính tổng mặc định để tránh truy vấn đếm bổ sung. Snapshot không kéo dài qua nhiều request.

- Với `search_direct_flight`, API báo **890 span**. Kích thước 100 span/trang dự trù **9 trang**; thực tế lấy đủ **890/890 trong 9 trang**, không trùng hay sai span.
- Gate v1 vẫn là **5×25**: truy vấn rộng trả **125/890 (14,04%)**, chưa đạt. Tính tổng hỗ trợ người dùng chọn ngân sách hoặc thu hẹp filter; không tự đổi gate hay coi phép duyệt hết là đạt gate cũ.

Chạy lại bộ mới với `uv run --locked python -m benchmark.v1_suite --manifest benchmark/v1-bilingual-recheck.jsonl` khi API local chứa đúng 400 run. Bước kế tiếp: dùng các nhóm ca trượt để thiết kế tập phát triển riêng cho phân biệt ý định tool và từ chối khi chỉ có từ chung; sau đó chạy một bộ câu khác do người thứ hai viết hoặc rà, trước khi quyết định có cần vector/hybrid fallback hay không.
