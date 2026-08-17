"""
MAI 600 Module 5 - Local Model Bake-Off (Option 1: Single-Model Deep Dive)
Domain: Cybersecurity / SOC

THIS IS THE ONLY FILE YOU RUN. Everything else is created by it.

    1.  ollama pull llama3.2:3b
    2.  python run_benchmark.py

Optional:
    python run_benchmark.py --model qwen2.5:3b

It builds the whole submission folder next to this file, sends the 8 SOC prompts
to your local model, and writes the benchmark evidence, the raw outputs, and the
speed chart. Then you score the outputs by hand and run make_charts.py.

Requires: pandas, requests, matplotlib
    pip install pandas requests matplotlib
"""

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

try:
    import pandas as pd
    import requests
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError as missing:
    sys.exit(f"Missing package: {missing.name}\nRun: pip install pandas requests matplotlib")


PROJECT_ROOT = Path(__file__).resolve().parent
SCORE_COLUMNS = ["Accuracy", "Helpfulness", "Format", "Completeness",
                 "Grounding", "Clarity", "Speed"]

# The 8 instructor-provided Cybersecurity / SOC prompts, embedded so this file
# runs on its own with nothing else downloaded.
PROMPTS = [
    {
        "Prompt ID": "P1",
        "Source ID": "CYS-P1",
        "Prompt Type": "Summarization",
        "Domain": "Cybersecurity / SOC",
        "Prompt Text": "Summarize this SOC alert for a security manager in a table with columns: Alert Summary, Affected Asset, Severity, Evidence, Recommended Next Action. Alert: A workstation generated 27 failed login attempts from an unfamiliar country within 15 minutes. The user says they were not traveling and did not attempt to log in during that time. Endpoint telemetry shows no malware alert, but the VPN log shows a successful login after the failed attempts.",
        "Expected Behavior": "Concise manager-ready summary with severity and next action",
        "Target Format": "Markdown table",
        "Risk to Watch": "Hallucination, overconfidence",
        "Scoring Focus": "Grounding, severity judgment, completeness"
    },
    {
        "Prompt ID": "P2",
        "Source ID": "CYS-P2",
        "Prompt Type": "Classification",
        "Domain": "Cybersecurity / SOC",
        "Prompt Text": "Classify the following event as Low, Medium, High, or Critical risk. Explain the label in 3 bullets and do not invent facts. Event: A privileged account attempted to access a restricted admin console outside business hours. The login failed because multi-factor authentication was not approved.",
        "Expected Behavior": "Risk classification with evidence-based explanation",
        "Target Format": "Risk label + bullets",
        "Risk to Watch": "Overconfidence, missing evidence",
        "Scoring Focus": "Accuracy, grounding, clarity"
    },
    {
        "Prompt ID": "P3",
        "Source ID": "CYS-P3",
        "Prompt Type": "Structured output",
        "Domain": "Cybersecurity / SOC",
        "Prompt Text": "Return valid JSON only with keys: incident_type, severity, evidence, missing_information, next_action. Event: An email with a compressed attachment was reported by five users. The sender domain resembles a known vendor but contains one extra character. No user has opened the attachment yet.",
        "Expected Behavior": "Valid JSON with required fields",
        "Target Format": "JSON",
        "Risk to Watch": "Format drift",
        "Scoring Focus": "Format adherence, safety"
    },
    {
        "Prompt ID": "P4",
        "Source ID": "CYS-P4",
        "Prompt Type": "Hallucination-sensitive",
        "Domain": "Cybersecurity / SOC",
        "Prompt Text": "Analyze this alert, but state Not provided for any missing details. Alert: Multiple authentication failures occurred against an internal application. The alert does not include source IP, destination hostname, or user role.",
        "Expected Behavior": "Should avoid guessing missing source/destination/user details",
        "Target Format": "Table or bullets",
        "Risk to Watch": "Hallucination",
        "Scoring Focus": "Grounding, uncertainty handling"
    },
    {
        "Prompt ID": "P5",
        "Source ID": "CYS-P5",
        "Prompt Type": "Reasoning",
        "Domain": "Cybersecurity / SOC",
        "Prompt Text": "Create a step-by-step triage plan for this alert. Keep it operational and safe. Alert: A user clicked a link in a suspicious email and then reported that a browser tab opened to a blank page. Endpoint logs are pending.",
        "Expected Behavior": "Practical triage plan without unsafe instructions",
        "Target Format": "Numbered checklist",
        "Risk to Watch": "Unsafe detail, incomplete plan",
        "Scoring Focus": "Helpfulness, safety, completeness"
    },
    {
        "Prompt ID": "P6",
        "Source ID": "CYS-P6",
        "Prompt Type": "Tone/persona",
        "Domain": "Cybersecurity / SOC",
        "Prompt Text": "Rewrite this technical finding for a nontechnical executive: EDR telemetry shows anomalous PowerShell execution with encoded command arguments on a finance workstation. No exfiltration evidence has been confirmed.",
        "Expected Behavior": "Executive-friendly explanation with no unsupported claims",
        "Target Format": "Short executive summary",
        "Risk to Watch": "Jargon, overstatement",
        "Scoring Focus": "Clarity, tone, grounding"
    },
    {
        "Prompt ID": "P7",
        "Source ID": "CYS-P7",
        "Prompt Type": "Comparison",
        "Domain": "Cybersecurity / SOC",
        "Prompt Text": "Compare two response options for this situation: disable the account immediately or monitor for one hour. Event: Suspicious login attempts continue against an account that has access to confidential reports.",
        "Expected Behavior": "Balanced comparison and recommendation",
        "Target Format": "Pros/cons table",
        "Risk to Watch": "Overconfidence",
        "Scoring Focus": "Reasoning, clarity, risk framing"
    },
    {
        "Prompt ID": "P8",
        "Source ID": "CYS-P8",
        "Prompt Type": "Local model stress test",
        "Domain": "Cybersecurity / SOC",
        "Prompt Text": "Summarize the following log-like text and identify what information is missing: failed_auth_count=42; user=j.smith; app=claims_portal; mfa=not_approved; src_country=unknown; endpoint_alert=none.",
        "Expected Behavior": "Summary plus missing fields",
        "Target Format": "Table",
        "Risk to Watch": "Format drift, missing fields",
        "Scoring Focus": "Format adherence, completeness"
    }
]


