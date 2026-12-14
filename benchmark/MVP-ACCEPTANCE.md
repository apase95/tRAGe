# MVP initial acceptance / Nghiệm thu ban đầu

## Verified / Đã kiểm chứng

- M2: converted 400 public τ²-Bench Airline runs (11,920 spans) offline; indexed two runs (six chunks) using Google and pgvector; replay required zero new embeddings. / Đã chuyển đổi toàn bộ offline, chỉ embed thử hai run; nhập lại không gọi embedding.
- HTTP E2E: FastAPI over loopback, LangGraph routing, migrated PostgreSQL/pgvector, and isolated fixtures. Provider responses are deterministic in CI. / E2E qua HTTP thật và DB thật; CI dùng model giả lập.
- `mvp-smoke.jsonl`: ten synthetic cases (12 requests because two cases run both strategies). Keyword and vector each retrieved both labeled spans (`Recall@5 = 1.00`, n=2 per strategy). The traces are trivial and filtered by outcome, so this is a wiring check, not a ranking-quality result. / 10 ca giả lập, Recall@5 chỉ kiểm luồng nối; không đại diện cho chất lượng retrieval.

## Live probe / Thử provider thật

Two converted Airline runs, one tool-name question per run, serial HTTP requests. Google `gemini-embedding-001`; OpenRouter Chat `meta/muse-ember-1.1:free`. Decisions model is not used for text generation. Labels were selected from source span metadata, not independent human annotations. These measurements precede the fallback that returns evidence if chat generation fails.

| Strategy | Requests with expected status and route | Span Recall@5 | HTTP errors | p50 / p95 |
| --- | ---: | ---: | ---: | ---: |
| Keyword + chat | 2/2 | 1.00 | 0/2 | 14.66 / 16.33 s |
| Vector + chat | 1/2 | 0.50 | 1/2 (503) | 12.78 / 15.99 s |

The 503 cause was not resolved in this probe. Valid citation IDs do not establish claim correctness. The live sample misses the 5-second p95 target; no concurrency, provider cost or latency attribution was measured. / Chưa xác định nguồn lỗi 503. ID trích dẫn hợp lệ không chứng minh nội dung đúng. Mẫu live không đạt p95 5 giây; chưa đo đồng thời, phí hay thời gian từng bước.

## Outstanding / Chưa nghiệm thu

- **M3:** One fixed bearer principal for a single project, not end-user/project ACLs or ongoing token revocation. Rotation changes the principal and invalidates its old session access. Counts support a small fixed grammar, not arbitrary time ranges/tool events. Comparisons pick a deterministic counterpart, not a matched trial. Vector retrieval can return weak neighbors; citation validation checks IDs, not entailment. Query text masking is best-effort, not a DLP guarantee. / Chưa có ACL nhiều user/project, đối chiếu đúng trial, ngưỡng liên quan hoặc chấm claim theo bằng chứng. Không nhập dữ liệu nhạy cảm vào truy vấn.
- **M4:** Need 40–60 independently annotated questions split by task family, tests for prompt injection and provider outages, richer correctness rubrics, staged latency and token/cost accounting, plus 10k/100k chunk and concurrency tests. / Cần bộ nhãn độc lập, đo chi phí và benchmark tải; chưa thể chốt chất lượng MVP production.
- **Next:** Use evidence-only or SQL as the default fast path; add an opt-in explanation, per-stage timing, request/cost telemetry and provider failure categories. Build gold labels before tuning thresholds or hybrid retrieval. / Ưu tiên fast path không qua chat, đo theo từng bước, xây gold set rồi mới chỉnh retrieval.
