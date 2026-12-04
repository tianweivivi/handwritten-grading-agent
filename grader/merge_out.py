# -*- coding: utf-8 -*-
"""Merge grading results from another computer into this one.

Usage:
  python -m grader.merge_out --from grading_out_pc2 [--into grading_out] [--overwrite]

Copies per-student results (JSON / teacher md / student feedback), the page
images (_work/<source_dir>/<student>/), and merges batch_summary.csv, then
rebuilds the review site so every merged student shows up.

Students that already exist in the target folder are skipped (use
--overwrite to replace them with the incoming copy). Re-running the merge
is safe: already-merged students are skipped, nothing is duplicated.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from pathlib import Path

from .review_site import build_review_site

CSV_FIELDS = ["student", "source_dir", "total", "max", "prompt_tokens",
              "completion_tokens", "flagged"]


def result_jsons(root: Path):
    for jf in sorted(root.glob("**/*.json")):
        if jf.stem == "batch_summary" or "review" in jf.parts or "_work" in jf.parts:
            continue
        yield jf


def _read_csv(path: Path) -> dict:
    if not path.is_file():
        return {}
    rows = list(csv.DictReader(path.read_text(encoding="utf-8-sig").splitlines()))
    return {((r.get("student") or "").lstrip("\ufeff"), r.get("source_dir") or ""): r
            for r in rows}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Merge another computer's grading results.")
    ap.add_argument("--from", dest="src", required=True,
                    help="对方的 grading_out 文件夹 / source grading_out folder")
    ap.add_argument("--into", dest="dst", default="grading_out",
                    help="合并到哪个文件夹 / target folder (default: grading_out)")
    ap.add_argument("--overwrite", action="store_true",
                    help="用对方的数据覆盖目标中已存在的学生 / replace existing students")
    args = ap.parse_args(argv)

    src, dst = Path(args.src), Path(args.dst)
    if not src.is_dir():
        print(f"源文件夹不存在 / source folder not found: {src}", file=sys.stderr)
        return 1
    dst.mkdir(parents=True, exist_ok=True)

    n_new = n_skip = n_work = 0
    for jf in result_jsons(src):
        try:
            d = json.loads(jf.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print(f"[skip] {jf.name}: 不是有效 JSON / not valid JSON")
            continue
        student = d.get("student", jf.stem)
        sdir = d.get("source_dir") or ""
        target_dir = dst / sdir if sdir else dst
        target = target_dir / f"{student}.json"
        if target.exists() and not args.overwrite:
            print(f"[skip] {student} (目标已存在 / already in target)")
            n_skip += 1
            continue
        target_dir.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        for suffix in (".md", "_feedback.md"):
            f = jf.parent / f"{jf.stem}{suffix}"
            if f.is_file():
                shutil.copy2(f, target_dir / f.name)
        # 页图目录：优先 _work/<source_dir>/<student>，兼容旧的 _work/<student>
        candidates = ([src / "_work" / sdir / student] if sdir else []) \
            + [src / "_work" / student]
        for w in candidates:
            if w.is_dir():
                tw = (dst / "_work" / sdir / student) if sdir else (dst / "_work" / student)
                tw.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(w, tw, dirs_exist_ok=True)
                n_work += 1
                break
        n_new += 1
        print(f"[merge] {student} <- {sdir or '(未分组 / ungrouped)'}")

    # 合并 CSV（按 学生+实验 去重，目标优先，--overwrite 时源优先）
    dst_rows = _read_csv(dst / "batch_summary.csv")
    src_rows = _read_csv(src / "batch_summary.csv")
    for key, row in src_rows.items():
        if key not in dst_rows or args.overwrite:
            dst_rows[key] = row
    with (dst / "batch_summary.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writeheader()
        for key in sorted(dst_rows):
            w.writerow(dst_rows[key])

    site = build_review_site(dst)
    print(f"[review] 复核台已重建 / review site rebuilt: {site.resolve()} （Ctrl+F5 强制刷新）")
    print(f"完成 / done: 合并 {n_new} 人 / merged, 跳过 {n_skip} 人 / skipped, "
          f"复制图片目录 {n_work} 个 / image folders copied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
