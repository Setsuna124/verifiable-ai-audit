# -*- coding: utf-8 -*-
"""Build the course presentation from the report's final figures and numbers."""
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

PROJECT = Path(r"E:\Blockchain\audit_project")
FIG = PROJECT / "results" / "figures"
OUT = PROJECT / "deliverables" / "可验证AI推理审计_答辩.pptx"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)

BLUE = RGBColor(0x2E, 0x74, 0xB5)
DARK = RGBColor(0x1F, 0x29, 0x37)
GREY = RGBColor(0x5B, 0x67, 0x7A)
LIGHT = RGBColor(0xEA, 0xF1, 0xFB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREEN = RGBColor(0x27, 0xAE, 0x60)
RED = RGBColor(0xC0, 0x39, 0x2B)
FONT = "Microsoft YaHei"


def set_run(run, size, bold=False, color=DARK, font=FONT):
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color


def add_textbox(slide, x, y, w, h, text, size=18, bold=False, color=DARK,
                align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, font=FONT):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    set_run(r, size, bold, color, font)
    return tb


def add_bullets(slide, x, y, w, h, items, size=19, color=DARK, spacing=8):
    """items: list of (level, text) or str."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    first = True
    for item in items:
        if isinstance(item, tuple):
            level, text = item
            level = int(level)
        else:
            level, text = 0, item
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.level = level
        p.space_after = Pt(spacing)
        p.line_spacing = 1.15
        prefix = "• " if level == 0 else "– "
        r = p.add_run()
        r.text = prefix + text
        set_run(r, size - 2 * level, False, color)
    return tb


def add_title(slide, title, subtitle=None):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(0.45), Inches(0.09), Inches(0.62))
    bar.fill.solid(); bar.fill.fore_color.rgb = BLUE; bar.line.fill.background()
    add_textbox(slide, 0.8, 0.36, 11.9, 0.8, title, size=28, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)
    if subtitle:
        add_textbox(slide, 0.82, 1.12, 11.8, 0.4, subtitle, size=14, color=GREY)


def add_footer(slide, page):
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(7.08), Inches(12.23), Inches(0.012))
    line.fill.solid(); line.fill.fore_color.rgb = RGBColor(0xD9, 0xE2, 0xF3); line.line.fill.background()
    add_textbox(slide, 0.55, 7.15, 9.0, 0.25, "許可鏈上的可驗證 AI 推理審計 ｜ vaudit 課程專題", size=9.5, color=GREY)
    add_textbox(slide, 11.6, 7.15, 1.18, 0.25, f"{page} / 12", size=9.5, color=GREY, align=PP_ALIGN.RIGHT)


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def blank_slide():
    return prs.slides.add_slide(prs.slide_layouts[6])


def add_picture_contain(slide, img_path, x, y, w, h, caption=None):
    from PIL import Image
    iw, ih = Image.open(img_path).size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    left = x + (w - pw) / 2
    top = y + (h - ph) / 2
    slide.shapes.add_picture(str(img_path), Inches(left), Inches(top), Inches(pw), Inches(ph))
    if caption:
        add_textbox(slide, x, y + h + 0.02, w, 0.3, caption, size=11, color=GREY, align=PP_ALIGN.CENTER)


def add_table(slide, x, y, w, h, data, col_widths=None, font_size=14, header_size=14):
    rows, cols = len(data), len(data[0])
    shape = slide.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(h))
    table = shape.table
    if col_widths:
        for i, cw in enumerate(col_widths):
            table.columns[i].width = Inches(cw)
    for ri, row in enumerate(data):
        for ci, val in enumerate(row):
            cell = table.cell(ri, ci)
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.04)
            cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = str(val)
            if ri == 0:
                set_run(r, header_size, True, WHITE)
                cell.fill.solid(); cell.fill.fore_color.rgb = BLUE
            else:
                set_run(r, font_size, False, DARK)
                cell.fill.solid()
                cell.fill.fore_color.rgb = LIGHT if ri % 2 == 0 else WHITE
    return table


# ---------------------------------------------------------------- Slide 1: title
s = blank_slide()
bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
bg.fill.solid(); bg.fill.fore_color.rgb = RGBColor(0xF5, 0xF9, 0xFE); bg.line.fill.background()
band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.22), prs.slide_height)
band.fill.solid(); band.fill.fore_color.rgb = BLUE; band.line.fill.background()
add_textbox(s, 0.9, 0.9, 11.4, 0.45, "區塊鏈與人工智能課程專題", size=18, bold=True, color=BLUE)
add_textbox(s, 0.9, 1.75, 11.6, 1.55, "許可鏈上的可驗證 AI 推理審計", size=42, bold=True, color=DARK)
add_textbox(s, 0.9, 3.35, 11.6, 0.6, "證據綁定、版本治理與生命週期", size=26, color=GREY)
rule = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.9), Inches(4.3), Inches(3.2), Inches(0.05))
rule.fill.solid(); rule.fill.fore_color.rgb = BLUE; rule.line.fill.background()
add_bullets(s, 0.9, 4.65, 11.3, 1.3, [
    "從文獻綜述延伸到可運行原型：許可鏈審計層 + 異質證據適配 + 攻擊實驗",
    "明確定位：Python 許可鏈模擬器；真實 Schnorr 教學證明；模擬 TEE 報告（非 Fabric／非 zkLLM）",
], size=17, color=GREY, spacing=6)
add_textbox(s, 0.9, 6.45, 11.6, 0.4, "2026 年 12 月 ｜ vaudit 專案", size=15, color=GREY)
add_notes(s, "開場：本專題把先前文獻綜述的缺口做成可運行原型與攻擊實驗。先講清楚定位：不是 Fabric、不是 zkLLM，是一個可檢查的許可鏈審計模擬器。")

# ---------------------------------------------------------------- Slide 2: problem
s = blank_slide()
add_title(s, "問題：可驗證 AI 推理的證據碎片化", "使用者只看到輸入與輸出；不同證據各自為政")
add_bullets(s, 0.8, 1.75, 7.0, 4.7, [
    "模型服務變更：替換模型、改量化／路由、改模板與採樣參數，輸出未必留下痕跡",
    "證據來源不同：zk 證明、TEE 報告、樂觀複核、統計／行為審計，覆蓋範圍與信任假設各異",
    "既有缺口：缺少一個把「模型版本—請求—證據—驗證結論—撤銷」綁定到同一審計聲明的機制",
    "核心提醒：鏈上記錄一致 ≠ 離線計算正確；只存 hash 不能證明神經網路算對",
], size=19, spacing=12)
box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.2), Inches(1.85), Inches(4.45), Inches(4.1))
box.fill.solid(); box.fill.fore_color.rgb = LIGHT; box.line.color.rgb = BLUE; box.line.width = Pt(1.2)
box.adjustments[0] = 0.08
add_textbox(s, 8.5, 2.08, 3.9, 0.4, "三個研究問題", size=19, bold=True, color=BLUE)
add_bullets(s, 8.5, 2.62, 3.9, 3.1, [
    ("0", "RQ1 設計：如何在許可鏈上表示模型、請求、證據與生命週期？"),
    ("0", "RQ2 安全：加入綁定、範圍、角色與狀態機，能否降低無效證據接受率？"),
    ("0", "RQ3 效能：小型原型的延遲與成本是多少？"),
], size=15, color=DARK, spacing=10)
add_footer(s, 2)
add_notes(s, "問題動機：模型服務不透明，且證據型態很多。研究問題三個：設計、安全、效能。強調核心提醒。")

# ---------------------------------------------------------------- Slide 3: contributions
s = blank_slide()
add_title(s, "本專題的定位與貢獻", "不是新的密碼學原語，而是可執行、可攻擊、可重複的審計層")
cards = [
    ("01", "證據聲明模型", "模型根、請求、輸入輸出承諾、覆蓋範圍、數值語義、環境、驗證者"),
    ("02", "許可鏈審計狀態機", "模型登記 → 請求 → 輸出承諾 → 證據 → 驗證／駁回；撤銷與更正追加事件"),
    ("03", "異質證據適配", "zk_linear（真實 Schnorr，但只證線性關係）＋ tee_attestation_sim（模擬）"),
    ("04", "可重複攻擊基準", "11 個攻擊情境、3 種 baseline、7 項消融、200 次效能測試、14 個測試"),
]
for i, (num, title, desc) in enumerate(cards):
    x = 0.8 + (i % 2) * 6.15
    y = 1.75 + (i // 2) * 2.45
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(5.75), Inches(2.1))
    box.fill.solid(); box.fill.fore_color.rgb = LIGHT; box.line.color.rgb = RGBColor(0xC9, 0xDC, 0xF2); box.line.width = Pt(1)
    box.adjustments[0] = 0.08
    add_textbox(s, x + 0.25, y + 0.16, 0.8, 0.5, num, size=22, bold=True, color=BLUE)
    add_textbox(s, x + 1.0, y + 0.2, 4.5, 0.45, title, size=18, bold=True, color=DARK)
    add_textbox(s, x + 0.28, y + 0.82, 5.15, 1.15, desc, size=14, color=GREY)
add_footer(s, 3)
add_notes(s, "四個貢獻：證據聲明模型、審計狀態機、異質證據適配、可重複攻擊基準。提醒：zk 是教學證明、TEE 是模擬。")

# ---------------------------------------------------------------- Slide 4: architecture
s = blank_slide()
add_title(s, "系統架構：三層分工、三方參與", "鏈上只存摘要、索引與狀態；完整證據留在鏈下")
add_picture_contain(s, FIG / "fig_architecture.png", 0.6, 1.42, 12.1, 5.45)
add_footer(s, 4)
add_notes(s, "架構圖：離鏈層、許可鏈層、三方參與。ModelOrg 發布與服務；VerifierOrg 驗證；AuditOrg 治理與背書。強調鏈上只存摘要，鏈下存完整證據。")

# ---------------------------------------------------------------- Slide 5: state machine
s = blank_slide()
add_title(s, "審計狀態機：每一步都不可跳過", "把「結果已返回」與「證據已驗證」明確分開")
add_picture_contain(s, FIG / "fig_state_machine.png", 0.55, 1.55, 12.25, 3.35)
add_bullets(s, 0.8, 5.1, 11.8, 1.6, [
    "CREATED → OUTPUT_COMMITTED → EVIDENCE_SUBMITTED → VERIFIED / REJECTED",
    "VERIFIED / REJECTED 為終止狀態；駁回後不能翻案；撤銷以追加事件記錄、保留歷史",
], size=18, spacing=8)
add_footer(s, 5)
add_notes(s, "狀態機五個節點。任何一步都不能跳過；撤銷不刪歷史。這是把審計生命週期變成可執行規則的核心。")

# ---------------------------------------------------------------- Slide 6: evidence + boundaries
s = blank_slide()
add_title(s, "異質證據與明確的信任邊界", "兩條適配器走同一套審計流程，但證據強度不同")
data = [
    ["適配器", "證明什麼", "真實性", "限制"],
    ["zk_linear", "y = w·x + b 的線性關係（有限域 Schnorr）", "真實密碼學證明", "只證一條線性關係；非 zkLLM"],
    ["tee_attestation_sim", "模擬 TEE 報告，綁定請求、模型根與承諾", "Ed25519 簽章是真的", "硬體隔離是模擬；不代表硬體安全"],
]
add_table(s, 0.7, 1.7, 11.95, 1.95, data, col_widths=[2.1, 4.2, 2.2, 3.45], font_size=13, header_size=13)
add_bullets(s, 0.8, 4.05, 11.8, 2.3, [
    "證據聲明欄位：model_root、input/output commitment、coverage、numeric_semantics、environment、verifier",
    "範圍檢查：forward_only 與 full_generation 分開；只證前向的證據不能用來宣稱完整生成",
    "許可鏈層是 Python 三組織模擬器：Ed25519 簽章、背書、雜湊鏈、三份副本——不是 Hyperledger Fabric",
], size=17, spacing=10)
add_footer(s, 6)
add_notes(s, "這頁是最重要的邊界聲明：zk_linear 是真證明但只證線性關係；TEE 是模擬；許可鏈是模擬器。不冒充 Fabric 或 zkLLM。")

# ---------------------------------------------------------------- Slide 7: experiment design
s = blank_slide()
add_title(s, "實驗設計：三種 baseline、11 個攻擊、7 項消融", "每個攻擊情境重複 20 次，共 660 筆攻擊測試")
data = [
    ["方案", "設定", "用途"],
    ["B0 僅存證", "只驗簽章、附加紀錄；無 schema／綁定／角色／狀態機", "代表「把 hash 放上鏈」"],
    ["B1 中心化政策", "保留綁定、範圍、有效期、狀態機；關閉角色強制與治理背書", "隔離許可鏈角色與治理的價值"],
    ["B2 完整方案", "所有檢查啟用：多方背書、驗證者角色、終止狀態保護", "本文方案"],
]
add_table(s, 0.7, 1.7, 11.95, 2.45, data, col_widths=[2.0, 6.2, 3.75], font_size=13, header_size=13)
add_bullets(s, 0.8, 4.45, 11.8, 2.1, [
    "攻擊：模型版本錯配、重放、重複證據 ID、範圍不符、未授權驗證者、已撤銷版本、摘要不符、跳過狀態、駁回後翻案、缺少治理背書、輸出承諾不符",
    "指標：無效證據接受率 IAR、正常請求通過率、延遲（平均／中位／P95／P99）、消融是否得逞",
    "B0 實際執行 HashOnlyLedger；B1 與 B2 共用同一程式與政策開關，避免實作差異",
], size=15, spacing=7)
add_footer(s, 7)
add_notes(s, "實驗設計：B0、B1、B2 與 11 個攻擊。B0 真的跑簽章紀錄，不是寫死結果。20 次重複用於確認沒有隨機性差異。")

# ---------------------------------------------------------------- Slide 8: IAR result
s = blank_slide()
add_title(s, "結果 1：完整方案把 IAR 降到 0%", "11 個攻擊情境 × 每情境 20 次")
add_picture_contain(s, FIG / "fig_iar_comparison.png", 0.55, 1.5, 7.0, 4.55)
add_textbox(s, 8.0, 1.95, 4.6, 0.4, "無效證據接受率 IAR", size=18, bold=True, color=BLUE)
add_bullets(s, 8.0, 2.5, 4.55, 2.4, [
    "B0 僅存證：220 / 220（100.0%）",
    "B1 中心化政策：40 / 220（18.2%）",
    "B2 完整方案：0 / 220（0.0%）",
], size=19, spacing=10)
box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(7.95), Inches(5.0), Inches(4.6), Inches(1.15))
box.fill.solid(); box.fill.fore_color.rgb = LIGHT; box.line.color.rgb = BLUE; box.line.width = Pt(1)
add_textbox(s, 8.15, 5.12, 4.2, 0.9, "B1 仍接受：未授權驗證者、缺少治理背書（各 20/20）", size=14, bold=True, color=RED)
add_footer(s, 8)
add_notes(s, "主要結果：B0 100%，B1 18.2%，B2 0%。B1 的兩個缺口都是角色與治理問題，不是密碼學問題。")

# ---------------------------------------------------------------- Slide 9: heatmap + ablation
s = blank_slide()
add_title(s, "結果 2：每個檢查都有對應攻擊面", "攻擊熱圖（上）與消融實驗（下）")
add_picture_contain(s, FIG / "fig_attack_heatmap.png", 0.55, 1.42, 12.2, 2.85)
add_picture_contain(s, FIG / "fig_ablation.png", 0.7, 4.35, 11.9, 2.45)
add_footer(s, 9)
add_notes(s, "熱圖顯示 B1 只有兩個紅格；消融顯示移除任一檢查後目標攻擊都得逞，七項檢查都是必要的。")

# ---------------------------------------------------------------- Slide 10: performance
s = blank_slide()
add_title(s, "結果 3：正常請求全部通過，效能可接受但有限制", "30 個良性請求全部 VERIFIED；三組織副本一致")
add_picture_contain(s, FIG / "fig_latency_hist.png", 0.55, 1.45, 7.0, 4.35)
data = [
    ["指標（n=200）", "數值"],
    ["平均", "56.379 ms"],
    ["中位數", "55.823 ms"],
    ["P95", "108.693 ms"],
    ["P99", "114.05 ms"],
    ["全鏈驗證平均", "51.221 ms"],
]
add_table(s, 7.9, 1.7, 4.75, 3.0, data, col_widths=[2.4, 2.35], font_size=14, header_size=14)
box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(7.9), Inches(4.95), Inches(4.75), Inches(1.3))
box.fill.solid(); box.fill.fore_color.rgb = RGBColor(0xFD, 0xF2, 0xE9); box.line.color.rgb = RGBColor(0xE6, 0x9B, 0x3E); box.line.width = Pt(1)
add_textbox(s, 8.08, 5.06, 4.4, 1.08, "注意：原型每筆交易複製完整 state 與 blocks，帳本越大越慢；不可外推為 Fabric／生產效能。", size=13, color=RGBColor(0x8A, 0x4B, 0x08))
add_footer(s, 10)
add_notes(s, "正常請求全部通過。延遲 56 ms 是原型數字，而且會隨帳本變大；報告中明確說明這是實作限制。")

# ---------------------------------------------------------------- Slide 11: discussion/limits
s = blank_slide()
add_title(s, "討論：許可鏈的價值與不能主張的事", "結論與限制同樣重要")
add_bullets(s, 0.8, 1.65, 5.95, 4.9, [
    "只存 hash 不夠：B0 的 IAR 為 100%",
    "政策不強制角色，仍會被內部人繞過：B1 的兩個缺口",
    "每個檢查都必要：7/7 消融使目標攻擊得逞",
    "許可鏈價值：三方共享狀態、角色、背書與可追溯的生命週期",
], size=19, spacing=14)
box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(7.1), Inches(1.65), Inches(5.5), Inches(4.9))
box.fill.solid(); box.fill.fore_color.rgb = RGBColor(0xFD, 0xF2, 0xF2); box.line.color.rgb = RGBColor(0xE0, 0x9A, 0x9A); box.line.width = Pt(1)
box.adjustments[0] = 0.05
add_textbox(s, 7.35, 1.82, 5.0, 0.4, "明確不主張", size=19, bold=True, color=RED)
add_bullets(s, 7.35, 2.35, 5.0, 4.0, [
    "不是 Fabric：Python 模擬器，無真實共識／P2P／MSP",
    "不是 zkLLM：只證線性關係，未覆蓋 Transformer、Softmax、量化",
    "TEE 是模擬報告：簽章真、硬體隔離假",
    "未防禦：驗證者合謀、側信道、資料可用性、完整爭議仲裁",
    "效能不可外推：O(n) 狀態複製是原型限制",
], size=14, color=DARK, spacing=7)
add_footer(s, 11)
add_notes(s, "先講價值，再主動講限制。這能避免評審以為我們把模擬器說成 Fabric、把教學 zk 說成 zkLLM。")

# ---------------------------------------------------------------- Slide 12: conclusion
s = blank_slide()
band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.16))
band.fill.solid(); band.fill.fore_color.rgb = BLUE; band.line.fill.background()
add_textbox(s, 0.85, 0.7, 11.7, 0.6, "結論與下一步", size=30, bold=True, color=DARK)
add_textbox(s, 0.85, 1.55, 11.7, 1.4, "鏈上記錄一致 ≠ 離線計算正確。\n許可鏈審計的價值，在於把證據、角色與生命週期變成可執行、可驗證的規則。", size=22, bold=True, color=BLUE)
add_bullets(s, 0.9, 3.35, 11.6, 2.2, [
    "已完成：可運行原型、14 個測試、11 個攻擊情境、7 項消融、200 次效能測試、報告與簡報",
    "下一步：遷移 Hyperledger Fabric、接真實 zkML／TEE、加入驗證者激勵與爭議仲裁",
    "重現：E:\\Blockchain\\audit_project；GitHub：Setsuna124/verifiable-ai-audit",
], size=18, spacing=10)
add_textbox(s, 0.9, 6.15, 11.6, 0.5, "謝謝，歡迎提問", size=22, bold=True, color=GREY)
add_footer(s, 12)
add_notes(s, "收束：三句話——鏈上一致不等於計算正確；許可鏈價值在規則與治理；原型已完成且邊界清楚。下一步是 Fabric、真實 zkML/TEE 與激勵。")

prs.save(OUT)
print("Saved", OUT, "slides:", len(prs.slides))
