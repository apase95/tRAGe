"""Build a source-only human review sheet; never call retrieval or a provider."""

import argparse
import json
from collections import Counter
from pathlib import Path

from benchmark.v1_suite import corpus


def reference_spans(records, intent):
    return [
        (run, span)
        for run, spans in records
        if not intent.get("outcome") or run.outcome == intent["outcome"]
        for span in spans
        if span.kind == "tool_result"
        and (not intent.get("tool") or span.tool == intent["tool"])
        and (not intent.get("signal") or span.result_signal == intent["signal"])
    ]


def make_sheet(records, intents):
    summary = Counter(run.outcome for run, _ in records)
    lines = [
        "# Phiếu rà mù v1 — tRAGe Airline",
        "",
        "Phiếu chỉ dùng metadata nguồn đã lọc; chưa chạy retrieval trên các câu này. Ví dụ span bên dưới là nhãn đề xuất, không phải kết quả của tRAGe. Không cần tự kiểm toàn bộ các span khớp một điều kiện.",
        "",
        f"**Corpus:** {len(records)} run ({summary['passed']} pass, {summary['failed']} fail). `outcome` là kết quả tác vụ do benchmark xác minh, không phải trạng thái tool. `unknown` ở tín hiệu không có nghĩa là kết quả thành công hay thất bại.",
        "",
        "## Cách duyệt",
        "",
        "- Đọc câu hỏi, điều kiện gửi kèm API và 1–2 ví dụ span. Kiểm tra metadata có đủ để kết luận đúng điều câu hỏi yêu cầu không. Nếu câu hỏi đòi chi tiết mà metadata đã bỏ, sửa, loại hoặc đổi sang ca thiếu bằng chứng.",
        "- Có thể chỉnh ô **Quyết định** ngay trong file hoặc trả lời `Duyệt tất cả trừ B12, ...`, kèm bản sửa. Lựa chọn: `duyệt`, `sửa: ...`, `loại`, `thiếu bằng chứng`. Các ô `☐` là chưa duyệt.",
        "- Mỗi câu B cần ít nhất một span đúng trong 5 chunk; ngưỡng tập B ≥90%. Câu N chấm riêng: không được trả span không liên quan. Với audit, 5×25 là xem trước, còn duyệt hết phải khớp tập kỳ vọng, không trùng/không sai.",
        "- Các ví dụ là trace ID đã băm (hiện 12 ký tự đầu) và `span_id`. Không có nội dung hội thoại, đối số hay payload tool. Những câu bắt đầu bằng “cố”/“gọi công cụ” được chấm theo *sự kiện tool*, không khẳng định hành động đã thành công.",
        "- Xem metadata đầy đủ của các span khớp nhãn cho một câu bằng `uv run --locked python -m benchmark.prepare_v1_blind_review --case B01`. Lệnh chỉ đọc dữ liệu local và không gọi API truy xuất.",
        "",
        "## Câu tìm bằng chứng",
        "",
        "| ID | Câu hỏi | Điều kiện nhãn / ví dụ từ nguồn | Quyết định |",
        "| --- | --- | --- | --- |",
    ]
    for intent in intents:
        if "reason" in intent:
            continue
        matches = reference_spans(records, intent)
        if not matches:
            raise ValueError(f"{intent['id']}: no source references")
        seen = set()
        examples = []
        for run, span in matches:
            if run.trace_id in seen:
                continue
            seen.add(run.trace_id)
            examples.append(
                f"`{run.trace_id[:12]}/{span.span_id}` (`{span.status}`, `{span.result_signal}`)"
            )
            if len(examples) == 2:
                break
        detail = f"`{intent['tool']}`; outcome `{intent['outcome']}`"
        if intent.get("signal"):
            detail += f"; tín hiệu `{intent['signal']}`"
        detail += f" · {len(matches)} span · " + ", ".join(examples)
        if intent.get("note"):
            detail += f" **Cần xem kỹ:** {intent['note']}"
        lines.append(f"| {intent['id']} | {intent['question']} | {detail} | ☐ |")
    lines.extend(
        [
            "",
            "## Câu cần từ chối hoặc báo thiếu bằng chứng",
            "",
            "| ID | Câu hỏi | Nhãn dự kiến | Quyết định |",
            "| --- | --- | --- | --- |",
        ]
    )
    for intent in intents:
        reason = intent.get("reason")
        if not reason:
            continue
        if reason == "no_matching_evidence":
            matches = reference_spans(records, intent)
            if matches:
                raise ValueError(
                    f"{intent['id']}: found source references for an abstention case"
                )
            detail = f"Điều kiện `{intent.get('tool', 'mọi tool')}` / `{intent['signal']}` có 0 span tường minh. Không kết luận sự kiện chưa từng xảy ra."
        else:
            detail = "Dữ liệu yêu cầu nằm ngoài schema đã lọc. Không dùng span khác làm bằng chứng thay thế."
        lines.append(f"| {intent['id']} | {intent['question']} | {detail} | ☐ |")
    lines.extend(
        [
            "",
            "## Sau khi duyệt",
            "",
            "Mình sẽ cập nhật manifest theo quyết định của reviewer, khóa SHA-256 rồi chạy bằng đúng corpus. Phiếu này không tính là đã nghiệm thu; các mục chưa duyệt hoặc mơ hồ không được tính vào điểm chính thức.",
            "",
        ]
    )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=Path("data/tau2-airline"))
    parser.add_argument(
        "--manifest", type=Path, default=Path("benchmark/v1-blind-review-intents.jsonl")
    )
    parser.add_argument(
        "--case", help="list the redacted source metadata for one proposed label"
    )
    args = parser.parse_args()
    intents = [
        json.loads(line)
        for line in args.manifest.read_text().splitlines()
        if line.strip()
    ]
    records = list(corpus(args.corpus))
    if args.case:
        intent = next((item for item in intents if item["id"] == args.case), None)
        if not intent:
            parser.error("unknown case ID")
        matches = []
        if intent.get("reason") != "unsupported_keyword_intent":
            matches = [
                {"outcome": run.outcome, **span.model_dump(mode="json")}
                for run, span in reference_spans(records, intent)
            ]
        print(
            json.dumps(
                {"intent": intent, "references": matches}, indent=2, ensure_ascii=False
            )
        )
    else:
        print(make_sheet(records, intents), end="")


if __name__ == "__main__":
    main()
