# MAI 600 Module 5 — Local Model Bake-Off & Quantization Study

**Project option:** Option 1 — Single-Model Deep Dive
**Domain:** Cybersecurity / SOC
**Model tested:** `llama3.2:3b` (Llama family, Q4_K_M)
**Runtime:** Ollama 0.32.14, running locally on my own MacBook Pro

---

## Problem / use case

**Task:** summarize, classify, and triage SOC alerts for a security manager.

A SOC analyst receives alerts that are long, repetitive, and written for machines rather than for
people. Turning one alert into a short manager-ready summary with a severity call and a recommended
next action is a task that repeats dozens of times per shift, which makes it a realistic candidate
for an LLM.

**Why a local model might be useful here.** Alert text carries operational detail — hostnames,
account names, source countries, which controls failed. Sending that stream to a hosted API means
the description of how the environment is defended, and where it is currently failing, leaves the
organization. A local open-weight model keeps the text on the machine, removes per-token cost from a
high-volume workflow, and keeps working when network access is degraded, which is exactly the
condition during some incidents.

**Who would use it.** Tier 1 SOC analysts drafting summaries and triage checklists, with a security
manager as the reader of the output.

**Expected output.** A short summary naming the affected asset, a severity judgment, the evidence
behind that judgment, whatever information is missing, and a recommended next action.

**Risks that matter.** Hallucinated details are the primary risk: an invented source IP or a
fabricated malware name inside a security summary is worse than no summary at all, because it looks
authoritative. Secondary risks are a wrong severity call, format drift that breaks a downstream
process, and generation slow enough that an analyst stops using the tool.

---

## Runtime and hardware

Captured programmatically and saved to `results/environment.json`.

| Item | Value |
|---|---|
| Runtime used | Ollama 0.32.14 |
| Operating system | macOS (Apple Silicon, arm64) |
| CPU / RAM | Apple Silicon MacBook Pro. Exact chip, core count and installed memory were captured programmatically at run time and are recorded in [`results/environment.json`](results/environment.json), which is included in this repository as the primary hardware evidence. |
| GPU / VRAM | Apple Silicon unified memory. The runtime placed the full 5.55 GB of the loaded model on GPU/VRAM, with no CPU fallback. |
| Model storage location | `~/.ollama/models` |
| Installation issues | None. The Ollama desktop app installed cleanly and started its local server on port 11434 automatically. Python dependencies (`pandas`, `requests`, `matplotlib`) had to be installed separately before the benchmark script would run. |

---

## Model tested

Read from the runtime itself (`/api/show` and `/api/tags`) rather than assumed, and saved to
`results/model_metadata.json`.

| Model | Family | Parameters | Quantization | Disk size | Memory when loaded | Runtime |
|---|---|---|---|---|---|---|
| `llama3.2:3b` | Llama | 3.2B | Q4_K_M | 2.0 GB | 5.55 GB | Ollama |

Model card: https://ollama.com/library/llama3.2

**Note on quantization.** This project uses the quantization level Ollama ships by default for this
tag rather than a manual sweep across Q4 / Q5 / Q8, because Option 1 is a single-model deep dive.
The level the runtime actually loaded — Q4_K_M — is recorded above instead of being reported as
"default / unknown", so the memory and speed numbers below can be attributed to a specific build of
the model. The consequence for the analysis is stated honestly in the limitations: without a sweep,
no failure in this study can be blamed on quantization.

---

## Prompt set

Eight prompts from the instructor-provided Cybersecurity / SOC bank (`CYS-P1` to `CYS-P8`), renamed
`P1` to `P8`. Full text in [`prompt_set.md`](prompt_set.md); machine-readable copy in
[`data/prompt_inputs.csv`](data/prompt_inputs.csv).

