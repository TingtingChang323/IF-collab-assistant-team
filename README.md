# IF Collaborative Behavior Assistant

CMU Heinz · Introduction to AI (Fall 2026) · Group 2 · Client: Interactivity Foundation

**Supporting Interthinking in Group Discussion: An LLM-Based Multi-Agent Approach to Interpreting Collaborative Behaviors and Informing Coaching**

Turns a recorded small-group discussion (3–6 people, English) into a group-level coach report on five collaborative behaviors:

| ID | Behavior |
| --- | --- |
| B1 | Building on Ideas |
| B2 | Curious Questioning |
| B3 | Listening to Understand |
| B4 | Navigating Complexity |
| B5 | Inclusive Participation |

## Codebook
`skills/collab-behav-assessment/codebook.md` defines each behavior: what counts, what does not, labeling rules, and examples. Human annotators and the agent's label prompt both follow it. The behavior list itself (names, colors, coach-facing definitions) is in `behaviors.json` in the same folder.

## First-time setup
```bash
brew install ollama                       # or download from https://ollama.com
ollama pull gpt-oss:20b                   # ~13 GB
conda env create -f environment.yml       # from the repo root
```
If you created `if-collab` before, update it instead: `conda env update -n if-collab -f environment.yml --prune`.

## Start the service
```bash
ollama serve                              # skip if the Ollama app is already running
conda activate if-collab
python -m ifcollab                        # add --verbose for full tool-call logs
```
Open http://127.0.0.1:8000, then:
1. Pick a sample (`data/demo/*.csv`) or upload a CSV with the columns `speaker` and `text` (3 to 6 speakers). Enter your reviewer name.
2. Press **Start analysis**. Run 1: the agent loads, de-identifies, and labels every utterance (about 5 seconds each), then hands over. Tool calls are logged in the terminal and in `data/sessions/<id>/events.jsonl`.
3. Review: check or uncheck behaviors per utterance and leave comments, then press **Export review**.
4. Run 2 starts automatically: the agent revises its reasoning, computes metrics, and writes the coach report.
5. Read or download the coach report (one HTML file).

Guardrail demo: pick the `Guardrail demo` sample and run it with **Safety guardrails** on, then off (UI toggle; no separate command).

Settings: `IF_MODEL` (default `gpt-oss:20b`), `IF_THINK` (default `low`), e.g. `IF_MODEL=other-model python -m ifcollab`.

## Repository layout
```
skills/collab-behav-assessment/   codebook.md, behaviors.json, few_shot.jsonl, SKILL.md, templates/
src/ifcollab/
  __main__.py                     starts the web app (python -m ifcollab)
  config.py, store.py
  domain/                         behaviors, codebook, few-shot, schema
  services/                       deid, identify/, validation, review, metrics, report, digest
  agent/                          session state machine, tools (9), loop
  api/server.py                   FastAPI + SSE
web/                              browser UI (no build step)
scripts/
  data/                           download, build, label_with_ollama, few-shot check
  eval_annotation/                score_annotations
  review_annotation/              feedback_digest, import_feedback
data/
  delidata/                       DeliData raw / interim / processed (rebuild: scripts/data/download_delidata.py)
  gold/<run>/                     human-labeled runs (1110_dev, 1112_demo)
  demo/                           sample discussions
  sessions/, feedback/            local only (gitignored)
CLAUDE.md                         context for Claude Code
tests/                            pytest
```

## Tests and labeling evaluation
Run the unit tests, then measure how well the local model labels behaviors.
```bash
python -m pytest
python scripts/data/label_with_ollama.py --run 1110_dev
python scripts/eval_annotation/score_annotations.py --run 1110_dev --gold ting --pred gpt-oss-20b --baseline claude
```

## Improvement loop
Turn reviewers' corrections from web sessions into improvements: summarize where the agent over- or under-labels, add reviewed sessions to the gold set, and check the few-shot examples after editing them.
```bash
python scripts/review_annotation/feedback_digest.py                                  # writes data/feedback/digest_<date>.md
python scripts/review_annotation/import_feedback.py --session <id> --run 1112_demo   # copy a reviewed session into gold annotations
python scripts/data/build_few_shot.py --check                             # after editing few_shot.jsonl
```

## Data
- [DeliData](https://huggingface.co/datasets/gkaradzhov/DeliData) (CC BY 4.0, Karadzhov et al., 2023)

> Private repository. Do not share client details outside the team, TA, and instructor.
