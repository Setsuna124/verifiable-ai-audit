"""Generate conceptual diagrams (architecture and audit lifecycle) for report/slides."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT.parent / ".deps", ROOT.parent / ".pydeps"):
    if p.exists():
        sys.path.insert(0, str(p))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

for name in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC"):
    if any(name.lower() in f.name.lower() for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.sans-serif"] = [name]
        break
plt.rcParams["axes.unicode_minus"] = False

FIG = ROOT / "results" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
BLUE = "#2E74B5"
LIGHT = "#EAF1FB"
GREEN = "#27AE60"
RED = "#C0392B"
GREY = "#7F8C8D"


def box(ax, x, y, w, h, text, fc=LIGHT, ec=BLUE, fs=10, color="black"):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.02",
                       linewidth=1.4, facecolor=fc, edgecolor=ec)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=color)


def arrow(ax, p1, p2, text="", color=GREY, rad=0.0):
    a = FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=12, linewidth=1.4,
                        color=color, connectionstyle=f"arc3,rad={rad}")
    ax.add_patch(a)
    if text:
        ax.text((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 + 0.02, text,
                ha="center", va="bottom", fontsize=8, color=color)


def architecture():
    fig, ax = plt.subplots(figsize=(12.2, 6.8), dpi=170)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.text(0.5, 0.97, "圖 1  可驗證 AI 推理的許可鏈審計原型架構", ha="center", va="top", fontsize=15, fontweight="bold")

    # Left off-chain
    box(ax, 0.02, 0.54, 0.24, 0.32, "", fc="#F7FAFD")
    ax.text(0.14, 0.82, "離鏈層（Off-chain）", ha="center", fontsize=11, fontweight="bold", color=BLUE)
    box(ax, 0.035, 0.70, 0.21, 0.075, "模型權重、配置、量化參數", fs=8.5)
    box(ax, 0.035, 0.61, 0.21, 0.075, "完整證據：zk 證明 / TEE 報告", fs=8.5)
    box(ax, 0.035, 0.52, 0.21, 0.075, "原始輸入輸出、日誌、評測資料", fs=8.5)

    # Middle ledger
    box(ax, 0.31, 0.08, 0.39, 0.78, "", fc="#F4F8FD")
    ax.text(0.505, 0.83, "許可鏈層（Permissioned ledger）", ha="center", fontsize=11, fontweight="bold", color=BLUE)
    box(ax, 0.33, 0.69, 0.35, 0.085, "模型登記 Model Registry\n版本・模型根・狀態・發布者", fs=8.5)
    box(ax, 0.33, 0.58, 0.35, 0.085, "請求登記 Request Registry\n請求 ID・nonce・輸入承諾・claim", fs=8.5)
    box(ax, 0.33, 0.47, 0.35, 0.085, "證據登記 Evidence Registry\n摘要・範圍 coverage・儲存位置・驗證者", fs=8.5)
    box(ax, 0.33, 0.36, 0.35, 0.085, "驗證與狀態機\n角色・有效期・唯一性・狀態轉移", fs=8.5)
    box(ax, 0.33, 0.25, 0.35, 0.085, "區塊雜湊鏈 + 3 組織副本\n每個組織各自保存帳本與狀態", fs=8.5)
    box(ax, 0.33, 0.13, 0.35, 0.08, "撤銷 / 爭議 / 更正（追加事件）", fs=8.5)

    # Right actors
    box(ax, 0.76, 0.62, 0.22, 0.26, "", fc="#F7FAFD")
    ax.text(0.87, 0.85, "參與方（3 組織）", ha="center", fontsize=11, fontweight="bold", color=BLUE)
    box(ax, 0.78, 0.735, 0.18, 0.075, "ModelOrg\n發布者 / 服務商", fs=8.5)
    box(ax, 0.78, 0.645, 0.18, 0.075, "VerifierOrg\n獨立驗證者", fs=8.5)
    box(ax, 0.78, 0.555, 0.18, 0.075, "AuditOrg\n審計 / 治理", fs=8.5)

    # arrows
    arrow(ax, (0.245, 0.66), (0.33, 0.52), "摘要 / 承諾", rad=0.05)
    arrow(ax, (0.33, 0.44), (0.245, 0.58), "索引 / 回查", rad=0.05)
    arrow(ax, (0.78, 0.74), (0.68, 0.73), "簽章交易 / 背書", rad=0.05)
    arrow(ax, (0.68, 0.60), (0.78, 0.62), "狀態 / 審計", rad=0.05)

    # bottom note
    ax.text(0.5, 0.025, "信任邊界：簽章與雜湊鏈提供記錄完整性；證據正確性由適配器驗證。鏈上記錄一致 ≠ 離線計算正確。",
            ha="center", fontsize=9.5, color=RED)
    fig.tight_layout()
    fig.savefig(FIG / "fig_architecture.png", bbox_inches="tight")
    plt.close(fig)


def state_machine():
    fig, ax = plt.subplots(figsize=(12.2, 3.7), dpi=170)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.text(0.5, 0.96, "圖 2  請求的審計狀態機（Request lifecycle）", ha="center", va="top", fontsize=14, fontweight="bold")
    states = [("CREATED", 0.06), ("OUTPUT_COMMITTED", 0.29), ("EVIDENCE_SUBMITTED", 0.52),
              ("VERIFIED", 0.77), ("REJECTED", 0.77)]
    for name, x in states[:3]:
        box(ax, x, 0.46, 0.17, 0.14, name, fs=9)
    box(ax, 0.74, 0.62, 0.16, 0.14, "VERIFIED", fc="#DDF2E4", ec=GREEN, fs=10)
    box(ax, 0.74, 0.28, 0.16, 0.14, "REJECTED", fc="#FBE4E0", ec=RED, fs=10)
    for i in range(2):
        arrow(ax, (states[i][1] + 0.17, 0.53), (states[i + 1][1], 0.53))
    arrow(ax, (0.69, 0.53), (0.74, 0.69), "", color=GREEN, rad=-0.05)
    arrow(ax, (0.69, 0.53), (0.74, 0.35), "", color=RED, rad=0.05)
    labels = [("創建請求", 0.16), ("提交輸出承諾", 0.39), ("提交證據", 0.62)]
    for text, x in labels:
        ax.text(x, 0.39, text, ha="center", fontsize=8.5, color=GREY)
    ax.text(0.80, 0.78, "證據驗證通過", ha="center", fontsize=8.5, color=GREEN)
    ax.text(0.80, 0.22, "證據驗證失敗", ha="center", fontsize=8.5, color=RED)
    ax.text(0.5, 0.06, "任何一步都不可跳過；VERIFIED / REJECTED 為終止狀態，撤銷與更正只能追加事件。",
            ha="center", fontsize=9.5, color=BLUE)
    fig.tight_layout()
    fig.savefig(FIG / "fig_state_machine.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    architecture()
    state_machine()
    print("diagrams generated")
