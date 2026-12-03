# CLAUDE.md

Context for Claude Code. Decisions as of 2026-11-14 (v3: human-in-the-loop agent).

This file is a living document. As implementation progresses, update it whenever we make a decision or change one (tech stack, data format, file structure, scope). Keep it concise and current, and remove anything outdated.

## Your role
Act as a professional full-stack engineer and AI researcher on this team:
- Research feasible approaches when we face an open technical question, and explain the trade-offs before choosing
- Help build the system with clean, efficient, well-tested code

## Project
- CMU Heinz, Introduction to AI (Fall 2026), final project, Group 2. Client: Interactivity Foundation (IF)
- Title: "Supporting Interthinking in Group Discussion: An LLM-Based Multi-Agent Approach to Interpreting Collaborative Behaviors and Informing Coaching"
- Background: IF wants to automate how collaborative behaviors in student group discussions are identified and analyzed. The system produces a report for the coach, who uses it to adjust their teaching so students learn better and collaborate more
- Goal: recorded small-group discussion (3 to 6 people, English) → group-level coach report on 5 collaborative behaviors
- Timeline: final presentation in early December. Keep the current scope small and demo-able, but design the system to scale, with a clean, well-organized code and data structure
- Confidential: keep the repo private; never share client details outside the team, TA, and instructor

## Decisions
- Pipelines: 1. data + labeling; 2. inference: transcript → de-id → agent labels → human review → agent revises → metrics → coach report (audio later); 3. improvement loop: feedback digest (scripts), and in the app: review (opt-in checkbox) → after the report, the LLM proposes rule edits/additions → the coach accepts, edits, or rejects each → code writes `codebook.md` (version +0.1, changelog in the Version line)
- Human labels are final: the agent may only rewrite evidence / rationale and add a note. LLM judge removed
- Coach UI shows status only; tool calls go to the terminal and `events.jsonl`. Report text must pass `report.check_sections`; evidence tables are made by code
- Labels are multi-label per utterance: any of B1 to B5, or None. Behavior list lives only in `behaviors.json`
- Build the post-transcript stages first; add audio handling later
- Data: use public datasets first; generate dialogues with an LLM only for behaviors that lack examples

## 5 behaviors
| ID | Behavior | Counts | Does not count |
| --- | --- | --- | --- |
| B1 | Building on Ideas | Extends or combines someone else's idea | Plain "I agree" |
| B2 | Curious Questioning | Open question seeking others' views or reasons | Procedural or leading questions |
| B3 | Listening to Understand | Restates, summarizes, or checks what someone meant | "OK", "Mm-hmm" |
| B4 | Navigating Complexity | Acknowledges uncertainty, multiple views, or trade-offs | A bare "I don't know" |
| B5 | Inclusive Participation | Invites quiet members, notices missing voices | Assigning tasks |

Labeling rules: judge only from the utterance and its nearby context; never label tone, emotion, or personality; refer to speakers as Speaker A / B / C.

## Data
Currently testing on one public dataset, DeliData:
- Load with `load_dataset("gkaradzhov/DeliData")`. License CC BY 4.0 (cite Karadzhov et al., 2023)
- 500 dialogues (one TSV each), 14,003 messages, 3.16 speakers on average
- Small groups chatting online to solve a logic puzzle (Wason card task), so the text is short and informal
- `scripts/data/download_delidata.py` → `data/delidata/raw/` (original 500 TSVs + README; never edit, rebuild from here) and `data/delidata/interim/delidata.parquet` (all TSVs merged, no cleaning). Both git-tracked, 17,610 rows = 14,003 `MESSAGE` + 3,107 `SUBMIT` + 500 `INITIAL` (system rows; drop)
- Columns: `group_id`, `message_id`, `message_type`, `origin` (animal pseudonym, e.g. Cat), `original_text`, `clean_text`, `annotation_type`, `annotation_target`, `annotation_additional`, `team_performance`, `performance_change`, `sol_tracker_*`
- Speakers per dialogue: 2 → 144, 3 → 192, 4 → 109, 5 → 52, 6 → 3. In scope (3+ speakers): 356 dialogues, 11,375 messages. Messages/dialogue median 25; words/message median 7
- Use `original_text`, not `clean_text` (`clean_text` masks card values as `<CARD>`, which hides what is being built on). Some texts are wrapped in `'...'` with `''` escaping: strip when converting
- Pseudonyms also appear inside text (`@Dolphin`, `Unicorn?`): map them to Speaker A/B/C in text too
- Existing DeliData annotations (not our labels, weak hints only): `annotation_type` Probing 1,738 / Non-probing-deliberation 8,990 / unannotated 2,864; `annotation_target` Reasoning, Solution, Agree, Disagree, Moderation; `annotation_additional` includes `solution_summary` (353, ~B3?), `consider_opposite` (42, ~B4?), `specific_addressee`. Probing+Moderation (e.g. "any objections or other ideas?") is closest to B2/B5

