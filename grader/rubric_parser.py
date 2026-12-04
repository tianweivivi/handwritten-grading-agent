# -*- coding: utf-8 -*-
"""Parse a .tex marking scheme into a structured JSON grading table.

Supported pattern (as produced by the PHY104 answer keys):
  \\section{... (N marks)}
  \\subsection{Task X.Y: title \\mk{K}}   or   \\subsection*{Q1. title \\mk{K}}
  \\item \\pt{K mark(s)} criterion text [-- partial credit note]
Section-level itemize points (no "Marking points:" header) are also captured.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

UNIT_MAP = {
    r"\meter\per\second\squared": "m/s^2",
    r"\second\squared\per\meter": "s^2/m",
    r"\second\squared": "s^2",
    r"\meter": "m",
    r"\second": "s",
    r"\ms": "ms",
    r"\m": "m",
}


def clean_tex(s: str) -> str:
    s = s.strip()

    def si_repl(m):
        val, unit = m.group(1), m.group(2)
        unit = UNIT_MAP.get(unit, unit.strip("\\{}").replace("\\", ""))
        return f"{val} {unit}"

    s = re.sub(r"\\SI\{([^{}]+)\}\{([^{}]+)\}", si_repl, s)
    s = re.sub(r"\\si\{([^{}]+)\}", lambda m: UNIT_MAP.get(m.group(1), m.group(1)), s)
    s = re.sub(r"\\(?:textbf|emph|textcolor(?:\[[^\]]*\])?)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\(?:pt|mk)\{[^{}]*\}", "", s)
    s = s.replace(r"\%", "%").replace(r"\,", " ").replace(r"\ ", " ").replace("~", " ")
    s = re.sub(r"\\(?:geq|ge|gtrsim)\s*", ">= ", s)
    s = re.sub(r"\\lesssim\s*", "<= ", s)
    s = re.sub(r"\\le\s+", "<= ", s)
    s = re.sub(r"\\leq\s*", "<= ", s)
    s = re.sub(r"\\times", "*", s)
    s = re.sub(r"\\approx", "~", s)
    s = re.sub(r"\\theta_0", "theta0", s)
    s = re.sub(r"\\sqrt\{([^{}]+)\}", r"sqrt(\1)", s)
    s = re.sub(r"\\left|\\right", "", s)
    s = re.sub(r"\\(?:frac|tfrac)\{([^{}]*)\}\{([^{}]*)\}", r"\1/\2", s)
    s = re.sub(r"\\(?:cdot|quad|qquad)\s*", " ", s)
    s = re.sub(r"\\(?:toprule|midrule|bottomrule|noindent)\b", "", s)
    s = re.sub(r"\\(?:eg|vs|ie)\.\s*", "", s)
    s = re.sub(r"\\(?:text|mathrm)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\(?:ddot|dot|bar)\{?([A-Za-z])", r"\2" if False else r"\1", s)
    s = re.sub(r"\\overline\{([^{}]+)\}", r"\1", s)
    s = re.sub(r"\\(sin|cos|tan|arcsin|arctan|ln|exp)\b", r"\1", s)
    s = s.replace(r"\pi", "pi").replace(r"\sum", "sum").replace(r"\infty", "inf")
    s = s.replace(r"^\circ", " deg").replace(r"^{\circ}", " deg")
    s = s.replace(r"\circ", " deg").replace(r"\degree", " deg")
    s = s.replace("{", "").replace("}", "")
    s = re.sub(r"\\[a-zA-Z]+", "", s)
    s = re.sub(r"\s+", " ", s)
    s = s.replace("$", "")
    return s.strip(" .") + "."


def _expand_inputs(text: str, base: Path, seen: frozenset | None = None) -> str:
    """Recursively inline ``\\input{file}`` (relative to the including file)."""
    seen = seen or frozenset()
    out = []
    for line in text.splitlines():
        m = re.match(r"\\input\{([^}]+)\}", line.strip())
        if m:
            p = (base / m.group(1)).resolve()
            if p.suffix == "":
                p = p.with_suffix(".tex")
            if p.exists() and p not in seen:
                out.append(_expand_inputs(p.read_text(encoding="utf-8"), p.parent,
                                          seen | {p}))
            continue
        out.append(line)
    return "\n".join(out)


def _defined_macros(text: str) -> set:
    macros = set(re.findall(r"\\def\s*\\([A-Za-z@]+)", text))
    macros |= set(re.findall(r"\\(?:new|renew|provide)command\s*\{?\\([A-Za-z@]+)", text))
    return macros


def _resolve_conditionals(text: str, defined: set) -> str:
    """Keep the true branch of ``\\ifdefined\\Macro`` when Macro is defined, else the \\else branch."""
    out, stack = [], []  # stack entries: [true_branch_taken, emitting_now]
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r"\\ifdefined\s*\\([A-Za-z@]+)", s)
        if m:
            take = m.group(1) in defined
            stack.append([take, take])
            rest = s[m.end():].strip()
            if take and rest:
                out.append(rest)
            continue
        if re.match(r"\\else\b", s) and stack:
            taken, _ = stack[-1]
            stack[-1][1] = not taken
            rest = re.sub(r"^\\else\b", "", s).strip()
            if not taken and rest:
                out.append(rest)
            continue
        if re.match(r"\\fi\b", s) and stack:
            stack.pop()
            rest = re.sub(r"^\\fi\b", "", s).strip()
            if rest:
                out.append(rest)
            continue
        if stack and not all(emitting for _, emitting in stack):
            continue
        out.append(line)
    return "\n".join(out)


def parse_tex(tex_path: str | Path) -> dict:
    tex_path = Path(tex_path)
    text = _expand_inputs(tex_path.read_text(encoding="utf-8"), tex_path.parent)
    text = _resolve_conditionals(text, _defined_macros(text))
    sections, grader_notes = [], []
    cur_section = cur_task = None
    pending_model_answer: list[str] = []
    mode = None

    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("%"):
            continue
        m = re.match(r"\\section\{(.+?)\s*\\?\(?\s*(\d+)\s*marks?\s*\)?\}", line)
        if m:
            cur_section = {"title": clean_tex(m.group(1)), "total_marks": int(m.group(2)),
                           "tasks": [], "points": []}
            sections.append(cur_section)
            cur_task, pending_model_answer, mode = None, [], None
            continue
        m = re.match(r"\\subsection\*?\{(.+?)\\mk\{(\d+)\}\}", line)
        if m and cur_section:
            cur_task = {"title": clean_tex(m.group(1)), "max_marks": int(m.group(2)),
                        "model_answer": "", "points": []}
            cur_section["tasks"].append(cur_task)
            mode = None
            continue
        if "\\textbf{Marking notes for graders" in line:
            mode = "grader_notes"
            continue
        m = re.match(r"\\textbf\{Model answer\.?\}\s*(.*)", line)
        if m:
            mode = "model"
            rest = clean_tex(m.group(1)) if m.group(1).strip() else ""
            if rest:
                pending_model_answer.append(rest)
            continue
        if line.startswith("\\textbf{Marking points"):
            mode = "points"
            continue

        m = re.match(r"\\item\s+\\pt\{(\d+)\s*marks?\}\s*(.+)", line)
        if m and mode != "grader_notes":
            marks, crit = int(m.group(1)), m.group(2)
            partial = None
            pm = re.search(r"--\s*(.+)", crit)
            if pm:
                partial, crit = clean_tex(pm.group(1)), crit[: pm.start()]
            point = {"marks": marks, "criterion": clean_tex(crit), "partial_credit": partial}
            if cur_task and mode == "points":
                point["id"] = f"{len(sections)}.{len(cur_section['tasks'])}.{len(cur_task['points']) + 1}"
                cur_task["points"].append(point)
                if pending_model_answer and not cur_task["model_answer"]:
                    cur_task["model_answer"] = " ".join(pending_model_answer)
                    pending_model_answer = []
            elif cur_section:
                point["id"] = f"{len(sections)}.0.{len(cur_section['points']) + 1}"
                cur_section["points"].append(point)
            continue
        if mode == "model":
            buf = clean_tex(line)
            if buf:
                pending_model_answer.append(buf)
            continue
        if mode == "grader_notes":
            m = re.match(r"\\item\s+(.+)", line)
            if m:
                grader_notes.append(clean_tex(m.group(1)))
            continue

    total = sum(s["total_marks"] for s in sections)
    experiment = ""
    m = re.search(r"\\title\{(.+?)\\\\", text)
    if m:
        experiment = clean_tex(m.group(1))
    errors = []
    for s in sections:
        for t in s["tasks"]:
            got = sum(p["marks"] for p in t["points"])
            if got != t["max_marks"]:
                errors.append(f"task '{t['title'][:40]}': header {t['max_marks']} vs points {got}")
        if s["points"]:
            got = sum(p["marks"] for p in s["points"])
            if got != s["total_marks"]:
                errors.append(f"section '{s['title'][:40]}': header {s['total_marks']} vs points {got}")
    return {"experiment": experiment, "total_marks": total, "sections": sections,
            "grader_notes": grader_notes, "parse_warnings": errors}


def flatten_tasks(rubric: dict) -> list[dict]:
    """Return the canonical task list: [{'task_id','title','max_marks','model_answer','points'}].
    Task ids: '1.1' .. '2.4', 'Q1' .. 'Q7', 'P' (presentation section points)."""
    tasks = []
    for s in rubric["sections"]:
        for t in s["tasks"]:
            m = re.match(r"(?:Task\s+)?(\d+\.\d+|Q\d+)", t["title"])
            tasks.append({"task_id": m.group(1) if m else f"T{len(tasks)}",
                          "title": t["title"], "max_marks": t["max_marks"],
                          "model_answer": t["model_answer"], "points": t["points"]})
        if s["points"]:
            tasks.append({"task_id": "P", "title": s["title"],
                          "max_marks": s["total_marks"], "model_answer": "", "points": s["points"]})
    return tasks


def load_rubric(path: str | Path) -> dict:
    path = Path(path)
    if path.suffix.lower() == ".json":
        return json.loads(path.read_text(encoding="utf-8"))
    return parse_tex(path)
