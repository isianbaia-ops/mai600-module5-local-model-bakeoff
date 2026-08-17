# Model Selection Memo

**To:** SOC operations lead
**From:** Isian Matos Baia
**Course:** MAI 600 — Module 5, Local Model Bake-Off & Quantization Study
**Date:** August 16, 2026
**Question this memo answers:** should we use a local open-weight model to draft SOC alert summaries
and triage checklists, or stay with a hosted API model?

---

## 1. Recommendation

**Use with limits.**

I recommend `llama3.2:3b` through Ollama on Apple Silicon hardware for a narrow slice of the SOC
workflow — rewriting alert content for non-technical readers, drafting first-pass summaries, and
compressing verbose text — because it scored 4.86 of 5 on that category, ran at a 1.67 second median
with zero failures across the run, and kept every alert in the test on local hardware at no
per-request cost.

I do not recommend it for severity classification, triage-plan generation, or structured output
feeding an automated process, because it classified a privileged-account MFA denial as "Low risk,"
recommended re-clicking a suspicious link during triage, and broke the requested output format in
three of eight prompts.

**The distinction that should drive the decision is not local versus hosted. It is transformation
versus judgment.** This model is reliable when restating information it was handed, and unreliable
when asked to evaluate it.

---

## 2. Use case

Summarizing and triaging SOC alerts for a security manager: turning raw alert text into a short
summary with affected asset, severity, evidence, missing information, and a recommended next action.

Local inference is worth evaluating for this task because alert text describes how the environment
is defended and where it is currently failing. Keeping that text on local hardware removes a
data-sharing question from a high-volume, repetitive workflow, removes per-token cost, and keeps the
tool working when network access is degraded — which is a plausible condition during an incident.

---

## 3. What was tested

| Item | Value |
|---|---|
| Model | `llama3.2:3b` |
| Family | Llama |
| Parameters | 3.2B |
| Quantization level | Q4_K_M (read from the runtime, not assumed) |
| Disk size | 2.0 GB |
| Runtime | Ollama 0.32.14 |
| Hardware | MacBook Pro, Apple Silicon, unified memory (see `results/environment.json`) |
| Prompt set | 8 fictional Cybersecurity / SOC prompts (`P1`-`P8`), see `prompt_set.md` |
| Runs per prompt | 1, after one untimed warm-up call |

---

## 4. Benchmark evidence

| Measure | Result |
|---|---|
| Fastest prompt | P6 — 1.12 s (109 output tokens) |
| Slowest prompt | P5 — 6.13 s (680 output tokens) |
| Median response time | 1.67 s |
| Tokens per second | 114.38 to 116.64 |
| Memory resident while loaded | 5.55 GB, entirely on GPU/VRAM |
| Errors, crashes, or reloads | None |

**Interpretation.** The tokens-per-second range is the informative number here. Across eight prompts
spanning JSON generation, severity judgment, and multi-step planning, generation speed varied by
under 2%. Response time is therefore not driven by prompt difficulty — it is driven by output
length. P5 took 6.13 s because the model produced 680 tokens, not because reasoning cost more
compute. Latency on this workflow is a prompt-design variable, not a hardware ceiling: constraining
output length would reduce response times directly.

No run came close to a threshold where an analyst would abandon the tool mid-shift.

Charts: `images/benchmark_chart.png`. Raw runtime fields: `results/raw_benchmark_log.csv`.

---

## 5. Quality evidence

Every output was read and scored 1-5. Scores in `quality_scores.csv`; the unedited outputs are in
`results/sample_outputs.md`.

| Criterion | Average score | Comment |
|---|---:|---|
| Speed | 4.50 | Never the limiting factor |
| Completeness | 3.88 | Rarely omitted a requested section; often added unrequested ones |
| Clarity | 3.62 | Readable throughout, verbose in places |
| Grounding | 3.38 | Dragged down by P4, the prompt built specifically to test grounding |
| Format adherence | 3.12 | Failed outright in 3 of 8 prompts |
| Helpfulness | 2.88 | Fluent output that does not solve the task is not help |
| Accuracy | 2.75 | Lowest criterion; the real constraint |
| **Overall** | **3.45** | |

**Speed scored highest and accuracy scored lowest.** That inversion is the central finding. The
assumption a local model invites — that the trade-off is "slower but private" — does not hold here.
This model is fast. What it lacks is judgment.

### Strongest results

**P6 — Tone/persona, 4.86.** Rewriting an EDR finding about encoded PowerShell for a non-technical
executive produced clean plain language, correctly described the encoding as a script being
disguised, and preserved the caveat that no exfiltration had been confirmed rather than escalating
it into a breach. This is translation of supplied content, and the model is good at it.

**P7 — Comparison, 3.57** and **P1 — Summarization, 3.43** were serviceable. P7 committed to a
recommendation instead of hedging; P1 grounded its evidence column in the alert text.

