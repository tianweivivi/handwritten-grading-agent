# -*- coding: utf-8 -*-
"""Batch CLI: grade every PDF in a folder against a rubric.

Usage:
  python -m grader.run_batch --rubric answers.tex --config config.yaml
      (omit --pdfs to pick a reports folder interactively)
  python -m grader.run_batch --pdfs reports/ --rubric answers.tex --config config.yaml

Multiple experiments can share one --out folder: results are tagged with the
reports folder name (source_dir) and page images are namespaced under
_work/<source_dir>/<student>/, so the review site can switch between folders.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .feedback import write_student_feedback
from .pipeline import grade_student, summarize_student
from .providers import build_client
from .report import append_batch_csv, write_student_reports
from .review_site import build_review_site
from .rubric_parser import load_rubric

SKIP_DIRS = {"grading_out", "grader", "node_modules", "__pycache__"}


def pick_reports_folder(root: Path) -> Path:
    """List subfolders that directly contain PDFs; let the user pick by number or path."""
    candidates = sorted(d for d in root.iterdir()
                        if d.is_dir() and d.name not in SKIP_DIRS
                        and not d.name.startswith((".", "_"))
                        and any(d.glob("*.pdf")))
    if not candidates:
        raise SystemExit("没有找到包含 PDF 的子文件夹，请用 --pdfs 指定路径。\n"
                         "No subfolder with PDFs found; specify one with --pdfs.")
    print("请选择要批改的报告文件夹 / Select a reports folder:")
    for i, d in enumerate(candidates, 1):
        n = len(list(d.glob("*.pdf")))
        print(f"  {i}. {d.name}/  ({n} 份 PDF / PDFs)")
    choice = input("输入序号，或直接输入文件夹路径 / Enter a number or type a folder path: "
                   ).strip().strip('"')
    if choice.isdigit() and 1 <= int(choice) <= len(candidates):
        return candidates[int(choice) - 1]
    p = Path(choice)
    if p.is_dir() and any(p.glob("*.pdf")):
        return p
    raise SystemExit(f"无效选择 / Invalid choice: {choice!r}")


def load_config(path: str | Path) -> dict:
    text = Path(path).read_text(encoding="utf-8")
    try:
        import yaml
        return yaml.safe_load(text)
    except ImportError:
        return json.loads(text)  # config may also be plain JSON


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Batch-grade handwritten lab report PDFs.")
    ap.add_argument("--pdfs", default=None,
                    help="folder containing one PDF per student (omit to pick interactively)")
    ap.add_argument("--rubric", required=True, help=".tex or pre-parsed .json marking scheme")
    ap.add_argument("--config", default="config.yaml", help="model/grading config (YAML or JSON)")
    ap.add_argument("--out", default="grading_out", help="output folder (shared across experiments)")
    ap.add_argument("--overwrite", action="store_true", help="re-grade even if output exists")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    model_cfg, grade_cfg = cfg.get("model", {}), cfg.get("grading", {})
    rubric = load_rubric(args.rubric)
    if rubric.get("parse_warnings"):
        print(f"WARNING rubric parse / 评分点解析警告: {rubric['parse_warnings']}", file=sys.stderr)
    client = build_client(model_cfg)

    pdfs_folder = Path(args.pdfs) if args.pdfs else pick_reports_folder(Path("."))
    source_dir = pdfs_folder.name  # 实验归属标签 = 报告文件夹名
    out_dir = Path(args.out)
    work_root = out_dir / "_work" / source_dir
    pdfs = sorted(pdfs_folder.glob("*.pdf"))
    if not pdfs:
        print(f"no PDFs found in / 文件夹中没有 PDF: {pdfs_folder}", file=sys.stderr)
        return 1

    # 每个实验的成绩放在 grading_out/<实验文件夹>/ 子目录：
    # 同一名学生可以出现在多个实验中，互不覆盖
    res_dir = out_dir / source_dir
    print(f"{len(pdfs)} 份 PDF / PDF(s) | 文件夹 / folder: {source_dir}/ "
          f"| 模型 / model: {model_cfg.get('provider')}/{model_cfg.get('model')}")
    for pdf in pdfs:
        student = pdf.stem
        existing = res_dir / f"{student}.json"
        if existing.exists() and not args.overwrite:
            print(f"[skip] {student} (已批过 / already graded)")
            continue
        t0 = time.time()
        try:
            result = grade_student(pdf, rubric, client, grade_cfg, work_root)
            result["source_dir"] = source_dir
            result["summary"] = summarize_student(client, result, rubric, grade_cfg)
        except Exception as e:  # noqa: BLE001
            print(f"[FAIL] {student}: {e}")
            continue
        rep = write_student_reports(result, rubric, res_dir)
        fb = write_student_feedback(result, rubric, res_dir)
        append_batch_csv({
            "student": student, "source_dir": source_dir,
            "total": result["total"], "max": result["max"],
            "prompt_tokens": result["usage"]["prompt_tokens"],
            "completion_tokens": result["usage"]["completion_tokens"],
            "flagged": rep["flagged"],
        }, out_dir / "batch_summary.csv")
        print(f"[done] {student}: {result['total']}/{result['max']} "
              f"| tokens {result['usage']['prompt_tokens']}+{result['usage']['completion_tokens']} "
              f"| 待复核 / flagged {rep['flagged']} | {time.time() - t0:.0f}s")
    site = build_review_site(out_dir)
    print(f"[review] 可视化复核台 / review site: {site.resolve()}")
    print(f"启动预览 / start preview: python -m grader.serve --out {out_dir} --port 7100"
          f"（支持改分保存 / supports score editing）")
    print(f"成绩文件 / reports in: {out_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
