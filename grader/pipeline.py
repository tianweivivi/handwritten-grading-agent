# -*- coding: utf-8 -*-
"""Per-student grading orchestration: PDF -> pages -> page map -> per-task verdicts."""
from __future__ import annotations

import json
import re
import string
from pathlib import Path

from .pdf_images import extract_pages
from .providers import ChatResponse, ModelClient, chat_with_retry, image_part, text_part
from .rubric_parser import flatten_tasks

PROMPT_DIR = Path(__file__).parent / "prompts"

LENIENCY = {
    "lenient": """从宽评分（默认）：
- 判据没有被明确否证时，倾向于给分（benefit of the doubt）。
- 部分给分（partial credit）有多档时，按学生实际达到的最高档给分。
- 数值与学生自己的数据一致、方法正确即给分，即使与模板示例数值不同（ECF，错误不连带扣后续分）。
- 内容换了呈现形式但确实存在的算满足（例如数值算例以表格形式给出）。
- 表述不完美但物理实质正确的不扣分。
- 只有判据要求的要素明确缺失时才扣分。""",
    "strict": """从严评分：
- 按判据逐条严格执行，要求的要素缺失即不给分。
- 部分给分按实际达成的最低满足档给分。
- 结论缺少论证支撑、过程展示不充分时按 partial credit 低档给分。""",
}


def render_template(name: str, **kwargs) -> str:
    tpl = string.Template((PROMPT_DIR / name).read_text(encoding="utf-8"))
    return tpl.safe_substitute(kwargs)


def extract_json(text: str) -> dict:
    """Tolerant JSON extraction from a model reply."""
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError(f"no JSON object in model reply: {text[:200]!r}")
    return json.loads(m.group(0))


def _task_list_json(tasks: list[dict]) -> str:
    return json.dumps([{"task_id": t["task_id"], "title": t["title"]} for t in tasks],
                      ensure_ascii=False, indent=1)


def _points_json(task: dict) -> str:
    return json.dumps([{"id": p["id"], "max": p["marks"], "criterion": p["criterion"],
                        "partial_credit": p.get("partial_credit")} for p in task["points"]],
                      ensure_ascii=False, indent=1)


def map_pages(client: ModelClient, page_paths: list[Path], tasks: list[dict],
              cfg: dict) -> dict[str, list[int]]:
    """Ask the model which pages are relevant to each task."""
    max_side = cfg.get("image_max_side", 1600)
    prompt = render_template("page_map.txt", n_pages=len(page_paths),
                             task_list=_task_list_json(tasks))
    content = [text_part(prompt)] + [image_part(p, max_side) for p in page_paths]
    resp: ChatResponse = chat_with_retry(
        client, [{"role": "user", "content": content}],
        json_mode=cfg.get("json_mode", True), max_tokens=cfg.get("max_tokens", 4096))
    data = extract_json(resp.text)
    mapping = data.get("page_map", data)
    result = {}
    for t in tasks:
        pages = mapping.get(t["task_id"], [])
        pages = [int(p) for p in pages if 1 <= int(p) <= len(page_paths)] or list(
            range(1, len(page_paths) + 1))  # fallback: all pages
        result[t["task_id"]] = pages
    return result


def grade_task(client: ModelClient, task: dict, page_paths: list[Path],
               rubric: dict, cfg: dict) -> list[dict]:
    """Grade one task; returns verdict list with one entry per rubric point."""
    max_side = cfg.get("image_max_side", 1600)
    prompt = render_template(
        "grade_task.txt", experiment=rubric.get("experiment", ""),
        grader_notes="\n".join(f"- {n}" for n in rubric.get("grader_notes", [])) or "（无）",
        model_answer=task["model_answer"] or "（无标准答案，按评分点判据判定）",
        points=_points_json(task),
        leniency=LENIENCY.get(cfg.get("strictness", "lenient"), LENIENCY["lenient"]))
    content = [text_part(prompt)] + [image_part(p, max_side) for p in page_paths]
    resp = chat_with_retry(
        client, [{"role": "user", "content": content}],
        json_mode=cfg.get("json_mode", True), max_tokens=cfg.get("max_tokens", 8192))
    data = extract_json(resp.text)
    verdicts = {v["id"]: v for v in data.get("verdicts", [])}

    out = []
    for p in task["points"]:
        v = verdicts.get(p["id"])
        if v is None:
            out.append({"id": p["id"], "score": None, "max": p["marks"],
                        "confidence": "low",
                        "feedback": f"模型未返回该点评定，需人工批改。判据：{p['criterion']}"})
            continue
        score = max(0, min(int(v.get("score", 0)), p["marks"]))
        out.append({"id": p["id"], "score": score, "max": p["marks"],
                    "confidence": v.get("confidence", "low"),
                    "feedback": str(v.get("feedback", "")).strip(),
                    "feedback_zh": str(v.get("feedback_zh", v.get("feedback", ""))).strip(),
                    "feedback_en": str(v.get("feedback_en", "")).strip(),
                    "advice": str(v.get("advice", "")).strip(),
                    "advice_zh": str(v.get("advice_zh", v.get("advice", ""))).strip(),
                    "advice_en": str(v.get("advice_en", "")).strip()})
    return out


