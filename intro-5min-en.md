# Lab Report Grading Agent — 5-Minute Introduction Script (English)

*Speaking pace ~145 words/min, total ~730 words. Time markers are approximate.*

---

## 1. Opening: the problem (0:00 – 0:40)

Good morning, everyone. Let me start with a number: fifteen minutes. That is roughly how long it takes to grade one handwritten physics lab report properly — reading every page, checking every calculation against the marking scheme, and writing feedback the student can actually use.

Now multiply that by a class of thirty-six students. That is nine hours of concentrated work, usually spread over several days. And here is the uncomfortable part: by report number thirty, your standard is no longer the same as it was on report number one.

Today I want to show you a tool that compresses those nine hours into a single afternoon — without giving up control of a single mark.

## 2. What it is (0:40 – 1:30)

This is an AI grading agent for handwritten lab reports. Each student hands in one scanned PDF. The teacher's marking scheme — the one they already use, with every point, its marks, its criterion, and the model answer — is written in a plain text file.

The agent returns, for every student: a score for each of the marking points, the reason behind every deduction, the total, and a bilingual feedback document — praise first, then each lost point with concrete advice, then things to watch out for, and an encouraging close.

One important thing to say early: **the AI does not invent the grading standard.** The standard comes entirely from the teacher's rubric. The model's only job is to go to the student's paper and find the evidence.

## 3. How it works (1:30 – 2:20)

Under the hood there are three steps. First, the agent reads the scanned pages and maps which pages belong to which task. Second, a vision model grades every marking point against its criterion, looking only at the relevant pages. Third, it writes the summary and the feedback.

It is model-agnostic: it works with any vision model behind an OpenAI-compatible API or Anthropic — GPT, Claude, Kimi, DeepSeek, a local model, anything that can see images. Switching models is a two-line config change; in our setup it simply follows the model we already use for our coding assistant.

Grading is lenient by default — the same generous conventions we use by hand: if the method is right and the numbers follow the student's own data, they get the marks, even if the final value differs from the answer key. A strict mode is one config flag away.

## 4. How to use it (2:20 – 3:40)

Using it takes four moves.

**First, install.** One script creates the environment, installs the dependencies, and generates the config file. The API key is read automatically from an environment variable or a config file.

**Second, grade.** Put the PDFs in one folder and run a single command. The tool lists the folders it finds; you pick one by number. From then on it is hands-off: about one to two minutes per student. If the run is interrupted — power cut, network drop — just run the same command again; everyone already graded is skipped, and no tokens are wasted.

**Third, look at the results.** Alongside the JSON files, you get a teacher report per student, a bilingual feedback document for the student, and a spreadsheet with the whole class.

**Fourth — and this is the part I care about most — the review site.** One command starts a local web page. You search a student by name or ID. You see every marking point with its score. And when you click any point, the original scanned page appears on the right, so you can flip to the exact page and check the model's claim against the student's actual handwriting. You can filter to lost points only, or to the points the model itself was unsure about. And if you disagree with any score, you type in the new score, optionally add a note — the total, the feedback document, and the class spreadsheet all update instantly, and the original model score is kept for the record.

## 5. Why you can trust it (3:40 – 4:30)

Three design choices make this usable for real grading, not just demos.

Every judgment carries a confidence level. Anything the model is unsure about is *flagged* — never silently accepted — and lands directly in your review queue.

Every manual edit is an override with a paper trail: original score, new score, your note.

And the standard is applied identically to the first report and the thirty-sixth. The agent also handles multiple experiments in one workspace — Lab 1 and Lab 2 side by side, the same student in both without collisions — and if several colleagues grade on separate computers, one command merges everyone's results into a single review site.

## 6. Closing (4:30 – 5:00)

So, what is this, really? It is not a replacement for a teacher's judgment. It is the removal of the mechanical part — the page-turning, the arithmetic, the hunting for where the uncertainty calculation actually is — while keeping every single decision checkable, editable, and accountable.

Nine hours become one afternoon. The standard stays the teacher's. And every mark can still be defended, face to face, on the student's own paper.

Thank you. I am happy to show it live on a real report.

---

*File: `intro-5min-en.md` · 配套中文演示分镜见 `demo-video-script.md`*