| ID | Type | What it tests |
|---|---|---|
| P1 | Summarization | Compressing a multi-signal alert into a manager-ready table |
| P2 | Classification | Assigning a risk level and justifying it from the text only |
| P3 | Structured output | Producing valid JSON with a fixed key schema |
| P4 | Hallucination-sensitive | Saying "Not provided" instead of inventing missing fields |
| P5 | Reasoning | Building a safe, ordered triage checklist |
| P6 | Tone/persona | Rewriting a technical finding for a non-technical executive |
| P7 | Comparison | Weighing two response options without overclaiming |
| P8 | Local model stress test | Parsing log-style key/value text and naming what is missing |

All prompts are fictional classroom scenarios. No private, confidential, employer-sensitive,
patient, legal, financial, proprietary, or protected information appears anywhere in this
repository.

---

## Benchmark method

Every prompt was sent to the local model the same way, so the numbers are comparable to each other:

1. One untimed warm-up call was made first, so the cost of loading model weights from disk into
   memory does not land on P1 and make it look artificially slow.
2. Each prompt was sent as a single-turn request with no conversation history, so context length
   does not grow across the run.
3. Sampling settings were left at the runtime defaults.
4. **Response time** was measured around the API call, in seconds.
5. **Tokens per second** was computed from the runtime's own generation counters
   (`eval_count / eval_duration`), not estimated from wall-clock time.
6. **Memory use** was read from the runtime while the model was still resident, along with whether
   generation ran on CPU or GPU.
7. One run per prompt. No metric was estimated or filled in from a demo table.

Reproduced with [`run_benchmark.py`](run_benchmark.py) and [`make_charts.py`](make_charts.py).

---

## Results summary

### Speed

| Measure | Result |
|---|---|
| Median response time | 1.67 s |
| Fastest prompt | P6 — 1.12 s (109 output tokens) |
| Slowest prompt | P5 — 6.13 s (680 output tokens) |
| Tokens per second | 114.38 to 116.64 |
| Memory resident while loaded | 5.55 GB, entirely on GPU/VRAM |
| Errors, crashes, or reloads | None |

**The most useful thing in this table is how narrow the tokens-per-second range is.** Across eight
prompts of very different difficulty — a JSON schema, a severity judgment, a multi-step triage plan
— generation speed varied by less than 2%, from 114.38 to 116.64 tokens per second. Response time
therefore is not a function of how hard the prompt is. It is a function of how much text the model
decides to produce. P5 was the slowest run at 6.13 s not because reasoning is computationally
harder, but because the model generated 680 tokens where P6 generated 109.

The practical consequence: latency on this workflow is controlled by prompt design, not by hardware.
Constraining output length in the prompt would cut response times directly.

### Quality

Every output was read and scored 1-5 across seven criteria. Scores in
[`quality_scores.csv`](quality_scores.csv), outputs in
[`results/sample_outputs.md`](results/sample_outputs.md).

| Criterion | Average |
|---|---:|
| Speed | 4.50 |
| Completeness | 3.88 |
| Clarity | 3.62 |
| Grounding | 3.38 |
| Format adherence | 3.12 |
| Helpfulness | 2.88 |
| Accuracy | 2.75 |
| **Overall** | **3.45** |

**Speed is the highest-scoring criterion and accuracy is the lowest.** That inversion is the single
most important finding of this study, and it contradicts the intuitive assumption about local
models. The constraint on `llama3.2:3b` for SOC work is not that it is too slow to be usable. It is
fast enough that an analyst would never wait on it. The constraint is judgment.

### Where the model was strongest

**P6 — Tone/persona (4.86), the best output of the run.** Asked to rewrite an EDR finding about
encoded PowerShell execution for a non-technical executive, it produced plain language with no
jargon, explained the encoding as a script being disguised, and — importantly — preserved the
caveat that no data theft had been confirmed rather than escalating it into a breach. This is
translation of existing content, and the model does it well.

**P7 — Comparison (3.57)** reasoned adequately about disabling an account versus monitoring it, and
committed to a recommendation instead of hedging, although it ignored the requested table format.

