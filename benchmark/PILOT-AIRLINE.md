# τ²-Bench Airline pilot — nghiệm thu sơ bộ

**Kết luận:** Đạt tiêu chí độ trễ trên corpus pilot, chưa đạt Recall@5 ≥ 0,80. Chưa dùng bộ này làm gold set nghiệm thu chính thức.

## Phạm vi và cách chấm

- Dùng nguồn đã ghim trong [README dataset](../data/tau2-airline/README.md). Seed `1701` chọn 48 run, 32 `task_id`, 24 run mỗi model nguồn; 27 fail, 21 pass. Có 1.502 span, 714 chunk và vector 3.072 chiều. Không có raw trace trong repo.
- [50 câu đã khóa](pilot-airline-cases.jsonl): 20 tìm tương tự, 10 lookup, 5 so sánh, 5 đếm, 10 từ chối. Hai mươi câu semantic dùng cách diễn đạt tự nhiên thay cho tên tool và filter outcome. Nhãn suy ra từ metadata nguồn **trước khi xem retrieval**, gồm 101 span tool-result. Chưa được người thứ hai rà độc lập; không phải held-out benchmark chính thức.
- Recall@5 = số span nhãn tìm được chia số span nhãn, rồi lấy trung bình theo câu. Hit@5 = tỷ lệ câu có ít nhất một span đúng trong 5 chunk. Với SQL/lookup/compare/abstention, so giá trị, ID, outcome hoặc lý do từ chối với dữ liệu kỳ vọng. Với semantic, `status: ok` chỉ là có kết quả, không phải đúng bằng chứng. MRR@5 đã thêm vào runner sau lần đo, chưa có số cho lượt này.

## Fast path qua HTTP thật, 5 worker, không chat

| Nhóm | Kết quả | p50 | p95 |
| --- | --- | ---: | ---: |
| Lookup | 10/10 đúng | 15,29 ms | 16,82 ms |
| So sánh | 5/5 đúng ID và outcome | 17,55 ms | 20,62 ms |
| Đếm | 5/5 đúng | 13,90 ms | 14,97 ms |
| Từ chối | 10/10 đúng lý do | 10,37 ms | 14,84 ms |
| Semantic keyword | Recall@5 **0%**, Hit@5 **0/20** | 16,05 ms | 64,92 ms |
| Semantic vector | Recall@5 **29,1%**, Hit@5 **11/20** | 504,52 ms | 1.014,39 ms |

- Tổng 70 HTTP request, không có lỗi HTTP ở fast path. Keyword trả không có kết quả cho 20 câu diễn đạt tự nhiên. Baseline hiện dùng `plainto_tsquery` yêu cầu tất cả từ trong câu, trong khi index chỉ lưu metadata và tool ID; chưa có alias hoặc query rewriting.
- Vector trả kết quả cho 20/20 câu nhưng chỉ 11 câu tìm thấy span nhãn. Bước embedding p95 985,63 ms, gồm thời gian adapter/provider. Chưa đo threshold, chất lượng từ chối gần đúng hoặc tải 10k/100k chunk.

## Provider thật và ngân sách

- Lần index đầu nhận Google **429** theo quota `EmbedContentRequestsPerMinutePerUserPerProjectPerModel`, giá trị báo **100/phút**; không bật billing hay fallback. Lần sau cache theo đúng văn bản trong phiên đo và giới hạn tối đa 60 văn bản mới/61 giây. Google thật trả 133 embedding phân biệt trong 47 batch, index hoàn tất **127,79 giây**. Con số 490 văn bản duy nhất *theo từng run* là trước cache chéo run. Phần quota phải xét số văn bản gửi, không chỉ số lần gọi batch.
- Chạy Google embedding cho 20 câu vector fast path và 10 câu giải thích. Chat dùng đúng `meta/muse-ember-1.1:free` qua OpenRouter, 2 worker, không fallback trả phí. 6/10 sinh được claim có citation ID hợp lệ, 4/10 trả `degraded` và giữ bằng chứng; 5/10 có span nhãn, chỉ 3/10 vừa có span nhãn vừa sinh citation hợp lệ. Không chấm hỗ trợ từng claim. Chat p50 **15,44 giây**, p95 **24,21 giây**; chưa xác định nguyên nhân 4 lỗi generation.
- Bộ đếm OpenRouter quan sát được giảm từ 21 xuống 19 lượt còn lại; không thay thế số 10 lượt thử hoặc hóa đơn. Chỉ dùng Google Free Tier và model OpenRouter `:free`, chi phí API kỳ vọng **$0**; chưa đo token hay kiểm tra hóa đơn.

## Tái lập và bước tiếp theo

```bash
out=$(mktemp -d)
uv run --locked python -m benchmark.prepare_pilot "$out"
cmp "$out/cases.jsonl" benchmark/pilot-airline-cases.jsonl
# Ingest "$out/traces.jsonl" vào DB/schema riêng, áp dụng quota trước khi gọi Google.
# Bật API với TRAGE_QUERY_TOKEN, không yêu cầu chat trong bộ pilot.
uv run --locked python -m trage.evaluate benchmark/pilot-airline-cases.jsonl --concurrency 5
```

Ưu tiên thử chuẩn hóa cụm từ thành alias tool, nới keyword matching và giảm chunk trùng trước khi thử hybrid. Dùng pilot này để debug; giữ một nhóm `task_id` khác và rà nhãn độc lập cho lần nghiệm thu. Sau đó mới so với ngưỡng Recall@5 ≥ 0,80, đo lỗi/chi phí ở tải lớn và cân nhắc đóng ticket #3/#4.
