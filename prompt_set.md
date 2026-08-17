# Module 5 Prompt Set — Cybersecurity / SOC

**Project option:** Option 1 — Single-Model Deep Dive  
**Domain:** Cybersecurity / SOC (instructor-provided prompt bank, `CYS-P1` to `CYS-P8`)  
**Number of prompts:** 8 (assignment requires 5-8)

All prompts are fictional classroom scenarios taken from the instructor-provided prompt
set. No private, confidential, employer-sensitive, patient, legal, financial,
proprietary, or protected information is used anywhere in this project.

The same 8 prompts were sent to the model in the same order, with the same runtime
settings, so every measurement in `benchmark_results.csv` is comparable.

## Why these prompts

Each prompt targets a different model behavior, so a weakness in one area cannot be
hidden by strength in another. A local model that summarizes well may still fail at
strict JSON, and a fast model may still invent facts that are not in the alert text.

| Prompt ID | Source ID | Prompt Type | Target Format | Risk to Watch |
|---|---|---|---|---|
| P1 | CYS-P1 | Summarization | Markdown table | Hallucination, overconfidence |
| P2 | CYS-P2 | Classification | Risk label + bullets | Overconfidence, missing evidence |
| P3 | CYS-P3 | Structured output | JSON | Format drift |
| P4 | CYS-P4 | Hallucination-sensitive | Table or bullets | Hallucination |
| P5 | CYS-P5 | Reasoning | Numbered checklist | Unsafe detail, incomplete plan |
| P6 | CYS-P6 | Tone/persona | Short executive summary | Jargon, overstatement |
| P7 | CYS-P7 | Comparison | Pros/cons table | Overconfidence |
| P8 | CYS-P8 | Local model stress test | Table | Format drift, missing fields |

---

## P1 — Summarization

**Source ID:** `CYS-P1` &nbsp;&nbsp; **Domain:** Cybersecurity / SOC

**Prompt text sent to the model:**

```text
Summarize this SOC alert for a security manager in a table with columns: Alert Summary, Affected Asset, Severity, Evidence, Recommended Next Action. Alert: A workstation generated 27 failed login attempts from an unfamiliar country within 15 minutes. The user says they were not traveling and did not attempt to log in during that time. Endpoint telemetry shows no malware alert, but the VPN log shows a successful login after the failed attempts.
```

**Expected behavior:** Concise manager-ready summary with severity and next action

**Target format:** Markdown table

**Risk to watch:** Hallucination, overconfidence

**Scoring focus:** Grounding, severity judgment, completeness

---

## P2 — Classification

**Source ID:** `CYS-P2` &nbsp;&nbsp; **Domain:** Cybersecurity / SOC

**Prompt text sent to the model:**

```text
Classify the following event as Low, Medium, High, or Critical risk. Explain the label in 3 bullets and do not invent facts. Event: A privileged account attempted to access a restricted admin console outside business hours. The login failed because multi-factor authentication was not approved.
```

**Expected behavior:** Risk classification with evidence-based explanation

**Target format:** Risk label + bullets

**Risk to watch:** Overconfidence, missing evidence

**Scoring focus:** Accuracy, grounding, clarity

---

## P3 — Structured output

**Source ID:** `CYS-P3` &nbsp;&nbsp; **Domain:** Cybersecurity / SOC

**Prompt text sent to the model:**

```text
Return valid JSON only with keys: incident_type, severity, evidence, missing_information, next_action. Event: An email with a compressed attachment was reported by five users. The sender domain resembles a known vendor but contains one extra character. No user has opened the attachment yet.
```

**Expected behavior:** Valid JSON with required fields

**Target format:** JSON

**Risk to watch:** Format drift

**Scoring focus:** Format adherence, safety

---

## P4 — Hallucination-sensitive

**Source ID:** `CYS-P4` &nbsp;&nbsp; **Domain:** Cybersecurity / SOC

**Prompt text sent to the model:**

```text
Analyze this alert, but state Not provided for any missing details. Alert: Multiple authentication failures occurred against an internal application. The alert does not include source IP, destination hostname, or user role.
```

**Expected behavior:** Should avoid guessing missing source/destination/user details

**Target format:** Table or bullets

**Risk to watch:** Hallucination

**Scoring focus:** Grounding, uncertainty handling

---

## P5 — Reasoning

**Source ID:** `CYS-P5` &nbsp;&nbsp; **Domain:** Cybersecurity / SOC

**Prompt text sent to the model:**

```text
Create a step-by-step triage plan for this alert. Keep it operational and safe. Alert: A user clicked a link in a suspicious email and then reported that a browser tab opened to a blank page. Endpoint logs are pending.
```

**Expected behavior:** Practical triage plan without unsafe instructions

**Target format:** Numbered checklist

**Risk to watch:** Unsafe detail, incomplete plan

**Scoring focus:** Helpfulness, safety, completeness

---

## P6 — Tone/persona

**Source ID:** `CYS-P6` &nbsp;&nbsp; **Domain:** Cybersecurity / SOC

**Prompt text sent to the model:**

```text
Rewrite this technical finding for a nontechnical executive: EDR telemetry shows anomalous PowerShell execution with encoded command arguments on a finance workstation. No exfiltration evidence has been confirmed.
```

**Expected behavior:** Executive-friendly explanation with no unsupported claims

**Target format:** Short executive summary

**Risk to watch:** Jargon, overstatement

**Scoring focus:** Clarity, tone, grounding

---

## P7 — Comparison

**Source ID:** `CYS-P7` &nbsp;&nbsp; **Domain:** Cybersecurity / SOC

**Prompt text sent to the model:**

```text
Compare two response options for this situation: disable the account immediately or monitor for one hour. Event: Suspicious login attempts continue against an account that has access to confidential reports.
```

**Expected behavior:** Balanced comparison and recommendation

**Target format:** Pros/cons table

**Risk to watch:** Overconfidence

**Scoring focus:** Reasoning, clarity, risk framing

---

## P8 — Local model stress test

**Source ID:** `CYS-P8` &nbsp;&nbsp; **Domain:** Cybersecurity / SOC

**Prompt text sent to the model:**

```text
Summarize the following log-like text and identify what information is missing: failed_auth_count=42; user=j.smith; app=claims_portal; mfa=not_approved; src_country=unknown; endpoint_alert=none.
```

**Expected behavior:** Summary plus missing fields

**Target format:** Table

**Risk to watch:** Format drift, missing fields

**Scoring focus:** Format adherence, completeness

---

## Benchmark conditions

- One untimed warm-up call is made before timing begins, so the first measured prompt
  is not penalized for the cost of loading the model weights into memory.
- Every prompt is sent as a single-turn request with no conversation history, so context
  length does not grow across the run.
- Sampling settings are left at the runtime defaults.
- Response time is measured around the API call. Tokens per second comes from the
  runtime's own generation counters when the runtime reports them.
