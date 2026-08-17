"""
MAI 600 Module 5 - build the quality chart and print the numbers for the memo.

Run this AFTER filling in quality_scores.csv by hand.

    python make_charts.py
"""

import sys
from pathlib import Path

try:
    import pandas as pd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError as missing:
    sys.exit(f"Missing package: {missing.name}\nRun: pip install pandas matplotlib")

PROJECT_ROOT = Path(__file__).resolve().parent
SCORE_COLUMNS = ["Accuracy", "Helpfulness", "Format", "Completeness",
                 "Grounding", "Clarity", "Speed"]

quality = pd.read_csv(PROJECT_ROOT / "quality_scores.csv")
for column in SCORE_COLUMNS:
    quality[column] = pd.to_numeric(quality[column], errors="coerce")

if quality[SCORE_COLUMNS].isna().all().all():
    sys.exit("quality_scores.csv is still empty.\n"
             "Read results/sample_outputs.md, score every row 1-5, then run this again.")

missing_cells = quality[SCORE_COLUMNS].isna().sum().sum()
if missing_cells:
    print(f"Warning: {missing_cells} score cells are still blank. "
          f"Averages below ignore them.\n")

criterion_means = quality[SCORE_COLUMNS].mean()
quality["Average"] = quality[SCORE_COLUMNS].mean(axis=1)

fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
axes[0].bar(criterion_means.index, criterion_means.values)
axes[0].set_ylim(0, 5)
axes[0].set_ylabel("Average score (1-5)")
axes[0].set_title("Average score by criterion")
axes[0].tick_params(axis="x", rotation=30)
axes[1].bar(quality["Prompt ID"], quality["Average"])
axes[1].set_ylim(0, 5)
axes[1].set_ylabel("Average score (1-5)")
axes[1].set_xlabel("Prompt")
axes[1].set_title("Average score by prompt")
plt.tight_layout()
plt.savefig(PROJECT_ROOT / "images" / "quality_chart.png", dpi=150)
plt.close()

print("Saved images/quality_chart.png\n")
print("Paste these into model_selection_memo.md, section 5:\n")
print("| Criterion | Average score |")
print("|---|---:|")
for name, value in criterion_means.items():
    print(f"| {name} | {round(value, 2)} |")

print(f"\nOverall average: {round(quality['Average'].mean(), 2)}")
print("\nWeakest criteria (discuss these in the trade-off section):")
print(criterion_means.sort_values().head(3).round(2).to_string())
print("\nWeakest prompts:")
print(quality.nsmallest(3, "Average")[["Prompt ID", "Prompt Type", "Average"]]
      .round(2).to_string(index=False))
print("\nStrongest prompts:")
print(quality.nlargest(3, "Average")[["Prompt ID", "Prompt Type", "Average"]]
      .round(2).to_string(index=False))
