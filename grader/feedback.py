# -*- coding: utf-8 -*-
"""Student-facing bilingual feedback document: praise -> deductions with advice -> notes -> encouragement."""
from __future__ import annotations

from pathlib import Path

CLOSING = """这份报告展示了扎实的实验技能和认真的科学态度——数据处理规范、误差分析意识好、图表表达清晰，这些都是优秀实验工作者的基本功。
失分的地方都不是硬伤，补上对应的要素就会更完善。希望你在下一次实验中继续保持这份严谨和投入，相信你会做得更好，继续加油！"""

CLOSING_EN = """This report shows solid experimental skills and a genuinely careful scientific attitude —
neat data handling, good awareness of error analysis, and clear graphs and tables. These are
exactly the fundamentals of an excellent experimental scientist.
None of the lost marks are serious problems; filling in the missing elements will make your
report even better. Keep up the same rigor and dedication in your next experiment — I am
confident you will do even better. Keep up the great work!"""


def _zh_en(item) -> tuple[str, str]:
    """Return (zh, en) from a {"zh","en"} dict or a plain string (old data)."""
    if isinstance(item, dict):
        return str(item.get("zh", "")).strip(), str(item.get("en", "")).strip()
    return str(item).strip(), ""


def _lines(item) -> str:
    zh, en = _zh_en(item)
    return f"{zh}\n   {en}" if en else zh


def write_student_feedback(result: dict, rubric: dict, out_dir: str | Path) -> Path:
    out_dir = Path(out_dir)
    student = result["student"]
    summary = result.get("summary", {})

    lines = [f"# 实验报告反馈 / Lab Report Feedback · {student}", "",
             f"**实验 / Experiment**：{rubric.get('experiment', '')}", "",
             f"**得分 / Score：{result['total']} / {result['max']}**", "",
             "## 一、做得好的地方 / Strengths 👏", ""]
    strengths = summary.get("strengths") or [
        {"zh": "报告整体完成度高，结构完整，数据处理规范。",
         "en": "Overall the report is complete and well structured, with careful data handling."}]
    lines += [f"{i}. {_lines(s)}" for i, s in enumerate(strengths, 1)]

    lost = [v for v in result["points"] if v["score"] is not None and v["score"] < v["max"]]
    lines += ["", "## 二、失分点与修改建议 / Lost Points & Suggestions 📝", ""]
    if lost:
        for i, v in enumerate(lost, 1):
            lost_marks = v["max"] - v["score"]
            lines.append(f"{i}. **{v['task_title']}（{v['id']}，扣 {lost_marks} 分 / -{lost_marks}）**")
            fb_zh = v.get("feedback_zh") or v.get("feedback", "")
            fb_en = v.get("feedback_en", "")
            lines.append(f"   - 失分原因 / Reason：{fb_zh}")
            if fb_en:
                lines.append(f"     {fb_en}")
            adv_zh = v.get("advice_zh") or v.get("advice", "")
            adv_en = v.get("advice_en", "")
            if adv_zh:
                lines.append(f"   - 修改建议 / Suggestion：{adv_zh}")
                if adv_en:
                    lines.append(f"     {adv_en}")
            if v.get("manual_note"):
                lines.append(f"   - 教师备注 / Teacher note：{v['manual_note']}")
        lost_ids = {v["id"] for v in lost}
        adjusted = [v for v in result["points"]
                    if v.get("manual_note") and v["id"] not in lost_ids]
        for v in adjusted:
            lines.append(f"- **{v['task_title']}（{v['id']}，现 {v['score']}/{v['max']}）**")
            lines.append(f"  教师调整备注 / Teacher note：{v['manual_note']}")
    else:
        lines.append("本次报告所有评分点均获满分，无失分点，非常出色！"
                     " / All marking points received full marks — outstanding work!")

    lines += ["", "## 三、不扣分但需要注意的地方 / Notes (No Deduction) 💡", ""]
    notes = summary.get("notes")
    if notes:
        lines += [f"- {_lines(n)}" for n in notes]
    else:
        lines.append("- 无明显问题，保持现状即可。/ No notable issues — keep up the good work.")

    lines += ["", "## 四、结语 / Closing 🚀", "", CLOSING, "", CLOSING_EN, ""]
    path = out_dir / f"{student}_feedback.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