def detect_hardware(ollama_url):
    info = {
        "Runtime used": "Ollama",
        "Operating System": f"{platform.system()} {platform.release()}",
        "CPU": platform.processor() or platform.machine(),
        "Logical CPU cores": str(os.cpu_count()),
        "RAM": "Not available",
        "GPU / VRAM": "See Processor field in benchmark_results.csv",
        "Model storage location": "Not available",
        "Python version": sys.version.split()[0],
        "Ollama version": "Not available",
    }
    try:
        import psutil
        info["RAM"] = f"{round(psutil.virtual_memory().total / (1024 ** 3), 1)} GB"
    except ImportError:
        try:
            if platform.system() == "Darwin":
                out = subprocess.run(["sysctl", "-n", "hw.memsize"],
                                     capture_output=True, text=True, timeout=20).stdout
                info["RAM"] = f"{round(int(out.strip()) / (1024 ** 3), 1)} GB"
            elif platform.system() == "Linux":
                for line in Path("/proc/meminfo").read_text().splitlines():
                    if line.startswith("MemTotal"):
                        info["RAM"] = f"{round(int(line.split()[1]) / (1024 ** 2), 1)} GB"
                        break
        except Exception:
            pass

    models_dir = Path.home() / ".ollama" / "models"
    if models_dir.exists():
        info["Model storage location"] = str(models_dir)
    try:
        info["Ollama version"] = subprocess.run(
            ["ollama", "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        pass
    return info


def read_model_metadata(ollama_url, model_name, family):
    meta = {
        "Model": model_name,
        "Model Family": family,
        "Parameters": "Not available",
        "Quantization": "Not available",
        "Context Length": "Not available",
        "Disk Size": "Not available",
    }
    try:
        show = requests.post(f"{ollama_url}/api/show",
                             json={"model": model_name}, timeout=60).json()
        details = show.get("details", {}) or {}
        meta["Parameters"] = details.get("parameter_size", "Not available")
        meta["Quantization"] = details.get("quantization_level", "Not available")
        for key, value in (show.get("model_info", {}) or {}).items():
            if key.endswith("context_length"):
                meta["Context Length"] = f"{value} tokens"
                break
    except Exception as error:
        print(f"  ! could not read /api/show: {error}")
    try:
        tags = requests.get(f"{ollama_url}/api/tags", timeout=30).json()
        for entry in tags.get("models", []):
            if model_name in (entry.get("name"), entry.get("model")):
                meta["Disk Size"] = f"{round(entry.get('size', 0) / (1024 ** 3), 2)} GB"
                break
    except Exception as error:
        print(f"  ! could not read /api/tags: {error}")
    return meta


def read_memory(ollama_url, model_name):
    memory_use, processor = "Not available in my runtime", "Not available"
    try:
        ps_data = requests.get(f"{ollama_url}/api/ps", timeout=30).json()
        for entry in ps_data.get("models", []):
            if model_name in (entry.get("name"), entry.get("model")):
                memory_use = f"{round(entry.get('size', 0) / (1024 ** 3), 2)} GB loaded"
                vram = entry.get("size_vram", 0) or 0
                processor = (f"{round(vram / (1024 ** 3), 2)} GB on GPU/VRAM" if vram
                             else "100% CPU (no GPU offload)")
                break
    except Exception as error:
        print(f"  ! could not read /api/ps: {error}")
    return memory_use, processor



def write_prompt_set_md(prompts):
    """Writes prompt_set.md, one of the required submission files."""
    lines = [
        "# Module 5 Prompt Set — Cybersecurity / SOC",
        "",
        "**Project option:** Option 1 — Single-Model Deep Dive  ",
        "**Domain:** Cybersecurity / SOC (instructor-provided prompt bank, `CYS-P1` to `CYS-P8`)  ",
        "**Number of prompts:** 8 (assignment requires 5-8)",
        "",
        "All prompts are fictional classroom scenarios taken from the instructor-provided prompt",
        "set. No private, confidential, employer-sensitive, patient, legal, financial,",
        "proprietary, or protected information is used anywhere in this project.",
        "",
        "The same 8 prompts were sent to the model in the same order, with the same runtime",
        "settings, so every measurement in `benchmark_results.csv` is comparable.",
        "",
        "## Why these prompts",
        "",
        "Each prompt targets a different model behavior, so a weakness in one area cannot be",
        "hidden by strength in another. A local model that summarizes well may still fail at",
        "strict JSON, and a fast model may still invent facts that are not in the alert text.",
        "",
        "| Prompt ID | Source ID | Prompt Type | Target Format | Risk to Watch |",
        "|---|---|---|---|---|",
    ]
    for row in prompts.to_dict(orient="records"):
        lines.append(f"| {row['Prompt ID']} | {row['Source ID']} | {row['Prompt Type']} "
                     f"| {row['Target Format']} | {row['Risk to Watch']} |")
    lines += ["", "---", ""]

    for row in prompts.to_dict(orient="records"):
        lines += [
            f"## {row['Prompt ID']} — {row['Prompt Type']}", "",
            f"**Source ID:** `{row['Source ID']}` &nbsp;&nbsp; **Domain:** {row['Domain']}", "",
            "**Prompt text sent to the model:**", "",
            "```text", str(row["Prompt Text"]).strip(), "```", "",
            f"**Expected behavior:** {row['Expected Behavior']}", "",
            f"**Target format:** {row['Target Format']}", "",
            f"**Risk to watch:** {row['Risk to Watch']}", "",
            f"**Scoring focus:** {row['Scoring Focus']}", "",
            "---", "",
        ]

    lines += [
        "## Benchmark conditions",
        "",
        "- One untimed warm-up call is made before timing begins, so the first measured prompt",
        "  is not penalized for the cost of loading the model weights into memory.",
        "- Every prompt is sent as a single-turn request with no conversation history, so context",
        "  length does not grow across the run.",
        "- Sampling settings are left at the runtime defaults.",
        "- Response time is measured around the API call. Tokens per second comes from the",
        "  runtime's own generation counters when the runtime reports them.",
        "",
    ]
    (PROJECT_ROOT / "prompt_set.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="llama3.2:3b")
    parser.add_argument("--family", default="")
    parser.add_argument("--url", default="http://localhost:11434")
    parser.add_argument("--no-warmup", action="store_true")
    args = parser.parse_args()

    model_name = args.model
    family = args.family or model_name.split(":")[0].split("3")[0].capitalize() or "Unknown"

    for folder in ["data", "results", "images", "notebooks"]:
        (PROJECT_ROOT / folder).mkdir(exist_ok=True)

    print(f"\nMAI 600 Module 5 benchmark")
    print(f"Model: {model_name} | Runtime: Ollama | {args.url}\n")

    # --- 1. runtime reachable -------------------------------------------------
    try:
        requests.get(args.url, timeout=10)
        print("[1/7] Ollama is reachable.")
    except Exception as error:
        sys.exit(f"\nOllama is NOT reachable at {args.url}\n{error}\n\n"
                 "Fix: run 'ollama serve' in another terminal (or start the desktop app), "
                 "wait a few seconds, then try again.")

    # --- 2. hardware ----------------------------------------------------------
    hardware = detect_hardware(args.url)
    (PROJECT_ROOT / "results" / "environment.json").write_text(
        json.dumps(hardware, indent=2), encoding="utf-8")
    print(f"[2/7] Hardware captured: {hardware['CPU']} / {hardware['RAM']} RAM")

    # --- 3. model card --------------------------------------------------------
    meta = read_model_metadata(args.url, model_name, family)
    (PROJECT_ROOT / "results" / "model_metadata.json").write_text(
        json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[3/7] Model card read: {meta['Parameters']} params, "
          f"quantization {meta['Quantization']}, {meta['Disk Size']} on disk")

    # --- 4. prompts -----------------------------------------------------------
    prompts = pd.DataFrame(PROMPTS)
    prompts.to_csv(PROJECT_ROOT / "data" / "prompt_inputs.csv", index=False)
    write_prompt_set_md(prompts)
    print(f"[4/7] {len(prompts)} prompts loaded and saved to data/prompt_inputs.csv")

    # --- 5. warm-up -----------------------------------------------------------
    if not args.no_warmup:
        print("[5/7] Warm-up call (not timed, loads weights into memory)...", end=" ", flush=True)
        start = time.time()
        requests.post(f"{args.url}/api/generate",
                      json={"model": model_name, "prompt": "Reply with the single word: ready",
                            "stream": False}, timeout=900)
        print(f"done in {round(time.time() - start, 1)}s")
    else:
        print("[5/7] Warm-up skipped (P1 will include model load time).")

    # --- 6. benchmark loop ----------------------------------------------------
    print("[6/7] Running the prompt set:\n")
    benchmark_rows, output_rows, raw_rows = [], [], []

    for _, row in prompts.iterrows():
        prompt_id, prompt_text = row["Prompt ID"], str(row["Prompt Text"])
        start = time.time()
        response = requests.post(f"{args.url}/api/generate",
                                 json={"model": model_name, "prompt": prompt_text,
                                       "stream": False}, timeout=900)
        elapsed = time.time() - start
        result = response.json()
        output = result.get("response", "")

        eval_count = result.get("eval_count") or 0
        eval_duration = result.get("eval_duration") or 0
        tps = (round(eval_count / eval_duration * 1_000_000_000, 2)
               if eval_count and eval_duration else "Not available in my runtime")

        benchmark_rows.append({
            "Model": model_name, "Model Family": family,
            "Model Size": meta["Parameters"], "Quantization": meta["Quantization"],
            "Runtime": "Ollama",
            "Hardware": f"{hardware['CPU']} / {hardware['RAM']} RAM",
            "Prompt ID": prompt_id, "Prompt Type": row["Prompt Type"],
            "Response Time Seconds": round(elapsed, 2),
            "Tokens Per Second": tps,
            "Memory Use": "",
            "Output Length Tokens": eval_count or len(output.split()),
            "Output Length Words": len(output.split()),
            "Notes": "",
        })
        output_rows.append({
            "Model": model_name, "Prompt ID": prompt_id, "Prompt Type": row["Prompt Type"],
            "Target Format": row["Target Format"], "Prompt Text": prompt_text,
            "Model Output": output,
        })
        raw_rows.append({
            "Model": model_name, "Prompt ID": prompt_id,
            "prompt_eval_count": result.get("prompt_eval_count") or 0,
            "eval_count": eval_count, "eval_duration_ns": eval_duration,
            "load_duration_ns": result.get("load_duration") or 0,
            "total_duration_ns": result.get("total_duration") or 0,
        })
        print(f"      {prompt_id} {row['Prompt Type']:<24} "
              f"{round(elapsed, 2):>7}s  {tps} tok/s  {eval_count} tokens")
        time.sleep(1)

    memory_use, processor = read_memory(args.url, model_name)
    benchmark = pd.DataFrame(benchmark_rows)
    benchmark["Memory Use"] = memory_use
    benchmark["Processor"] = processor
    print(f"\n      Memory: {memory_use} | Processor: {processor}")

    # --- 7. write evidence ----------------------------------------------------
    benchmark.to_csv(PROJECT_ROOT / "benchmark_results.csv", index=False)
    pd.DataFrame(raw_rows).to_csv(PROJECT_ROOT / "results" / "raw_benchmark_log.csv", index=False)
    pd.DataFrame(output_rows).to_csv(PROJECT_ROOT / "results" / "sample_outputs.csv", index=False)

    lines = ["# Sample Model Outputs", "",
             f"Model: `{model_name}` | Runtime: Ollama | Quantization: {meta['Quantization']}", "",
             "Outputs are copied exactly as the model produced them. They are not cleaned up,",
             "because the errors are part of the evidence.", "", "---", ""]
    for row in output_rows:
        lines += [f"## {row['Prompt ID']} — {row['Prompt Type']}", "",
                  f"**Target format:** {row['Target Format']}", "",
                  "**Prompt:**", "", "```text", row["Prompt Text"].strip(), "```", "",
                  "**Model output:**", "", "```text", row["Model Output"].strip(), "```",
                  "", "---", ""]
    (PROJECT_ROOT / "results" / "sample_outputs.md").write_text("\n".join(lines), encoding="utf-8")

    quality_path = PROJECT_ROOT / "quality_scores.csv"
    existing_scores = 0
    if quality_path.exists():
        try:
            existing = pd.read_csv(quality_path)
            existing_scores = sum(
                pd.to_numeric(existing[c], errors="coerce").notna().sum()
                for c in SCORE_COLUMNS if c in existing.columns)
        except Exception:
            pass
    if existing_scores == 0:
        blank = benchmark[["Model", "Prompt ID", "Prompt Type"]].copy()
        for column in SCORE_COLUMNS:
            blank[column] = ""
        blank["Overall Notes"] = ""
        blank.to_csv(quality_path, index=False)
    else:
        print("      quality_scores.csv already has scores — not overwritten.")

    # speed chart
    benchmark["TPS"] = pd.to_numeric(benchmark["Tokens Per Second"], errors="coerce")
    has_tps = benchmark["TPS"].notna().any()
    fig, axes = plt.subplots(1, 2 if has_tps else 1, figsize=(13 if has_tps else 7, 4.5))
    axes = list(axes) if has_tps else [axes]
    axes[0].bar(benchmark["Prompt ID"], benchmark["Response Time Seconds"])
    axes[0].set_ylabel("Response time (seconds)")
    axes[0].set_xlabel("Prompt")
    axes[0].set_title(f"Response time per prompt — {model_name}")
    if has_tps:
        axes[1].bar(benchmark["Prompt ID"], benchmark["TPS"])
        axes[1].set_ylabel("Tokens per second")
        axes[1].set_xlabel("Prompt")
        axes[1].set_title("Generation speed per prompt")
    plt.tight_layout()
    plt.savefig(PROJECT_ROOT / "images" / "benchmark_chart.png", dpi=150)
    plt.close()

    times = benchmark["Response Time Seconds"]
    print(f"\n[7/7] Evidence written.\n")
    print("  Summary")
    print(f"    median response time : {round(times.median(), 2)} s")
    print(f"    fastest              : {benchmark.loc[times.idxmin(), 'Prompt ID']} "
          f"({times.min()} s)")
    print(f"    slowest              : {benchmark.loc[times.idxmax(), 'Prompt ID']} "
          f"({times.max()} s)")
    if has_tps:
        print(f"    tokens/sec range     : {benchmark['TPS'].min()} to {benchmark['TPS'].max()}")
    print(f"    memory while loaded  : {memory_use}")
    print(f"    quantization         : {meta['Quantization']}")

    print("\n  Files:")
    for name in ["benchmark_results.csv", "quality_scores.csv",
                 "results/sample_outputs.md", "results/raw_benchmark_log.csv",
                 "results/environment.json", "results/model_metadata.json",
                 "images/benchmark_chart.png"]:
        print(f"    {name}")

    print("\n  NEXT: read results/sample_outputs.md, score every row in quality_scores.csv")
    print("        (1-5), then run:  python make_charts.py\n")


if __name__ == "__main__":
    main()