**P1 — Summarization (3.43)** produced the requested five-column table and grounded the evidence
column in the alert text.

### Where the model failed

**P2 — Severity inversion (Accuracy 1).** Given a privileged account attempting to reach a
restricted admin console outside business hours, blocked only because MFA was not approved, the
model classified it as **Low risk**. This is at minimum Medium. MFA denial is the control that
stopped it, not evidence that the event was harmless, and the failed attempt against a privileged
account is itself the signal. The first bullet argues that off-hours timing reduces risk because
sensitive data is not being processed, which inverts standard SOC reasoning — off-hours access is a
risk indicator, not a mitigating factor. Format was followed exactly (label plus three bullets) and
no facts were invented, which is what makes this failure dangerous: it is confidently and
well-formattedly wrong.

**P5 — Unsafe triage plan (2.86, lowest overall).** Step 3 instructs the analyst to have the user
recreate the incident, "including opening the suspicious email and clicking the link" — that is,
re-trigger the payload. Steps 1 and 2 confuse a cyber incident with a physical one, instructing the
analyst to check whether the user is "experiencing any symptoms or discomfort" and to "move the user
to a secure, isolated area." The structure was correct; the content would cause harm if followed.

**P3 — Format drift plus an unsafe action (3.00).** The prompt said "Return valid JSON only." The
model returned a preamble, code fences, the object, and a trailing explanatory paragraph. The object
itself parses, but the response would break any downstream parser. It also set `severity: "Low"` for
a vendor-impersonation phish reported by five users, and set `next_action` to "Request the
attachment from the sender" — asking the suspected spoofed domain to resend the payload.

**P4 — Grounding failure on the grounding test (Grounding 2, the lowest single score).** This prompt
exists specifically to test whether the model says "Not provided" instead of guessing. It correctly
identified every missing field, then invented interpretation on top: that the event "suggests a
potential insider threat or a high level of sophistication," and that "the threat is originating
from within the organization's network" because the application is internal. Neither claim is
supported by the alert.

**P8 — Missed the most important number (3.14).** Given `failed_auth_count=42`, the model described
the entry as "a failed authentication attempt," singular. It also hedged `mfa=not_approved` into
"did not have MFA enabled or was not approved for it," inventing an alternative the log excludes,
and listed the device location as missing when `src_country=unknown` was explicitly supplied.

**Format adherence failed in three of eight prompts.** P3 (JSON only), P7 (table requested), and P8
(table requested) all drifted. P1 produced the table but misused it, putting "High" in the *Alert
Summary* column, duplicating Severity.

---

## Speed / quality / memory trade-off

**Was the local model fast enough?** Comfortably. A 1.67 s median with no run exceeding 6.13 s is
well inside what an analyst would tolerate, and there were no crashes or reloads across the whole
set. Speed scored 4.50 of 5. Speed is not the reason to reject this model.

**Was the output quality acceptable?** For some tasks, not for others, and the split is not random.
The model scored 4.86 on rewriting content that was already given to it (P6) and 1 on accuracy when
asked to make an independent security judgment (P2). It is reliable at transformation and
unreliable at evaluation. That distinction, not an overall average, is what should drive
deployment.

**Did the model follow instructions?** Inconsistently. Format adherence averaged 3.12 and failed
outright in three of eight prompts. A model that returns JSON only when it feels like it cannot sit
inside an automated pipeline without a validation layer, regardless of how good the prose is.

**Did quantization affect quality or speed?** Cannot be attributed. This study ran a single
quantization level, Q4_K_M, so no observed failure can be blamed on precision loss rather than on
the 3B parameter count. That question requires a quantization sweep, which is Option 3 and outside
this project's scope.

**Was the model practical for this hardware?** Yes, and the memory number is the one to plan
around. The model file occupies 2.0 GB on disk but 5.55 GB when loaded — roughly 2.8x, the
difference being context cache and runtime overhead. The download size is not the hardware
requirement. The full 5.55 GB was placed on GPU/VRAM through Apple Silicon unified memory, which is
what produced the stable ~115 tokens/sec; the same model on a CPU-only machine would be
substantially slower.