def _bilingual(item) -> dict:
    """Normalize a summary line to {"zh": ..., "en": ...} (backward compat with plain strings)."""
    if isinstance(item, dict):
        zh = str(item.get("zh", "")).strip()
        en = str(item.get("en", "")).strip()
    else:
        zh, en = str(item).strip(), ""
    return {"zh": zh, "en": en}


def summarize_student(client: ModelClient, result: dict, rubric: dict,
                      cfg: dict) -> dict:
    """One cheap text-only call: strengths to praise + non-deduction notes."""
    verdicts = json.dumps([{"task": v["task_id"], "id": v["id"], "score": v["score"],
                            "max": v["max"], "feedback": v["feedback"]}
                           for v in result["points"]], ensure_ascii=False, indent=1)
    prompt = render_template("summarize.txt", experiment=rubric.get("experiment", ""),
                             student=result["student"], total=result["total"],
                             max=result["max"], verdicts=verdicts)
    resp = chat_with_retry(
        client, [{"role": "user", "content": [text_part(prompt)]}],
        json_mode=cfg.get("json_mode", True), max_tokens=4096)
    try:
        data = extract_json(resp.text)
        return {"strengths": [_bilingual(s) for s in data.get("strengths", [])],
                "notes": [_bilingual(n) for n in data.get("notes", [])]}
    except Exception:  # noqa: BLE001 - summary is nice-to-have
        return {"strengths": [], "notes": []}


def grade_student(pdf_path: str | Path, rubric: dict, client: ModelClient,
                  cfg: dict, work_root: Path) -> dict:
    """Grade one student PDF. Returns the result dict used by report.py."""
    pdf_path = Path(pdf_path)
    student = pdf_path.stem
    pages = extract_pages(pdf_path, work_root / student / "pages")
    tasks = flatten_tasks(rubric)

    usage_acc = {"prompt_tokens": 0, "completion_tokens": 0}

    def _track(resp):
        usage_acc["prompt_tokens"] += resp.usage.prompt_tokens
        usage_acc["completion_tokens"] += resp.usage.completion_tokens
        return resp

    # wrap client calls to accumulate usage
    class _Tracking:
        def chat(self, messages, json_mode=False, max_tokens=None, **params):
            return _track(client.chat(messages, json_mode=json_mode,
                                      max_tokens=max_tokens, **params))

    tracker = _Tracking()
    page_map = map_pages(tracker, pages, tasks, cfg)

    results = []
    for t in tasks:
        sel = [pages[i - 1] for i in page_map[t["task_id"]]]
        try:
            verdicts = grade_task(tracker, t, sel, rubric, cfg)
        except Exception as e:  # noqa: BLE001 - keep batch going, flag the task
            verdicts = [{"id": p["id"], "score": None, "max": p["marks"],
                         "confidence": "low", "feedback": f"模型调用失败：{e}"}
                        for p in t["points"]]
        for v in verdicts:
            results.append({**v, "task_id": t["task_id"], "task_title": t["title"]})

    return {"student": student, "pdf": str(pdf_path), "n_pages": len(pages),
            "total": sum(v["score"] or 0 for v in results),
            "max": sum(v["max"] for v in results),
            "usage": usage_acc, "page_map": page_map,
            "points": results}
