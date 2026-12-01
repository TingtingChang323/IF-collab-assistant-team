# Interthinking Coach: AI Support for Collaborative Group Discussion

CMU Heinz · Introduction to AI (Fall 2026) · Group 2 · Client: <!-- TODO(team): client name only if they approved; otherwise "a nonprofit civic-education organization" -->

**Supporting Interthinking in Group Discussion: An LLM-Based Multi-Agent Approach to Interpreting Collaborative Behaviors and Informing Coaching**

**Live app:** <!-- TODO: hosted URL --> · **Code demo:** [`demo/`](demo/) <!-- TODO: notebook / .py --> · **Project board:** <!-- TODO: link -->

## Why it matters
Discussion coaches want students to *think together*, not just take turns talking. Today, spotting collaborative moves means re-reading whole transcripts by hand, so coaching feedback comes late and stays vague. Our agent reads a discussion transcript, marks every collaborative move with verbatim evidence, lets the coach correct it, and returns a group-level report the coach can act on in the next session.

<!-- TODO: concept visual (before/after for the coach), e.g. docs/concept.png -->

## Scope
| In scope | Out of scope |
| --- | --- |
| English text transcripts of 3–6 person discussions | Audio input (planned) |
| 5 behaviors, multi-label per utterance (below) | Tone, emotion, or personality |
| Group-level coach report | Grading or ranking individual students |
| Local model; transcripts stay on the coach's machine | Real-time feedback during a live discussion |

| ID | Behavior | Counts | Does not count |
| --- | --- | --- | --- |
| B1 | Building on Ideas | Extends or combines someone else's idea | Plain "I agree" |
| B2 | Curious Questioning | Open question seeking others' views or reasons | Procedural or leading questions |
| B3 | Listening to Understand | Restates, summarizes, or checks what someone meant | "OK", "Mm-hmm" |
| B4 | Navigating Complexity | Acknowledges uncertainty, multiple views, or trade-offs | A bare "I don't know" |
| B5 | Inclusive Participation | Invites quiet members, notices missing voices | Assigning tasks |

## Platform workflow
```mermaid
flowchart LR
  A[Transcript] --> B[De-identify]
  B --> C[Agent labels<br/>every utterance]
  C --> D{{Coach reviews<br/>and corrects}}
  D --> E[Agent revises<br/>its reasoning]
  E --> F[Group metrics]
  F --> G[Coach report]
  D -. optional .-> H[Agent proposes<br/>codebook edits]
  H --> I{{Coach accepts<br/>or rejects}}
  I -. new version .-> C
```
- **Agent with 9 tools.** A local LLM (`gpt-oss:20b` via Ollama) drives the pipeline through tools such as `deidentify_transcript`, `identify_behaviors`, `request_human_review`, and `submit_coach_report`. Each tool checks the current step, so the agent cannot skip review or write the report early.
- **Human in the loop.** The coach's labels are final. The agent may only rewrite its evidence and rationale.
- **Codebook as the single source of truth.** [`codebook.md`](skills/collab-behav-assessment/codebook.md) (v1.3) defines each behavior with numbered rules. Human annotators and the label prompt both use it, and every label cites the rules it applies.
- **Code checks every model output.** Evidence must be a verbatim quote from the utterance, and a "responds to" link must point to an earlier utterance. Invalid output is sent back to the model with the errors.
- **Improvement loop.** After a review, the agent proposes codebook edits. The coach accepts, edits, or rejects each one, and code applies the change and bumps the version.