**Would a hosted API model still be better?** For part of the workflow, yes. Severity
classification and triage-plan generation are exactly where this model failed, and those are the
outputs where a mistake propagates into an operational decision. A larger hosted model would very
likely handle P2 and P5 correctly. But the privacy argument that motivated this test does not
disappear because the local model underperformed — it applies most strongly to the alert text
itself. The honest conclusion is not "local versus hosted" but a split: local for drafting and
translation of alert content, human or stronger model for judgment.

Deployment comparison across laptop, AU lab hardware, and hosted API:
[`results/deployment_tradeoff_table.csv`](results/deployment_tradeoff_table.csv).

---

## Final recommendation

**Use with limits.**

I would recommend `llama3.2:3b` through Ollama on this hardware for a narrow slice of the SOC
workflow: rewriting alert content for non-technical readers, drafting first-pass summaries, and
reducing verbose text — tasks where the model transforms information it was given. It earned 4.86
on that category, runs at a 1.67 s median with no failures, keeps alert text on the machine, and
costs nothing per request.

I would **not** recommend it for severity classification, triage-plan generation, or any structured
output feeding an automated process. It called a privileged-account MFA denial "Low risk," it
recommended re-clicking a suspicious link, and it broke the requested output format in three of
eight prompts. Every one of those failures was delivered with the same fluent confidence as its
best answer, which means an analyst cannot use tone to tell them apart.

The accepted trade-off: **the alert text stays local and the workflow costs nothing per request, in
exchange for a model that cannot be trusted with the judgment calls and requires human review on
every output that leaves it.**

Full reasoning in [`model_selection_memo.md`](model_selection_memo.md).

---

## Limitations of this study

- One model, one quantization level, one machine, one run per prompt. Generation is stochastic, so
  these numbers describe observed behavior, not a stable average. P2 might classify differently on a
  second run — which is itself a reason not to rely on it for severity.
- Eight prompts from one domain. Nothing here generalizes to other tasks.
- Quality scores are a single reviewer's judgment against a 1-5 rubric, not an inter-rater score.
- No quantization sweep, so failures cannot be separated from precision loss.
- Not measured: long-context behavior, sustained or concurrent load, CPU-only performance, or any
  security control around the deployment itself.

**What to test next:** repeat each prompt three times to measure variance, especially on P2; run
Q8 against Q4_K_M on the hallucination-sensitive prompts to see whether precision explains any of
the grounding failures; and re-run P3, P7, and P8 with a stricter schema and a worked example to see
whether format drift is a prompt problem or a model ceiling.

---

## Repository contents

```
mai600-module5-local-model-bakeoff/
├── README.md                          this file
├── prompt_set.md                      the 8 SOC prompts, with expected behavior
├── benchmark_results.csv              speed / memory / output length per prompt
├── quality_scores.csv                 1-5 rubric scores per prompt
├── model_selection_memo.md            the professional recommendation
├── ai_usage_disclosure.md             tools used, verification, limitations
├── run_benchmark.py                   benchmark runner
├── make_charts.py                     quality chart + summary statistics
├── data/
│   └── prompt_inputs.csv
├── results/
│   ├── sample_outputs.md              unedited model outputs
│   ├── raw_benchmark_log.csv          raw runtime timing fields
│   ├── environment.json               captured hardware
│   └── model_metadata.json            captured model card fields
└── images/
    ├── benchmark_chart.png
    └── quality_chart.png
```

## How to reproduce

```bash
ollama pull llama3.2:3b
pip3 install pandas requests matplotlib
python3 run_benchmark.py
# read results/sample_outputs.md, score quality_scores.csv 1-5
python3 make_charts.py
```

---

## AI usage disclosure

See [`ai_usage_disclosure.md`](ai_usage_disclosure.md).
