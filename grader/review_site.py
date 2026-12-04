# -*- coding: utf-8 -*-
"""Generate a static review site: click a grading point -> see the original pages.

Output: <out>/review/index.html + data.js. Serve the <out> directory.
Students may come from several report folders (experiments): each carries
``source_dir`` and an ``img_base``; the header dropdown switches between them,
the search box filters students by name / ID substring, and each point card
has a score-edit row with an optional note (saved via ``grader.serve``'s
POST /api/grade).
"""
from __future__ import annotations

import json
from pathlib import Path

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<title>实验报告批改复核台 / Grading Review</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--bg:#f5f6f8;--card:#fff;--line:#e3e6ea;--accent:#2563eb;--bad:#dc2626;--warn:#d97706;--ok:#16a34a;--man:#7c3aed}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:"Segoe UI","Microsoft YaHei",sans-serif;background:var(--bg);height:100vh;display:flex;flex-direction:column}
header{padding:10px 16px;background:#1f2937;color:#fff;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
header h1{font-size:16px}
header .meta{font-size:12px;color:#cbd5e1}
header select{font-size:13px;padding:3px 8px;border-radius:6px;border:none;max-width:220px}
header input[type=text]{font-size:13px;padding:4px 10px;border-radius:6px;border:none;min-width:210px}
main{flex:1;display:flex;min-height:0}
#side{width:230px;border-right:1px solid var(--line);overflow-y:auto;background:var(--card)}
#side .stu{padding:10px 14px;border-bottom:1px solid var(--line);cursor:pointer;font-size:14px}
#side .stu:hover{background:#eef2ff}
#side .stu.active{background:var(--accent);color:#fff}
#side .stu .score{float:right;font-weight:600}
#side .stu .src{font-size:11px;color:#9ca3af;margin-top:2px}
#side .stu.active .src{color:#dbeafe}
#content{flex:1;display:flex;min-width:0}
#points{width:44%;overflow-y:auto;padding:12px;border-right:1px solid var(--line)}
#viewer{flex:1;overflow-y:auto;padding:12px;background:#e5e7eb}
h3.pt-title{font-size:14px;margin:14px 0 6px;color:#374151;border-bottom:1px dashed var(--line);padding-bottom:4px}
.point{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 10px;margin-bottom:8px;cursor:pointer}
.point:hover{border-color:var(--accent)}
.point.sel{border-color:var(--accent);box-shadow:0 0 0 2px rgba(37,99,235,.25)}
.point .row1{display:flex;gap:8px;align-items:center;font-size:13px;flex-wrap:wrap}
.badge{font-size:11px;padding:1px 7px;border-radius:10px;color:#fff;white-space:nowrap}
.b-ok{background:var(--ok)}.b-part{background:var(--warn)}.b-zero{background:var(--bad)}.b-null{background:#6b7280}.b-man{background:var(--man)}
.conf{font-size:11px;color:var(--warn)}
.point .fb{font-size:12px;color:#4b5563;margin-top:4px;display:none}
.point.sel .fb{display:block}
.fb .en,.advice .en{color:#6b7280;font-style:italic}
.advice{font-size:12px;color:var(--accent);margin-top:4px;display:none}
.point.sel .advice{display:block}
.noteview{font-size:12px;color:var(--man);margin-top:4px;display:none}
.point.sel .noteview{display:block}
.edit{display:none;margin-top:6px;gap:6px;align-items:center;flex-wrap:wrap}
.point.sel .edit{display:flex}
.edit input{width:58px;font-size:13px;padding:2px 6px;border:1px solid var(--line);border-radius:6px}
.edit input.note{width:190px}
.edit .btn{padding:2px 10px;font-size:12px}
.edit .saved{font-size:12px;color:var(--ok)}
.toolbar{display:flex;gap:12px;align-items:center;margin-bottom:10px;font-size:13px;flex-wrap:wrap}
.toolbar label{cursor:pointer}
.btn{background:var(--accent);color:#fff;border:none;border-radius:6px;padding:5px 12px;font-size:13px;cursor:pointer;text-decoration:none}
.btn.gray{background:#6b7280}
#imgwrap{text-align:center}
#imgwrap img{max-width:98%;border:1px solid var(--line);background:#fff;display:none}
#imgwrap img.on{display:block}
.pagenav{display:flex;gap:10px;align-items:center;justify-content:center;margin:10px 0;font-size:14px}
.empty{color:#6b7280;font-size:14px;text-align:center;margin-top:40px}
</style>
</head>
<body>
<header>
  <h1>📋 实验报告批改复核台 / Grading Review</h1>
  <select id="expSel" onchange="setExp(this.value)"></select>
  <input type="text" id="q" placeholder="🔍 搜索姓名 / 学号 / Search name or ID"
         oninput="cur=null;renderSide()">
  <span class="meta" id="hdr"></span>
</header>
<main>
  <div id="side"><div class="empty">加载中… / Loading…</div></div>
  <div id="content">
    <div id="points"><div class="empty">← 选择学生 / Select a student</div></div>
    <div id="viewer"><div class="empty">点击左侧评分点，查看原始作业对应页面<br>Click a grading point to view the original page</div></div>
  </div>
</main>
<script src="data.js"></script>
<script>
const D = window.GRADE_DATA;
let cur = null, curPoint = null, curExp = "all", curList = [];
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const imgUrl = (s, n) => `${s.img_base}/pages/page_${String(n).padStart(2,"0")}.jpg`;

function badge(v){
  if (v.score === null) return `<span class="badge b-null">未判 / n/a</span>`;
  if (v.score === v.max) return `<span class="badge b-ok">${v.score}/${v.max}</span>`;
  if (v.score > 0) return `<span class="badge b-part">${v.score}/${v.max}</span>`;
  return `<span class="badge b-zero">${v.score}/${v.max}</span>`;
}
function visible(v, onlyLost, onlyFlag){
  if (onlyLost && !(v.score !== null && v.score < v.max)) return false;
  if (onlyFlag && (v.confidence === "high" || v.confidence === "manual")) return false;
  return true;
}
function matchExp(s){ return curExp === "all" || (s.source_dir || "") === curExp; }
function matchQ(s){
  const q = ($("#q") ? $("#q").value : "").trim().toLowerCase();
  return !q || s.student.toLowerCase().includes(q);
}
function renderExpSel(){
  const exps = [...new Set(D.students.map(s => s.source_dir || ""))].sort();
  $("#expSel").innerHTML = [`<option value="all">全部实验 / All (${D.students.length})</option>`]
    .concat(exps.map(e => {
      const n = D.students.filter(s => (s.source_dir || "") === e).length;
      const label = e || "（未分组 / ungrouped）";
      return `<option value="${esc(e)}" ${curExp===e?"selected":""}>${esc(label)} (${n})</option>`;
    })).join("");
}
function renderSide(){
  renderExpSel();
  curList = D.students.filter(s => matchExp(s) && matchQ(s));
  if (cur !== null && (cur >= curList.length || !matchQ(curList[cur]))) cur = null;
  $("#hdr").textContent = `${curList.length} / ${D.students.length} 名学生 / students`;
  $("#side").innerHTML = curList.length ? curList.map((s,i) =>
    `<div class="stu ${cur===i?"active":""}" onclick="pick(${i})">${esc(s.student)}<span class="score">${s.total}/${s.max}</span>` +
    `${curExp==="all"&&s.source_dir?`<div class="src">${esc(s.source_dir)}</div>`:""}</div>`).join("")
    : `<div class="empty">没有匹配的学生<br>No matching students</div>`;
}
function pointCard(v){
  const confMark = (v.confidence !== "high" && v.confidence !== "manual")
    ? `<span class="conf">⚠ 待复核 / review</span>` : "";
  const manMark = v.confidence === "manual" ? `<span class="badge b-man">已改分 / edited</span>` : "";
  const noteView = v.manual_note ? `<div class="noteview">📝 改分备注 / note: ${esc(v.manual_note)}</div>` : "";
  return `
      <div class="point" id="p_${v.id}" onclick="pickPoint('${v.id}')">
        <div class="row1">${badge(v)} <b>${esc(v.id)}</b> ${manMark} ${confMark}</div>
        <div class="fb">${esc(v.feedback)}${v.feedback_en ? `<br><span class="en">${esc(v.feedback_en)}</span>` : ""}</div>
        ${v.advice ? `<div class="advice">💡 ${esc(v.advice)}${v.advice_en ? `<br><span class="en">${esc(v.advice_en)}</span>` : ""}</div>` : ""}
        ${noteView}
        <div class="edit">
          <input type="number" class="sc" min="0" max="${v.max}" value="${v.score ?? ""}" title="改分 / new score (0–${v.max})">
          <input type="text" class="note" placeholder="改分备注（可选）/ note (optional)" value="${esc(v.manual_note || "")}">
          <button class="btn ebtn" onclick="event.stopPropagation();saveScore('${v.id}',this)">保存 / Save</button>
          <span class="saved"></span>
        </div>
      </div>`;
}
function renderPoints(){
  const s = curList[cur];
  if (!s){ $("#points").innerHTML = `<div class="empty">← 选择学生 / Select a student</div>`; return; }
  // 保留筛选勾选状态（重建 innerHTML 前读取，重建后写回）
  const fL = $("#fLost"), fF = $("#fFlag");
  const onlyLost = fL ? fL.checked : false, onlyFlag = fF ? fF.checked : false;
  const tasks = [];
  s.points.forEach(v => { if (!tasks.includes(v.task_title)) tasks.push(v.task_title); });
  const nLost = s.points.filter(v=>v.score!==null&&v.score<v.max).length;
  let html = `<div class="toolbar">
    <label><input type="checkbox" id="fLost" ${onlyLost?"checked":""} onchange="renderPoints()"> 只看扣分点 / Lost only</label>
    <label><input type="checkbox" id="fFlag" ${onlyFlag?"checked":""} onchange="renderPoints()"> 只看待复核 / Needs review</label>
    <span>共 ${s.points.length} 点 / points，扣 ${nLost} 点 / lost</span>
  </div>`;
  tasks.forEach(t => {
    const vs = s.points.filter(v => v.task_title === t && visible(v, onlyLost, onlyFlag));
    if (!vs.length) return;
    html += `<h3 class="pt-title">${esc(t)}</h3>` + vs.map(pointCard).join("");
  });
  $("#points").innerHTML = html || `<div class="empty">没有符合筛选条件的评分点<br>No points match the filter</div>`;
}
async function saveScore(id, btn){
  const s = curList[cur];
  const v = s.points.find(x => x.id === id);
  const box = btn.parentElement;
  const raw = box.querySelector("input.sc").value.trim();
  const note = box.querySelector("input.note").value.trim();
  const score = raw === "" ? null : parseInt(raw, 10);
  if (score !== null && (isNaN(score) || score < 0 || score > v.max)){
    alert(`分数须为 0–${v.max} 的整数 / score must be an integer 0–${v.max}`); return;
  }
  btn.disabled = true;
  try{
    const r = await fetch("../api/grade", {method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({student: s.student, source_dir: s.source_dir || "",
                            id: id, score: score, note: note})});
    const res = await r.json();
    if (!r.ok || !res.ok) throw new Error(res.error || ("HTTP " + r.status));
    v.score = res.score; v.confidence = "manual"; v.manual_note = note;
    s.total = res.total;
    box.querySelector(".saved").textContent = "✓ 已保存 / saved";
    renderSide();
    const keep = curPoint; renderPoints(); if (keep) pickPoint(keep);
  }catch(e){
    alert("保存失败 / save failed: " + e.message +
          "\n\n改分需要用自带服务器启动：\nPlease start the site with:\n  python -m grader.serve --out grading_out --port 7100");
  }
  btn.disabled = false;
}
function pickPoint(id){
  curPoint = id;
  document.querySelectorAll(".point.sel").forEach(e => e.classList.remove("sel"));
  const el = $("#p_" + CSS.escape(id)); if (el) el.classList.add("sel");
  const s = curList[cur];
  const v = s.points.find(x => x.id === id);
  const pages = s.page_map[v.task_id] || [];
  $("#viewer").innerHTML = pages.length ? `
    <div class="pagenav">
      <button class="btn gray" onclick="step(-1)">← 上一页 / Prev</button>
      <span id="pgLabel">第 1 / ${pages.length} 页（报告第 ${pages[0]} 页）/ Page 1 / ${pages.length} (report p.${pages[0]})</span>
      <button class="btn gray" onclick="step(1)">下一页 / Next →</button>
    </div>
    <div id="imgwrap">${pages.map((p,i) =>
      `<img data-i="${i}" src="${imgUrl(s,p)}" ${i===0?'class="on"':''}>`).join("")}</div>`
    : `<div class="empty">该任务没有关联页面<br>No pages linked to this task</div>`;
  window._pages = pages; window._pi = 0;
  $("#viewer").scrollTop = 0;
}
function step(d){
  const imgs = document.querySelectorAll("#imgwrap img");
  if (!imgs.length) return;
  window._pi = (window._pi + d + imgs.length) % imgs.length;
  imgs.forEach(im => im.classList.toggle("on", +im.dataset.i === window._pi));
  const p = window._pages[window._pi];
  $("#pgLabel").textContent = `第 ${window._pi+1} / ${imgs.length} 页（报告第 ${p} 页）/ Page ${window._pi+1} / ${imgs.length} (report p.${p})`;
}
function setExp(e){
  curExp = e; cur = null; curPoint = null;
  renderSide(); renderPoints();
  $("#viewer").innerHTML = `<div class="empty">点击左侧评分点，查看原始作业对应页面<br>Click a grading point to view the original page</div>`;
}
function pick(i){
  cur = i; curPoint = null;
  renderSide(); renderPoints();
  $("#viewer").innerHTML = `<div class="empty">点击左侧评分点，查看原始作业对应页面<br>Click a grading point to view the original page</div>`;
}
renderSide();
</script>
</body>
</html>
"""


def _point_for_js(v: dict) -> dict:
    """Normalize one verdict for the review site (backward compat with old single-language JSON)."""
    return {
        "id": v["id"], "task_id": v["task_id"], "task_title": v["task_title"],
        "score": v["score"], "max": v["max"],
        "confidence": v.get("confidence", "low"),
        "feedback": (v.get("feedback_zh") or v.get("feedback") or "").strip(),
        "feedback_en": (v.get("feedback_en") or "").strip(),
        "advice": (v.get("advice_zh") or v.get("advice") or "").strip(),
        "advice_en": (v.get("advice_en") or "").strip(),
        "manual_note": (v.get("manual_note") or "").strip(),
    }


def _img_base(d: dict) -> str:
    """Image folder for this student: namespaced by source_dir for new results,
    plain _work/<student> for legacy ones (graded before the folder tag existed)."""
    student, src = d["student"], (d.get("source_dir") or "")
    return f"../_work/{src}/{student}" if src else f"../_work/{student}"


def collect_students(out_dir: str | Path) -> list[dict]:
    """Load every per-student result JSON under out_dir (any experiment folder)."""
    out_dir = Path(out_dir)
    students = []
    for jf in sorted(out_dir.glob("**/*.json")):
        if jf.stem == "batch_summary" or "review" in jf.parts or "_work" in jf.parts:
            continue
        try:
            d = json.loads(jf.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        students.append({
            "student": d["student"], "total": d["total"], "max": d["max"],
            "source_dir": d.get("source_dir", ""),
            "img_base": _img_base(d),
            "page_map": d["page_map"],
            "points": [_point_for_js(v) for v in d["points"]],
        })
    return students


def write_data_js(out_dir: str | Path, students: list[dict] | None = None) -> Path:
    """(Re)write review/data.js. Pass ``students`` to skip re-scanning the JSONs."""
    out_dir = Path(out_dir)
    review = out_dir / "review"
    review.mkdir(parents=True, exist_ok=True)
    if students is None:
        students = collect_students(out_dir)
    (review / "data.js").write_text(
        "window.GRADE_DATA = " + json.dumps({"students": students}, ensure_ascii=False) + ";",
        encoding="utf-8")
    return review / "data.js"


def build_review_site(out_dir: str | Path) -> Path:
    out_dir = Path(out_dir)
    review = out_dir / "review"
    review.mkdir(parents=True, exist_ok=True)
    write_data_js(out_dir)
    (review / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    return review
