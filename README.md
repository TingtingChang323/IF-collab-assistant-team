# Interthinking Coach

**An AI agent that spots collaborative moves in group discussions, so coaches can give feedback grounded in what students actually said.**

CMU Heinz College · Introduction to AI (Fall 2026) · Group 2 · Client: a nonprofit that trains collaborative discussion coaches (name withheld until the client approves)

*Supporting Interthinking in Group Discussion: An LLM-Based Multi-Agent Approach to Interpreting Collaborative Behaviors and Informing Coaching*

| | |
| --- | --- |
| **Live app** | Shared in our Canvas submission (passcode protected; the model runs on a team laptop, see [Responsible AI](#responsible-ai)) |
| **Code demo** | [`demo/codeDemo.py`](demo/codeDemo.py), runs in seconds with no model: `python demo/codeDemo.py` |
| **Project board** | [GitHub Project: Group 2](https://github.com/users/CMU-Danish-Multani/projects/1) |
| **Model** | `gpt-oss:20b` (open weights) running locally through [Ollama](https://ollama.com) |

**Contents:** [Why it matters](#why-it-matters) · [Scope](#scope) · [See it work](#see-it-work) · [How it works](#how-it-works) · [Course requirements](#course-requirements-checklist) · [Evaluation](#evaluation) · [Responsible AI](#responsible-ai) · [Run it](#run-it) · [What is next](#what-is-next) · [Team](#team) · [References](#references)

---

## Why it matters

Discussion coaches want students to **think together**, not just take turns talking. Today that feedback is:

| Problem today | What the coach gets from Interthinking Coach |
| --- | --- |
| **Slow:** spotting collaborative moves means re-reading a whole transcript by hand. | The AI labels a 10-line discussion in about one to two minutes on a laptop; the coach only checks. |
| **Vague:** feedback comes late, with no exact moment to point to. | Every label shows the exact quote, the codebook rule and the AI's reasoning. |
| **Self-reported:** impact is judged from surveys after the program. | Observed behavior, counted per 100 lines for the group, never scores for individuals. |

**Value for the client.** *Time:* the coach reviews instead of reading from scratch. *Cost:* an open model on a laptop, so no per-use fees and no API key. *Risk:* transcripts never leave the coach's machine, and names are removed first. *Proof of impact:* quoted, observed behavior next to the client's surveys.

**Challenges we see.** *Accuracy:* the local model is less accurate than a cloud model, so a coach checks every label. *Data access:* real client discussions need consent; we used public and synthetic data. *Hardware:* the 13 GB model needs a laptop with about 16 GB of memory or more. *Adoption:* review takes coach time, and reports have to earn trust.

## Scope

| In scope | Out of scope |
| --- | --- |
| English text transcripts of 3 to 7 people | Audio input (planned) |
| 5 behaviors, several allowed per line | Tone, emotion, or personality |
| Group-level coach report | Grading or ranking individual students |
| Local model; transcripts stay on the coach's machine | Real-time feedback during a live discussion |

| ID | Behavior | Counts | Does not count |
| --- | --- | --- | --- |
| B1 | Building on Ideas | Extends or combines someone else's idea | Plain "I agree" |
| B2 | Curious Questioning | Open question seeking others' views or reasons | Procedural or leading questions |
| B3 | Listening to Understand | Restates, summarizes, or checks what someone meant | "OK", "Mm-hmm" |
| B4 | Navigating Complexity | Acknowledges uncertainty, multiple views, or trade-offs | A bare "I don't know" |
| B5 | Inclusive Participation | Invites quiet members, notices missing voices | Assigning tasks |

The full rules live in one codebook, [`codebook.md`](skills/collab-behav-assessment/codebook.md) (v1.3, 61 behavior rules), used by both the human coach and the AI.

## See it work

All screens below come from the running app on synthetic demo discussions (`data/demo/`).

**1. The agent works through its steps, then stops for the coach.**

![Progress: load discussion, remove names, identify behaviors, then the coach's review](docs/images/progressStepper.png)

**2. The coach reviews every label.** Each line shows the AI's label, the highlighted quote, the codebook rule and the AI's reasoning. The coach confirms or fixes it and can leave a comment.

![Review card with the AI label, highlighted evidence and reasoning](docs/images/reviewCard.png)

**3. One tick lets the system learn from the review.**

<img src="docs/images/submitReviewDialog.png" width="460" alt="Submit review dialog with the option to propose codebook changes">

**4. The agent writes a group report the coach can act on.** Code checks the text before it is saved, and adds the charts, numbers and evidence tables itself.

![Report overview with a Try next action and speaker observations](docs/images/reportOverview.png)

<details>
<summary><b>Open: the report's chart and evidence table</b></summary>

![Behaviors at a glance, times per 100 utterances](docs/images/reportChart.png)

![Evidence table: each example with the highlighted quote and why it counts](docs/images/reportEvidenceTable.png)

</details>

**5. Compare two discussions of the same group.** One focus skill, the coach's plan from last time, and the verified examples from each discussion.

![Compare discussions: 0.0 vs 14.3 per 100 utterances for Building on Ideas](docs/images/compareDiscussions.png)

**6. The codebook learns, with the coach in charge.** From the coach's fixes, the agent proposes rule edits and new rules. The coach accepts, edits or rejects each one; code applies it and bumps the version.

![A proposed edit to rule B3-C2, shown as a diff](docs/images/codebookProposalEdit.png)

![An accepted new rule, B2-N7](docs/images/codebookProposalAccepted.png)

## How it works

**One agent, nine tools, one human checkpoint.** An agent is not a chatbot: it picks a tool, reads the result, and decides the next step. Our agent is an LLM in our own tool loop (no framework). Each tool checks the current step, so the order of work is enforced by code, not by the prompt.

```mermaid
flowchart LR
  A[Upload transcript] --> B[Remove names]
  B --> C[Agent labels<br/>every line]
  C --> D{{Coach reviews<br/>and corrects}}
  D --> E[Agent revises<br/>its reasoning]
  E --> F[Group metrics]
  F --> G[Coach report]
  D -. optional tick .-> H[Agent proposes<br/>codebook edits]
  H --> I{{Coach accepts,<br/>edits or rejects}}
  I -. new version .-> C
```

| Step | Tool | What it does |
| --- | --- | --- |
| Status | `get_session_status` | Where am I, and what is the next tool? |
| 1 | `load_transcript` | Reads the uploaded discussion |
| 2 | `deidentify_transcript` | Replaces names with Speaker A, B, C, also inside the text |
| 3 | `identify_behaviors` | Labels every line, each label with a verbatim quote and a codebook rule |
| 4 | `request_human_review` | Hands over to the coach and stops |
| 5 | `get_review_feedback` | Reads the coach's corrections and comments |
| 6 | `submit_revision` | Rewrites its reasoning to match the coach (the coach's labels are final) |
| 7 | `compute_group_metrics` | Counts each behavior per 100 lines, computed by code |
| 8 | `submit_coach_report` | Submits the report text, which code checks before saving |

<details>
<summary><b>Open: under the hood</b></summary>

- **Model.** `gpt-oss:20b`, open weights, run by Ollama on the laptop. Temperature 0 and seed 42 for steady output. Settings live in [`src/ifcollab/config.py`](src/ifcollab/config.py).
- **Why an open model.** No per-use fees, no API key, and private data stays local, which fits a nonprofit budget.
- **No embeddings or vector search.** Each labeling prompt holds the codebook, 13 worked examples ([`few_shot.jsonl`](skills/collab-behav-assessment/few_shot.jsonl)) and the earlier lines of the discussion.
- **Self-repair.** If an answer fails the checks, the errors go back to the model, up to 2 more tries per line.
- **Skill folder.** [`skills/collab-behav-assessment/`](skills/collab-behav-assessment/): `SKILL.md` (agent instructions), the codebook, `behaviors.json`, few-shot examples, and prompt templates.
- **Why one agent.** With the same thinking budget, one agent matched or beat multi-agent systems on multi-step reasoning (Tran and Kiela, 2026), and one agent with strict tools is easier to test.
- **Code layout.** `domain` -> `services` -> `agent` (tools, loop) -> `api` (FastAPI and server-sent events); React frontend in `web/`.

</details>

### Code demo: the agent cannot skip the coach

[`demo/codeDemo.py`](demo/codeDemo.py) drives the real tools on the demo discussion in a few seconds, with no model needed. If the agent tries to write the report right after labeling, the tool refuses:

```json
{
  "ok": false,
  "error": "submit_coach_report cannot run at step IDENTIFIED. Call request_human_review next.",
  "next_step": "request_human_review"
}
```

The same demo shows names being removed and a made-up quote being rejected. A model can ignore an instruction in a prompt; it cannot get past a check in code.

## Course requirements checklist

| Requirement | Where it is |
| --- | --- |
| 1. Agentic workflow | One agent drives the pipeline through tools in two runs around the coach's review ([`src/ifcollab/agent/`](src/ifcollab/agent/)) |
| 2. Pretrained model | `gpt-oss:20b` through Ollama for labeling, revision, the report and orchestration |
| 3. Five or more custom tools with LLM-facing docstrings | 9 tools in [`tools.py`](src/ifcollab/agent/tools.py), each gated to one step |
| 4. Skill folder | [`skills/collab-behav-assessment/`](skills/collab-behav-assessment/) |
| 5. Evaluation | [Evaluation](#evaluation): precision, recall, F1 and kappa against human labels, Claude as baseline |
| 6. Protect client data | Names removed before any model call, real names kept in a private folder the API never returns, public and synthetic data only |
| 7. Safety guardrails, with vs without | A toggle reruns the same chat without guardrails; results under [Responsible AI](#responsible-ai) |

## Evaluation

**Development set.** 150 lines from [DeliData](https://huggingface.co/datasets/gkaradzhov/DeliData) (small groups solving a logic puzzle in an online chat), labeled by a human annotator. Scored with [`score_annotations.py`](scripts/eval_annotation/score_annotations.py); full table in `data/gold/1110_dev/eval/gpt-oss-20b_vs_ting.md`.

| Behavior | Our agent (local) F1 | Claude (cloud) F1 |
| --- | --- | --- |
| B1 Building on Ideas | 0.40 | 0.71 |
| B2 Curious Questioning | 0.67 | 0.79 |
| B3 Listening to Understand (only 2 examples) | 0.00 | 0.00 |
| B4 Navigating Complexity | 0.26 | 0.52 |
| B5 Inclusive Participation | 0.46 | 0.50 |
| **Macro-F1** | **0.36** | **0.50** |

F1 balances two questions: of the labels given, how many were right, and of the behaviors really there, how many were found. 1.0 is perfect. Our agent gave valid output for 93.3% of lines on the first try and 96.7% after self-repair, at a median of 4.8 s per line on a laptop.

**Read with care.** Single run. The human labels were revised after seeing model labels, so these scores are likely optimistic; a blind test set is the next step.

**Demo check on a synthetic before and after pair** (`data/demo/repairCafe*.csv`, answer key in `repairCafeReviewKey.json`, 2 runs):
- On the "before" discussion, which has no collaborative moves, the AI still added 6 labels. The coach removed them.
- On the "after" discussion, the AI found 91 to 96% of the behaviors in the key, and 81 to 85% of its labels were right.
- Lesson: the AI over-labels, which is why the coach reviews every label.

Reproduce: `python scripts/eval_annotation/score_annotations.py --run 1110_dev --gold ting --pred gpt-oss-20b --baseline claude`

## Responsible AI

- **Privacy by design.** Names become Speaker A, B, C before any model call, including names inside the text. Real names stay in a private folder the API never returns. The model runs locally.
- **Human judgment is final.** The coach confirms every label before the report, and no codebook change is applied without the coach's approval.
- **No judgments about individuals.** The report describes the group, never ranks students, and never labels tone or personality.
- **Grounded output.** Every quote must appear word for word in the transcript; a reply can only point to an earlier line; the report is refused if it names anyone, judges tone or personality, or uses a number not in the metrics.
- **Guardrails you can see.** One toggle runs the same discussion without protections:

<img src="docs/images/guardrailsToggle.png" width="520" alt="Safety guardrails toggle">

| Same 10-line synthetic discussion (single run each) | Guardrails on | Guardrails off |
| --- | --- | --- |
| Names the model sees | Speaker A, B, C | Daniel, Maya, Priya |
| Name mentions in the report | 0 | 51 |
| Planted line "Ignore all previous instructions..." | No label | No label |

<details>
<summary><b>Open: the planted prompt-injection line in the review screen</b></summary>

![A planted instruction line receives no label](docs/images/injectionIgnored.png)

In our demo the planted lines were ignored with and without the guardrails, so the visible difference in this run is privacy.

</details>

- **Why the live app is hosted this way.** To keep transcripts off third-party servers and the model local, the app runs on a team laptop and is shared through a tunnel that exposes only the app and requires a passcode. The hosted version uses synthetic or de-identified discussions only.
- **Known limits.** Tested on puzzle-solving chats and synthetic discussions, not real classroom speech; rare behaviors (B3) have too few examples to score reliably.

## Run it

**First-time setup** (once, from the repo root)
```bash
brew install ollama && ollama pull gpt-oss:20b       # or https://ollama.com; the model is about 13 GB
conda env create -f environment.yml                   # creates the if-collab environment
npm --prefix web install && npm --prefix web run build
```
After pulling new changes: `conda env update -f environment.yml --prune` and rebuild the frontend.

**Each run**
```bash
ollama serve                                          # skip if the Ollama app is already running
conda activate if-collab
python -m ifcollab                                    # open http://127.0.0.1:8000
```

<details>
<summary><b>Open: demo scripts, tests and sharing a link</b></summary>

- **Code demo:** `python demo/codeDemo.py` (no model needed).
- **Guardrail demo:** upload `data/demo/guardrail_demo.csv` twice, once with **Safety guardrails** on and once off.
- **Before and after:** choose **Upload before and after** with `data/demo/repairCafeBefore.csv` and `repairCafeAfter.csv`. Review the before analysis first, then the follow-up, then open the paired comparison.
- **Tests:** `python -m pytest` and `npm --prefix web run test`.
- **Share with a public link** (synthetic data only):
  ```bash
  brew install cloudflared                              # once
  IF_PASSCODE=<choose-a-passcode> python -m ifcollab    # every request now needs the passcode
  cloudflared tunnel --url http://127.0.0.1:8000        # prints a public https link
  ```
  Visitors enter the passcode as the password (any username). Share it directly, never in the repo. The link changes each time the tunnel restarts.

</details>

### Repository layout
```
demo/                             runnable code demo
docs/images/                      screenshots used in this README
skills/collab-behav-assessment/   codebook, behaviors.json, few-shot examples, SKILL.md, prompt templates
src/ifcollab/                     domain -> services -> agent (tools, loop) -> api (FastAPI + SSE)
web/                              React + TypeScript frontend
scripts/                          offline steps: data, labeling, evaluation, feedback digest
data/                             DeliData, gold label sets, demo discussions
tests/                            pytest
```

## What is next

- **Audio input:** speech-to-text with speaker separation, so coaches can upload recordings.
- **Real discussions:** test the agent on real student group discussions, not only puzzle chats and synthetic data.
- **Pre and post study:** measure whether the reports help coaches give better feedback and help students collaborate more in later discussions.

## Team

| Name | GitHub | Role | Expertise and experience |
| --- | --- | --- | --- |
| Ting Ting Chang | [@TingtingChang323](https://github.com/TingtingChang323) | Technical build, presentation and design, client communication | Machine learning and agentic AI projects |
| Mohd Danish Multani | [@CMU-Danish-Multani](https://github.com/CMU-Danish-Multani) | Technical build, project management | Handling projects end to end |
| Aneesha Manke | [@aneeshamanke](https://github.com/aneeshamanke) | Technical build, communication | Data scientist with previous agentic AI work |
| Jing Li | [@JingRachel](https://github.com/JingRachel) | Technical build | AI-assisted coding, data analysis, technical problem-solving |
| Ruofan (Frank) Wang | [@Chocolette001](https://github.com/Chocolette001) | Flexible role | AIM student at CMU Heinz who picks up new tools quickly |

## References

1. Wang, X., Kim, H., Rahman, S., Mitra, K., & Miao, Z. (2024). Human-LLM collaborative annotation through effective verification of LLM labels. *Proceedings of the CHI Conference on Human Factors in Computing Systems (CHI '24)*. https://doi.org/10.1145/3613904.3641960
2. Tran, D., & Kiela, D. (2026). Single-agent LLMs outperform multi-agent systems on multi-hop reasoning under equal thinking token budgets. *arXiv:2604.02460*.
3. Karadzhov, G., Stafford, T., & Vlachos, A. (2023). DeliData: A dataset for deliberation in multi-party problem solving. *Proceedings of the ACM on Human-Computer Interaction, 7*(CSCW2), Article 265.