## Evaluation
Data: [DeliData](https://huggingface.co/datasets/gkaradzhov/DeliData) (Karadzhov et al., 2023), small groups solving a logic puzzle in an online chat. We use the 356 dialogues with 3+ speakers.

Development set, 150 utterances labeled by a human annotator:

| Labeler | Macro-F1 | Valid output (first try / after repair) |
| --- | --- | --- |
| Local `gpt-oss:20b` (our agent) | 0.36 | 93.3% / 96.7% |
| Claude (baseline) | 0.50 | — |

The human labels were revised after seeing model labels, so these scores are likely optimistic. A blind test set is in progress. <!-- TODO: replace with blind test results -->
Reproduce: `python scripts/eval_annotation/score_annotations.py --run 1110_dev --gold ting --pred gpt-oss-20b --baseline claude`

## Responsible AI
- **Privacy by design:** names are replaced with Speaker A/B/C before any model call, and real names stay in a private folder that the API never returns. The model runs locally, so transcripts never leave the machine.
- **Human judgment is final:** the coach confirms every label before the report, and no codebook change is applied without the coach's approval.
- **No judgments about individuals:** the report describes the group, never ranks students, and never labels tone or personality. Code rejects report text that contains names.
- **Grounded output:** every label carries a verbatim quote that code verifies.
- **Guardrails you can see:** a UI toggle runs the same transcript with and without protections (name removal, prompt-injection defense, evidence checks) to show what each one prevents.
- **Why the live app is hosted this way:** to keep transcripts off third-party servers and the model local, the app runs on a team laptop and is shared through a Cloudflare Tunnel that exposes only the app's port and requires a passcode. The hosted version uses synthetic or de-identified discussions only.
- **Known limits:** trained and tested on puzzle-solving chats, not classroom speech; rare behaviors (B3) have too few examples to score reliably.

## Run it
**First-time setup** (once, from the repo root)
```bash
brew install ollama && ollama pull gpt-oss:20b       # or https://ollama.com; model is ~13 GB
conda env create -n <your-env-name> -f environment.yml
npm --prefix web install && npm --prefix web run build
```
After pulling new changes: `conda env update -n <your-env-name> -f environment.yml --prune` and rebuild the frontend.

**Each run**
```bash
ollama serve                                          # skip if the Ollama app is already running
conda activate <your-env-name>
python -m ifcollab                                    # open http://127.0.0.1:8000
```
Pick a sample discussion, press **Start analysis**, review the labels, and read the report. For the guardrail demo, run the `Guardrail demo` sample with **Safety guardrails** on, then off.
Tests: `python -m pytest` and `npm --prefix web run test`.

**Share with a public link** (optional; synthetic data only)
```bash
brew install cloudflared                              # once
IF_PASSCODE=<choose-a-passcode> python -m ifcollab    # every request now needs the passcode
cloudflared tunnel --url http://127.0.0.1:8000        # prints a public https://….trycloudflare.com link
```
Visitors enter the passcode as the password (any username). Share it directly, never in the repo. The link changes each time the tunnel restarts.

## Repository layout
```
skills/collab-behav-assessment/   codebook, behaviors.json, few-shot examples, SKILL.md, prompt templates
src/ifcollab/                     domain → services → agent (tools, loop) → api (FastAPI + SSE)
web/                              React + TypeScript frontend
scripts/                          offline steps: data, labeling, evaluation, feedback digest
data/                             DeliData, gold label sets, demo discussions
tests/                            pytest
```

## What's next
- **Audio input:** speech-to-text with speaker separation, so coaches can upload recordings.
- **Real discussions:** test the agent on transcripts of real student group discussions, not only online puzzle chats.
- **Pre/post evaluation:** measure whether the coaching reports actually help, both for coaches (better feedback) and for students (more collaborative behaviors in later discussions).

## Team
| Name | GitHub | Role | Expertise and experience |
| --- | --- | --- | --- |
| Ting Ting Chang | [@TingtingChang323](https://github.com/TingtingChang323) | Technical build, presentation and design, client communication | Machine learning and agentic AI projects |
| Aneesha Manke | [@aneeshamanke](https://github.com/aneeshamanke) | Technical build, communication | Data scientist with previous agentic AI work |
| Jing Li | [@JingRachel](https://github.com/JingRachel) | Technical build | AI-assisted coding, data analysis, technical problem-solving |
| Ruofan (Frank) Wang | [@Chocolette001](https://github.com/Chocolette001) | Flexible role | AIM student at CMU Heinz who picks up new tools quickly |
| Mohd Danish Multani | [@CMU-Danish-Multani](https://github.com/CMU-Danish-Multani) | Technical build, project management | Handling projects end to end |

## References
- Wang, X., Kim, H., Rahman, S., Mitra, K., & Miao, Z. (2024). Human-LLM collaborative annotation through effective verification of LLM labels. *Proceedings of the CHI Conference on Human Factors in Computing Systems (CHI '24)*. https://doi.org/10.1145/3613904.3641960
- Tran, D., & Kiela, D. (2026). Single-agent LLMs outperform multi-agent systems on multi-hop reasoning under equal thinking token budgets. *arXiv:2604.02460*.
- Karadzhov, G., Stafford, T., & Vlachos, A. (2023). DeliData: A dataset for deliberation in multi-party problem solving. *Proceedings of the ACM on Human-Computer Interaction, 7*(CSCW2), Article 265.
