# τ²-Bench — Airline traces

Public simulation artifacts from [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench/tree/d92229001ad574251e4696545abcae1e74c3edaf/data/tau2/results/final), pinned to `d92229001ad574251e4696545abcae1e74c3edaf`.

The raw JSON files are stored locally and are not included in this repository. Download the named files from the pinned upstream directory and verify the checksums below.

| Local file | Upstream file | Simulations | Reward 1 / 0 |
|---|---|---:|---:|
| `gpt-4.1.json` | `gpt-4.1-2025-04-14_airline_default_gpt-4.1-2025-04-14_4trials.json` | 200 | 112 / 88 |
| `o4-mini.json` | `o4-mini-2025-04-16_airline_default_gpt-4.1-2025-04-14_4trials.json` | 200 | 118 / 82 |

- These are execution trajectories, not tRAGe benchmark scores. `simulations[].messages` provides the execution sequence; `reward_info` provides upstream task evaluation, not gold spans or answers for trace QA.
- Keep these files as source artifacts. An adapter still needs to emit tRAGe run/span JSONL, namespace run IDs by source, allowlist fields, redact content, and avoid embedding `raw_data` or benchmark answers. Do not infer missing tool latency from run duration.
- Match runs across models on `task_id`; split evaluation by `task_id` to prevent repeated trials of a task crossing splits.

SHA-256:

```text
31d19e79b8ddc5934a60701f913ff5fefb41dee5e68f7b813c26254ab2e2d5c8  gpt-4.1.json
6a3a354c9bce42b52905af096e9cea6f555548acbb17b567fd403c356df7b4ec  o4-mini.json
```
