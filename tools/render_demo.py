"""Regenerate the README analytical preview (optional: install matplotlib)."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

root = Path(__file__).resolve().parents[1]
d = pd.read_csv(root / "demo/FinancialData.csv")
fig = plt.figure(figsize=(15, 9), facecolor="#f1f5f9")
gs = fig.add_gridspec(3, 2, height_ratios=[0.22, 1, 1], hspace=.42, wspace=.27,
                      left=.085, right=.955, top=.90, bottom=.12)
fig.text(.065, .96, "Financial Market BI | Technical analysis", fontsize=23,
         fontweight="bold", color="#18334a")
fig.text(.065, .925, "SYNTHETIC DEMO • 240 fictional hourly observations • 207 classified • 33 warm-up",
         fontsize=12, color="#586e80")
k = fig.add_subplot(gs[0, :])
k.axis("off")
counts = d.Market_Trend.value_counts()
for i, (label, value) in enumerate([("Observations", len(d)), ("Bullish", counts["Bullish"]),
                                     ("Bearish", counts["Bearish"]), ("Neutral", counts["Neutral"])]):
    x = .02 + i * .25
    k.text(x, .72, label, fontsize=11, color="#586e80", transform=k.transAxes)
    k.text(x, .05, str(value), fontsize=23, color="#18334a", fontweight="bold", transform=k.transAxes)
axes = [fig.add_subplot(gs[i, j]) for i in [1, 2] for j in [0, 1]]
for ax in axes:
    ax.set_facecolor("white")
    ax.grid(axis="y", alpha=.18)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(labelsize=9, colors="#586e80")
ax1, ax2, ax3, ax4 = axes
x = range(len(d))
ax1.plot(x, d.Close, lw=2, color="#246a7d")
ax1.fill_between(x, d.Low, d.High, color="#8ec8d6", alpha=.3)
ax1.set_title("Fictional closing price and hourly range", loc="left", fontweight="bold")
ax1.set_ylabel("Synthetic USD")
ax2.plot(x, d.RSI_14, color="#246a7d", lw=1.6)
for v in [30, 70]:
    ax2.axhline(v, color="#c0392b", ls="--", lw=1)
ax2.set_ylim(0, 100)
ax2.set_title("Wilder RSI-14", loc="left", fontweight="bold")
ax3.bar(x, d.MACD_Histogram, color=["#2e7d32" if a > 0 else "#c0392b" for a in d.MACD_Histogram], alpha=.45)
ax3.plot(x, d.MACD, color="#246a7d", label="MACD")
ax3.plot(x, d.MACD_Signal, color="#e08a2c", label="Signal")
ax3.legend(frameon=False, fontsize=9)
ax3.set_title("MACD (12, 26, 9)", loc="left", fontweight="bold")
labels = ["Bearish", "Bullish", "Neutral"]
values = [counts[label] for label in labels]
ax4.barh(labels, values, color=["#c0392b", "#2e7d32", "#8798aa"])
ax4.invert_yaxis()
ax4.set_title("Trend classes (excluding warm-up)", loc="left", fontweight="bold")
for i, v in enumerate(values):
    ax4.text(v + 1, i, str(v), va="center", fontsize=11)
ax4.set_xlim(0, max(values) + 12)
for ax in [ax1, ax2, ax3]:
    ax.set_xlabel("Hourly observation index")
fig.text(.065, .025, "Generated from the included demo CSV, not a screenshot of a live market or Power BI.",
         fontsize=10, color="#586e80")
fig.savefig(root / "docs/demo-results.png", dpi=150, facecolor=fig.get_facecolor())
