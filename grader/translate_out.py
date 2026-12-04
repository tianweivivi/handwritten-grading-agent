# -*- coding: utf-8 -*-
"""Backfill bilingual (zh+en) fields into already-graded JSON results.

Usage:
  python -m grader.translate_out --out grading_out --config config.yaml [--rubric answers.tex]

For each result JSON missing English fields, makes ONE cheap text-only
model call, writes back feedback_en/advice_en (plus *_zh aliases), rewrites the
student feedback document next to the JSON, and rebuilds the review site.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .feedback import write_student_feedback
from .pipeline import extract_json, render_template
from .providers import build_client, chat_with_retry, text_part
from .review_site import build_review_site
from .rubric_parser import load_rubric


def _zh(item) -> str:
    return ((item.get("zh") if isinstance(item, dict) else str(item)) or "").strip()


def needs_translation(d: dict) -> bool:
    for p in d.get("points", []):
        if not (p.get("feedback_en") or "").strip():
            return True
    summary = d.get("summary") or {}
    for key in ("strengths", "notes"):
        for it in summary.get(key) or []:
            if isinstance(it, str) or not (it.get("en") or "").strip():
                return True
    return False


def translate_student(client, d: dict, cfg: dict) -> dict:
    """One text-only call; fills feedback_en/advice_en and bilingual summary."""
    summary = d.get("summary") or {}
    payload = {
        "points": [{"id": p["id"],
                    "feedback_zh": p.get("feedback_zh") or p.get("feedback", ""),
                    "advice_zh": p.get("advice_zh") or p.get("advice", "")}
                   for p in d.get("points", [])],
        "summary": {"strengths_zh": [_zh(s) for s in summary.get("strengths") or []],
                    "notes_zh": [_zh(n) for n in summary.get("notes") or []]},
    }
    prompt = render_template("translate.txt",
                             payload=json.dumps(payload, ensure_ascii=False, indent=1))
    resp = chat_with_retry(client, [{"role": "user", "content": [text_part(prompt)]}],
                           json_mode=cfg.get("json_mode", True),
                           max_tokens=cfg.get("max_tokens", 4096))
    data = extract_json(resp.text)
    tr = {t["id"]: t for t in data.get("translations", [])
          if isinstance(t, dict) and "id" in t}
    for p in d.get("points", []):
        # normalize zh aliases so the file matches the new schema
        if not (p.get("feedback_zh") or "").strip() and p.get("feedback"):
            p["feedback_zh"] = p["feedback"]
        if not (p.get("advice_zh") or "").strip() and p.get("advice"):
            p["advice_zh"] = p["advice"]
        t = tr.get(p["id"])
        if t:
            p["feedback_en"] = (str(t.get("feedback_en", "")).strip()
                                or p.get("feedback_en", ""))
            p["advice_en"] = (str(t.get("advice_en", "")).strip()
                              or p.get("advice_en", ""))

    summ_tr = data.get("summary") or {}

    def _merge(key: str, key_en: str) -> None:
        items = summary.get(key) or []
        en_list = summ_tr.get(key_en) or []
        summary[key] = [{"zh": _zh(it),
                         "en": (str(en_list[i]).strip()
                                if i < len(en_list) and en_list[i] is not None else "")}
                        for i, it in enumerate(items)]

    _merge("strengths", "strengths_en")
    _merge("notes", "notes_en")
    d["summary"] = summary
    return d


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Backfill English translations into graded results.")
    ap.add_argument("--out", default="grading_out", help="folder with <student>.json results")
    ap.add_argument("--config", default="config.yaml", help="model config (YAML or JSON)")
    ap.add_argument("--rubric", default=None,
                    help="optional; only used for the experiment name in feedback docs")
    args = ap.parse_args(argv)

    from .run_batch import load_config
    cfg = load_config(args.config)
    client = build_client(cfg.get("model", {}))
    grade_cfg = cfg.get("grading", {})
    rubric = load_rubric(args.rubric) if args.rubric else {"experiment": ""}

    out_dir = Path(args.out)
    jsons = sorted(p for p in out_dir.glob("**/*.json")
                   if p.stem != "batch_summary"
                   and "review" not in p.parts and "_work" not in p.parts)
    if not jsons:
        print(f"成绩 JSON 未找到 / no result JSON found in: {out_dir}", file=sys.stderr)
        return 1
    for jf in jsons:
        try:
            d = json.loads(jf.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print(f"[skip] {jf.name}: 不是有效 JSON / not valid JSON")
            continue
        student = d.get("student", jf.stem)
        if not needs_translation(d):
            print(f"[skip] {student} (已是双语 / already bilingual)")
            continue
        try:
            d = translate_student(client, d, grade_cfg)
        except Exception as e:  # noqa: BLE001 - keep going, student keeps old data
            print(f"[FAIL] {student}: {e}")
            continue
        jf.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        write_student_feedback(d, rubric, jf.parent)
        print(f"[done] {student}: 已翻译并重写反馈 / translated, feedback rewritten")
    site = build_review_site(out_dir)
    print(f"[review] 复核台已重建 / review site rebuilt: {site.resolve()} "
          f"（Ctrl+F5 强制刷新查看 / hard-refresh to see changes）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
