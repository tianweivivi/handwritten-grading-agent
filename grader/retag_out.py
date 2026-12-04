# -*- coding: utf-8 -*-
"""Backfill source_dir for results graded before the folder tag existed.

For each result JSON without a source_dir, locate the original PDF
via the stored ``pdf`` path (falling back to scanning candidate report
folders), then:
  - set ``source_dir`` in the JSON,
  - move _work/<student>/ -> _work/<source_dir>/<student>/,
  - add the source_dir column to batch_summary.csv,
  - rebuild the review site.

Usage:
  python -m grader.retag_out --out grading_out            # do it
  python -m grader.retag_out --out grading_out --dry-run  # preview only
  python -m grader.retag_out --out grading_out --force    # re-tag even tagged students
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from pathlib import Path

from .review_site import build_review_site

SKIP_DIRS = {"grading_out", "grader", "node_modules", "__pycache__"}
CSV_FIELDS = ["student", "source_dir", "total", "max", "prompt_tokens",
              "completion_tokens", "flagged"]


def candidate_folders(root: Path) -> list[Path]:
    return sorted(d for d in root.iterdir()
                  if d.is_dir() and d.name not in SKIP_DIRS
                  and not d.name.startswith((".", "_"))
                  and any(d.glob("*.pdf")))


def locate_student(student: str, pdf_field: str, loc: dict[str, list[str]]) -> str | None:
    """Best-effort source folder: stored pdf path first, then unambiguous scan."""
    if pdf_field:
        src = Path(pdf_field).parent.name
        if src and src in loc.get(student, []):
            return src
    hits = loc.get(student, [])
    return hits[0] if len(hits) == 1 else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Backfill source_dir into existing grading results.")
    ap.add_argument("--out", default="grading_out", help="grading output folder")
    ap.add_argument("--root", default=".", help="where to look for report folders")
    ap.add_argument("--dry-run", action="store_true", help="print actions without changing anything")
    ap.add_argument("--force", action="store_true",
                    help="re-tag even students that already have a source_dir "
                         "(e.g. after the reports folder was renamed)")
    args = ap.parse_args(argv)

    out_dir, root = Path(args.out), Path(args.root)
    loc: dict[str, list[str]] = {}
    for f in candidate_folders(root):
        for pdf in f.glob("*.pdf"):
            loc.setdefault(pdf.stem, []).append(f.name)

    n_tagged = n_moved = 0
    ambiguous = []
    src_map: dict[str, str] = {}
    for jf in sorted(out_dir.glob("**/*.json")):
        if jf.stem == "batch_summary" or "review" in jf.parts or "_work" in jf.parts:
            continue
        d = json.loads(jf.read_text(encoding="utf-8"))
        student = d.get("student", jf.stem)
        old_src = d.get("source_dir", "")
        if old_src and not args.force:
            src_map[student] = old_src
            continue
        src = locate_student(student, d.get("pdf", ""), loc)
        if not src:
            ambiguous.append(student)
            continue
        src_map[student] = src
        work_old = out_dir / "_work" / old_src / student if old_src else out_dir / "_work" / student
        work_new = out_dir / "_work" / src / student
        print(f"[tag] {student} <- {src}/"
              + (" | 迁移图片目录 / move _work"
                 if work_old.is_dir() and not work_new.exists() else ""))
        n_tagged += 1
        if args.dry_run:
            continue
        d["source_dir"] = src
        jf.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        if work_old.is_dir() and not work_new.exists():
            work_new.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(work_old), str(work_new))
            n_moved += 1
        elif work_old.is_dir():
            print(f"  [warn] {student}: 目标 _work 已存在，保留原位未移动 / "
                  f"target _work exists, left in place", file=sys.stderr)

    if ambiguous:
        print(f"[warn] {len(ambiguous)} 人无法确定来源文件夹，未处理 / "
              f"cannot determine the source folder, skipped:", file=sys.stderr)
        for s in ambiguous:
            print(f"  - {s}（候选 / candidates: {', '.join(loc.get(s, ['?']))}）", file=sys.stderr)

    csv_path = out_dir / "batch_summary.csv"
    if csv_path.exists() and not args.dry_run:
        rows = list(csv.DictReader(csv_path.read_text(encoding="utf-8-sig").splitlines()))
        for r in rows:
            r["student"] = (r.get("student") or "").lstrip("\ufeff")
            r["source_dir"] = src_map.get(r.get("student", ""), r.get("source_dir", ""))
        with csv_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    if not args.dry_run:
        site = build_review_site(out_dir)
        print(f"[review] 复核台已重建 / review site rebuilt: {site.resolve()} "
              f"（Ctrl+F5 强制刷新查看 / hard-refresh to see changes）")
        # 清理迁移后遗留的空目录 / remove leftover empty folders
        for d in sorted((out_dir / "_work").iterdir()):
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
                print(f"[clean] 已删除空目录 / removed empty: {d.relative_to(out_dir)}")
    print(f"完成 / done: 回填 {n_tagged} 人 / students"
          + (f"，迁移图片目录 {n_moved} 个 / moved {n_moved} _work dirs" if n_moved else "")
          + ("（dry-run 预览，未实际改动 / preview only, nothing changed）" if args.dry_run else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