### Weakest results

**P2 — Classification, Accuracy 1.** The model labelled a privileged account attempting a restricted
admin console outside business hours, blocked only by MFA denial, as **Low risk**. That is at
minimum Medium. MFA denial is the control that stopped the attempt, not evidence the event was
benign, and a failed attempt against a privileged account is itself the signal. Its first
justification — that off-hours timing lowers risk because sensitive data is not being processed —
inverts standard SOC reasoning.

**P5 — Reasoning, 2.86, lowest overall.** The triage plan instructs the analyst to have the user
recreate the incident "including opening the suspicious email and clicking the link," which
re-triggers the payload. It also instructs the analyst to check whether the user is "experiencing
any symptoms or discomfort" and to "move the user to a secure, isolated area," confusing a cyber
incident with a physical one.

**P3 — Structured output, 3.00.** "Return valid JSON only" produced a preamble, code fences, the
object, and a trailing explanatory paragraph. The object parses; the response would break a parser.
Its `next_action` — "Request the attachment from the sender" — asks the suspected spoofed domain to
resend the payload.

**P8 — 3.14.** Given `failed_auth_count=42`, it described "a failed authentication attempt,"
singular, missing the single most consequential field in the log line.

### The behavior that matters most for this use case

P4 exists solely to test whether the model says "Not provided" instead of guessing. It earned the
lowest single score in the study on grounding (2). It correctly listed every missing field, then
asserted the event "suggests a potential insider threat or a high level of sophistication" and that
"the threat is originating from within the organization's network" — neither supported by the alert.

For a security summary, this single behavior outweighs every speed number in section 4. An invented
attribution inside an authoritative-looking summary is more damaging than no summary, because a
reader has no signal that it was invented. **Every failure in this study was delivered with the same
fluent confidence as the best answer.** Tone cannot be used to separate them.

---

## 6. Trade-off analysis

**The trade-off accepted:** the alert text stays on local hardware and the workflow costs nothing
per request, in exchange for a model that cannot be trusted with judgment calls and requires human
review on every output.

| Dimension | What the test showed |
|---|---|
| Speed | Not a constraint. 1.67 s median, ~115 tok/s, no failures. Scored 4.50. |
| Output quality | Bimodal, not merely average. 4.86 on transformation, 1 on independent judgment. |
| Memory / hardware fit | 2.0 GB on disk becomes 5.55 GB resident, ~2.8x. Fit entirely in GPU/VRAM via unified memory, which produced the stable throughput. |
| Format reliability | Weakest structural property. 3 of 8 prompts drifted. Unusable in an automated pipeline without a validation layer. |
| Privacy and data control | Fully delivered. No alert text left the machine at any point. |
| Cost | Zero marginal cost after a one-time 2.0 GB download. |

**Did quantization matter?** Cannot be attributed. This study ran one level, Q4_K_M, so no observed
failure can be separated from the 3B parameter count. A quantization sweep is required to answer it,
and that is Option 3, outside this project's scope. The memory footprint above is specific to the
Q4_K_M build.

**Would a hosted API model still be better?** For part of the workflow, yes. P2 and P5 are exactly
the outputs where an error propagates into an operational decision, and a larger hosted model would
likely handle both correctly. But the privacy argument that motivated this evaluation applies most
strongly to the alert text itself, and it does not weaken because the local model underperformed.
The defensible answer is a split workflow — local model for drafting and translation of alert
content, a stronger model or a human for anything resembling a decision.

Deployment comparison: `results/deployment_tradeoff_table.csv`.

---

## 7. Limitations and what to test next

- One model, one quantization level, one machine, **one run per prompt**. Generation is stochastic,
  so these numbers describe observed behavior rather than a stable average. P2 might classify
  differently on a second run, which is itself an argument against relying on it for severity.
- Eight prompts, one domain. No claim is made about other tasks.
- Quality scores are a single reviewer's judgment against a rubric, not an inter-rater agreed score.
- No quantization sweep, so precision loss cannot be separated from model size as a cause of the
  accuracy failures.
- Not measured: long-context behavior, sustained or concurrent load, CPU-only performance on weaker
  hardware, or any security control around the deployment itself.

**Next tests before any real deployment:**

1. Repeat each prompt three times and report variance, prioritizing P2 — a severity classifier that
   is unstable across runs is disqualified regardless of its average.
2. Run Q8 against Q4_K_M on P4 and P8 to test whether precision explains any of the grounding
   failures.
3. Re-run P3, P7, and P8 with a stricter schema and a worked example, to separate format drift as a
   prompt-design problem from format drift as a model ceiling.
4. Test a larger local model (7B-8B class) on the same eight prompts to find where the judgment
   failures stop, and whether the hardware still supports it.
