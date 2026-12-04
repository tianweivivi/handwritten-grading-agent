# -*- coding: utf-8 -*-
"""Serve the review site WITH score-editing support.

Usage:
  python -m grader.serve --out grading_out --port 7100

Same static file serving as ``python -m http.server --directory grading_out``,
plus POST /api/grade which persists manual score edits: updates the result
JSON, recalculates the total, regenerates the student's feedback document,
updates batch_summary.csv and refreshes review/data.js.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .feedback import write_student_feedback
from .review_site import write_data_js

CSV_FIELDS = ["student", "source_dir", "total", "max", "prompt_tokens",
              "completion_tokens", "flagged"]

OUT_DIR = Path("grading_out")  # set in main()


def find_result_json(student: str, source_dir: str) -> Path | None:
    for p in sorted(OUT_DIR.glob(f"**/{student}.json")):
        if "review" in p.parts or "_work" in p.parts or p.stem == "batch_summary":
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if d.get("student") == student and (d.get("source_dir") or "") == source_dir:
            return p
    return None


def _update_csv(d: dict) -> None:
    csv_path = OUT_DIR / "batch_summary.csv"
    if not csv_path.is_file():
        return
    rows = list(csv.DictReader(csv_path.read_text(encoding="utf-8-sig").splitlines()))
    for r in rows:
        if (r.get("student") or "").lstrip("\ufeff") == d["student"] \
                and (r.get("source_dir") or "") == (d.get("source_dir") or ""):
            r["total"] = str(d["total"])
            r["flagged"] = str(sum(1 for p in d["points"]
                                   if p.get("confidence") not in ("high", "manual")))
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def apply_edit(body: dict) -> dict:
    """Apply one manual score edit; returns {"ok", "score", "total"}."""
    student = str(body.get("student", ""))
    pid = str(body.get("id", ""))
    src = str(body.get("source_dir", ""))
    jf = find_result_json(student, src)
    if jf is None:
        raise KeyError(f"未找到成绩 / result not found: {student} ({src or 'ungrouped'})")
    d = json.loads(jf.read_text(encoding="utf-8"))
    pt = next((p for p in d.get("points", []) if p["id"] == pid), None)
    if pt is None:
        raise KeyError(f"未找到评分点 / point not found: {pid}")
    raw = body.get("score")
    score = None if raw is None or raw == "" else int(raw)
    if score is not None and not (0 <= score <= pt["max"]):
        raise ValueError(f"分数超出范围 / score out of range: 0–{pt['max']}")
    if "original_score" not in pt:  # 保留原始分数备查 / keep original for audit
        pt["original_score"] = pt.get("score")
    pt["score"] = score
    pt["confidence"] = "manual"
    note = str(body.get("note", "")).strip()
    if note:
        pt["manual_note"] = note
    d["total"] = sum(p["score"] or 0 for p in d["points"])
    jf.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    write_student_feedback(d, {"experiment": d.get("experiment", "")}, jf.parent)
    _update_csv(d)
    write_data_js(OUT_DIR)
    return {"ok": True, "score": score, "total": d["total"]}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(OUT_DIR), **kwargs)

    def do_POST(self):  # noqa: N802 - stdlib naming
        if self.path.split("?")[0] != "/api/grade":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            payload = json.dumps(apply_edit(body), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
        except Exception as e:  # noqa: BLE001 - report any failure to the page
            payload = json.dumps({"ok": False, "error": str(e)},
                                 ensure_ascii=False).encode("utf-8")
            self.send_response(400)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):  # keep the terminal quiet
        pass


def main(argv=None) -> int:
    global OUT_DIR
    ap = argparse.ArgumentParser(description="Serve the grading review site with save support.")
    ap.add_argument("--out", default="grading_out", help="grading output folder")
    ap.add_argument("--port", type=int, default=7100)
    args = ap.parse_args(argv)
    OUT_DIR = Path(args.out)
    if not (OUT_DIR / "review" / "index.html").is_file():
        print(f"未找到复核台 / review site not found: {OUT_DIR / 'review'}", file=sys.stderr)
        print("先运行批处理生成 / run the batch grader first.", file=sys.stderr)
        return 1
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"复核台 / review site: http://localhost:{args.port}/review/  "
          f"({OUT_DIR.resolve()})")
    print("改分后自动保存 / score edits save automatically. Ctrl+C 停止 / stop.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
