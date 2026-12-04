"""Model-agnostic grading pipeline for handwritten lab reports.

Pipeline:  .tex/.json rubric -> PDF -> page images -> page-map -> per-task
grading -> JSON/Markdown/CSV reports.
Any vision-capable model behind an OpenAI-compatible or Anthropic API works;
everything is driven by a YAML/JSON config file. See README.md.
"""
__version__ = "0.1.0"