## Environment
- Conda env `if-collab`, Python 3.11 (broad library support: Presidio, HF `datasets`, Anthropic SDK)
- Defined in `environment.yml`; add every new dependency there. Current: pandas, datasets, scikit-learn, nodejs (frontend build); pip: ollama, fastapi, uvicorn, python-multipart, pytest, httpx, and this repo (`-e .`, from `pyproject.toml`)
- Ollama (Homebrew or https://ollama.com). Default model: `gpt-oss:20b` (`IF_MODEL` to change). `qwen3.8:27b` was tested and rejected (2026-11-11): Metal out-of-memory once the codebook is in the prompt (even `num_ctx` 8192), and Ollama returns 501 for structured output
- Setup: `conda env create -f environment.yml && conda activate if-collab`; after edits: `conda env update -f environment.yml --prune`
- Claude Code shells do not auto-activate conda: run Python with `conda run -n if-collab ...`

## Git workflow
- `main`: stable, demo-ready. Develop on a feature branch and merge to `main` by pull request when stable
- Local only (gitignored): `document/`, `.env` (API keys), `data/sessions/`, `data/feedback/`

## Tech stack
Python 3.11 (see Environment). LLM: local Ollama (`temperature=0`, `seed=42`, `num_ctx=16384`, `think=low`, all in `src/ifcollab/config.py`), so transcripts stay on this machine. Agent: own tool loop on `ollama.chat`, no framework. Backend: FastAPI + SSE, bound to 127.0.0.1. Live app (decided 2026-12-01, approved by TA): a Cloudflare Tunnel to that port, with `IF_PASSCODE` set (HTTP Basic Auth on every request; unset = no login for local use); synthetic data only. Frontend: `web/`, Vite + React 18 + TypeScript + Tailwind v4 + TanStack Query; FastAPI serves the build in `web/dist/` (gitignored) with an SPA fallback. Model and transcript text reach the page only as escaped React text (`react/no-danger` lint rule); the report stays in a sandboxed iframe.

## Data format
- Labeling output (LLM and human): JSON per utterance, defined in codebook Section 5 (`utt_id`, `labels[{label, rules, evidence, responds_to}]`, `none_rule`, `rationale`)
- Gold runs: `utterances.csv` + `annotations/<annotator>.jsonl` joined on `utt_id`; `labeled_<annotator>.csv` (B1 to B5 0/1) is derived by code
- Web session (`data/sessions/<id>/`): `session.json` (step, versions, reviewer, `title`, `parent` = id of the session it re-runs or null; listed by `store.summaries`, only `SUMMARY_FIELDS` leave the server), `transcript.csv` (de-identified), `labels/agent|human|final.jsonl`, `review/export_*.json` + `diff.json`, `events.jsonl`, `report.md|html`, `improve/proposal.json` (state `improve`: requested, status waiting/analyzing/ready/applied/declined/failed, base_codebook, applied_version). Real names and the raw upload stay in `private/` and are never returned by the API
- Code checks every label: `evidence` must be a verbatim substring of the target; `responds_to` must be an earlier utterance
- Human annotations: `label` required; `rules`, `evidence`, `rationale` optional (validated only when filled). Agreement (kappa) is computed on B1 to B5 0/1 only

## Evaluation plan (decided 2026-11-10)
- Gold set: ~150 utterances from 6 to 8 new dialogues (stratified via DeliData hints so B1/B3/B4 appear) + the 38 pilot utterances; human labels blind (never sees model labels)
- Claude labels the same set inside Claude Code (no API key) → human vs Claude agreement; review only disagreements
- Local LLM (now `gpt-oss:20b`) labels the same set → scored vs human gold (Claude = baseline) with `scripts/eval_annotation/score_annotations.py`. If good enough, it does bulk labeling
- `gold/1110_dev` is for tuning only: `ting.jsonl` was edited after seeing Claude's labels (not blind), and codebook v1.2 examples come from it. Final scores need a new blind test set

## File structure
- `scripts/<pipeline>/`: offline runnable steps, one script per task, run from repo root (e.g. `python scripts/data/download_delidata.py`). Scripts may import `ifcollab`; the platform never imports scripts. Subfolders: `data/` (download, build utterances, select dev set, `label_with_ollama`, `build_labeled_set`, `validate_annotations`, `build_few_shot --check`), `eval_annotation/` (`score_annotations`: annotator vs annotator), `review_annotation/` (`feedback_digest`, `import_feedback`)
- Build the frontend once (`npm --prefix web install && npm --prefix web run build`), then start the web app with `python -m ifcollab [--verbose]` (`src/ifcollab/__main__.py`; exits if `web/dist` is missing). Frontend dev: `npm --prefix web run dev` (proxies `/api` to :8000). Checks: `npm --prefix web run lint|typecheck|test`
- This worktree's editable install may point at another checkout: run pytest with `conda run -n if-collab env PYTHONPATH=src pytest`
- `src/ifcollab/` (layered; each layer imports only from layers above it):
    - `config.py` (paths, model, Ollama options, passcode, limits), `store.py` (session files on disk)
    - `domain/`: `behaviors` (loads `behaviors.json`), `codebook`, `few_shot`, `schema`, `quotes` (verbatim match that treats look-alike hyphens, spaces and quotes as equal, then keeps the transcript's characters; used by the evidence and report quote checks)
    - `services/`: `deid`, `identify/` (`base` interface + `llm` Ollama identifier), `validation`, `review` (export + diff), `metrics`, `report`, `digest`, `codebook_update` (build_context → propose (only LLM call; required `target` field) → validate (rule ids, old text from the file, next free id, no 6-word copy of the transcript, no Speaker X) → apply (only that line + version lines, refused if the codebook changed since the proposal or a run is active))
    - `agent/`: `session` (state machine), `tools` (9 tools), `loop` (own tool loop on `ollama.chat`; malformed tool-call JSON is sent back as a `bad_tool_call` event for retry)
    - `api/server.py`: FastAPI routes + SSE events
    - Add a module only when code is shared by 2+ callers
- `web/src/`: `api/` (`client`, `types`, `hooks`), `components/` (`ui/` primitives, `layout/`, shared chips/stepper, `brand.tsx`: the only place for the client logo and speech-bubble motif), `assets/` (logo crops from `IF-company-logo.png`; navy background, so only on `navy-theme`), `pages/` (`Home` at `/`, `NewAnalysis`, `CodebookPage`, `session/`), `lib/` (pure logic + vitest: `highlight`, `review`, `sessions`, `stages`, `codebook`: rule anchors `#rule-B1-C2`, sections, search), `styles/index.css` (color tokens, light/dark; palette from the client's brand art: navy `#252f70`, gold accent, coral, periwinkle, pink; `.navy-theme` = sidebar and page banners; headings in bundled Lexend). Client logo shown with the team's go-ahead (decided 2026-12-01). `tests/`: pytest (domain, labeler, services, store, agent, api)
- `skills/collab-behav-assessment/`: `codebook.md` (single source of truth for rules; used by human annotators and the label prompt), `behaviors.json` (the only behavior list: id, name, color, coach-facing definition), `few_shot.jsonl` (examples in the label prompt), `SKILL.md` (agent instructions), `templates/` (`label_prompt.md`, `coach_report.md`, `codebook_update_prompt.md`)
- `notebooks/`: exploration only; nothing the pipeline depends on
- `data/<dataset>/`: one folder per source dataset (now `delidata/`); `raw/` untouched originals, `interim/` merged but uncleaned, `processed/` = `utterances.parquet` + `dialogues.parquet` (from `scripts/data/build_delidata_utterances.py`). `utt_id` = `delidata:<group_id[:8]>:<turn 3 digits>`
- `data/gold/<run>/` (e.g. `1110_dev/`, `1112_demo/`): `utterances.csv`, `manifest.json`, `annotations/<annotator>.jsonl` (git-tracked; the only place to edit labels), `labeled_<annotator>.csv` (derived, rebuild with `scripts/data/build_labeled_set.py --run <run> --annotator <who>`), `review/`, `llm_logs/`, `eval/`
- `data/demo/`: synthetic demo input (`speaker`, `text` CSVs, incl. `guardrail_demo.csv`). Gitignored: `data/sessions/<id>/` (web app sessions), `data/feedback/` (digests; `codebook_changes/`: old-version snapshot `<version>_<ts>.md` + `<new version>.json` record per applied change)
- Root: `README.md`, `CLAUDE.md`, `environment.yml`, `pyproject.toml`, `.gitignore`; local only: `document/`

## Course rubric (all 7 must be demonstrated in the final submission)
| # | Requirement | Our plan |
| --- | --- | --- |
| 1 | Agentic workflow | Agent runs the pipeline through tools in two runs around a human review step; Claude Code for development |
| 2 | Pretrained or self-trained model | Local LLM via Ollama (labeling, revision, report, orchestration); later STT, Presidio NER |
| 3 | 5+ custom tools with LLM-facing docstrings that make the agent more deterministic | 9 tools in `src/ifcollab/agent/tools.py` (`get_session_status`, `load_transcript`, `deidentify_transcript`, `identify_behaviors`, `request_human_review`, `get_review_feedback`, `submit_revision`, `compute_group_metrics`, `submit_coach_report`): step gating, schema and evidence checks |
| 4 | Skill folder (`SKILL.md` and/or templates) | `skills/collab-behav-assessment/`: SKILL.md, codebook, behaviors.json, few_shot.jsonl, templates |
| 5 | Evaluation methods | Precision / recall / F1 and kappa against the human gold set, Claude as baseline (`scripts/eval_annotation/score_annotations.py`); per-session human diff + feedback digest |
| 6 | Protect client data or simulate data (explain quality checks) | De-identification; public data; human-checked synthetic data; real names kept in `private/`, never sent to the API |
| 7 | Safety guardrails, shown with vs without | `guardrails` session flag (UI toggle, `data/demo/guardrail_demo.csv`): name removal, prompt-injection defense in the label prompt, evidence verification, report checks (no names, no individual judgments) |
