# -*- coding: utf-8 -*-
"""Aggregate per-point verdicts into JSON / Markdown / CSV deliverables."""
from __future__ import annotations

import csv
import json
from collections import OrderedDict
from pathlib import Path


def write_student_reports(result: dict, rubric: dict, out_dir: str | Path) -> dict:
    """Write <student>.json and <student>.md; return the paths."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    student = result["student"]

    jpath = out_dir / f"{student}.json"
    jpath.write_text(json.dumps({**result, "experiment": rubric.get("experiment", ""),
                                 "grader_notes": rubric.get("grader_notes", [])},
                                ensure_ascii=False, indent=2), encoding="utf-8")

    by_task = OrderedDict()
    for v in result["points"]:
        by_task.setdefault(v["task_title"], []).append(v)

    lines = [f"# 批改反馈：{student}", "",
             f"**实验**：{rubric.get('experiment', '')}", "",
             f"**总分：{result['total']} / {result['max']}**", "",
             "## 分项得分", "", "| 部分 | 得分 |", "|---|---|"]
    # group by rubric section using task order
    sec_rows = OrderedDict()
    task_sec = {}
    for s in rubric["sections"]:
        for t in (s["tasks"] or [{"title": s["title"], "points": s["points"]}]):
            task_sec[t["title"]] = s["title"]
    for title, vs in by_task.items():
        sec = task_sec.get(title, "")
        sec_rows.setdefault(sec, [0, 0])
        sec_rows[sec][0] += sum(v["score"] or 0 for v in vs)
        sec_rows[sec][1] += sum(v["max"] for v in vs)
    for sec, (sc, mx) in sec_rows.items():
        lines.append(f"| {sec} | {sc} / {mx} |")

    lines += ["", "## 逐点评分与反馈", ""]
    for title, vs in by_task.items():
        lines.append(f"### {title}")
        for v in vs:
            if v["score"] is None:
                mark = "❓"
            else:
                mark = "✅" if v["score"] == v["max"] else ("⚠️" if v["score"] > 0 else "❌")
            conf = "" if v["confidence"] == "high" else \
                f"（置信度：{v['confidence']}，建议人工复核）"
            lines.append(f"- {mark} **{v['id']}** [{v['score']}/{v['max']}] {conf}")
            fb = v.get('feedback_zh') or v.get('feedback', '')
            if v.get("manual_note"):
                fb += f"（改分备注 / note：{v['manual_note']}）"
            lines.append(f"  - {fb}")
    flagged = [v for v in result["points"] if v["confidence"] != "high"]
    lines += ["", "## 需要人工复核的判定", ""]
    for v in flagged:
        fb = v.get('feedback_zh') or v.get('feedback', '')
        if v.get("manual_note"):
            fb += f"（改分备注 / note：{v['manual_note']}）"
        lines.append(f"- **{v['id']}** [{v['score']}/{v['max']}] {fb}")

    mpath = out_dir / f"{student}.md"
    mpath.write_text("\n".join(lines), encoding="utf-8")
    return {"json": jpath, "md": mpath, "flagged": len(flagged)}


def append_batch_csv(row: dict, csv_path: str | Path) -> None:
    csv_path = Path(csv_path)
    new = not csv_path.exists()
    fields = ["student", "source_dir", "total", "max", "prompt_tokens", "completion_tokens", "flagged"]
    with csv_path.open("a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k) for k in fields})
