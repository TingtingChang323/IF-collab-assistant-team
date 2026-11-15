"""Convert merged DeliData into our unified utterance format.

Input:  data/delidata/interim/delidata.parquet  (from download_delidata.py)
Output: data/delidata/processed/utterances.parquet  one row per chat message
        data/delidata/processed/dialogues.parquet   one row per dialogue

What changes vs the source:
- Keeps only MESSAGE rows (SUBMIT/INITIAL are system rows).
- Speakers become "Speaker A", "Speaker B", ... in order of first message; roster members who never
  write a message get the next letters (they matter for B5, inclusive participation).
- Text = original_text (clean_text masks card values) with SQL-style quoting undone ('it''s' -> it's).
- Pseudonyms inside the text: roster members -> "Speaker X"; any other DeliData pseudonym -> "[NAME]".

Usage (from repo root): python scripts/data/build_delidata_utterances.py
"""

import re
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
IN_PATH = REPO_ROOT / "data" / "delidata" / "interim" / "delidata.parquet"
OUT_DIR = REPO_ROOT / "data" / "delidata" / "processed"


def unquote(text: str) -> str:
    """Undo the SQL-style quoting some messages have: 'don''t' -> don't."""
    if len(text) >= 2 and text.startswith("'") and text.endswith("'"):
        text = text[1:-1].replace("''", "'")
    return text.strip()


def parse_roster(initial_text: str) -> tuple[list[str], str]:
    """'Puffin,SYSTEM,Beaver&&8,7,B,A' -> (['Puffin', 'Beaver'], '8,7,B,A')."""
    names, cards = initial_text.split("&&")
    return [n for n in names.split(",") if n != "SYSTEM"], cards


def replace_names(text: str, speaker_of: dict[str, str], all_names: list[str]) -> str:
    """Replace pseudonyms (whole words, any case) with speaker labels or [NAME]."""
    for name in all_names:  # longest first, so "Guinea pig" is replaced before shorter names
        tag = speaker_of.get(name, "[NAME]")
        text = re.sub(rf"\b{re.escape(name)}\b", tag, text, flags=re.IGNORECASE)
    return text


def main() -> None:
    df = pd.read_parquet(IN_PATH)
    rosters = {r.group_id: parse_roster(r.original_text) for r in df[df.message_type == "INITIAL"].itertuples()}
    all_names = sorted({n for names, _ in rosters.values() for n in names} | set(df.loc[df.message_type == "MESSAGE", "origin"]),
                       key=len, reverse=True)

    utt_rows, dlg_rows = [], []
    for gid, msgs in df[df.message_type == "MESSAGE"].groupby("group_id", sort=False):
        roster, cards = rosters[gid]
        order = list(dict.fromkeys(msgs.origin)) + [n for n in roster if n not in set(msgs.origin)]
        speaker_of = {name: f"Speaker {chr(ord('A') + i)}" for i, name in enumerate(order)}
        dialogue_id = gid[:8]

        for turn, m in enumerate(msgs.itertuples(), start=1):
            utt_rows.append({
                "utt_id": f"delidata:{dialogue_id}:{turn:03d}",
                "dataset": "delidata",
                "dialogue_id": dialogue_id,
                "turn": turn,
                "speaker": speaker_of[m.origin],
                "text": replace_names(unquote(m.original_text), speaker_of, all_names),
                "source_id": m.message_id,
            })
        dlg_rows.append({
            "dialogue_id": dialogue_id,
            "dataset": "delidata",
            "source_id": gid,
            "participants": [speaker_of[n] for n in order],
            "n_participants": len(order),
            "n_speakers": msgs.origin.nunique(),
            "n_utterances": len(msgs),
            "task_context": f"Wason card task; cards shown: {cards}",
            "team_performance": msgs.team_performance.iloc[0],
        })

    utt, dlg = pd.DataFrame(utt_rows), pd.DataFrame(dlg_rows)
    assert utt.utt_id.is_unique and dlg.dialogue_id.is_unique
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    utt.to_parquet(OUT_DIR / "utterances.parquet", index=False)
    dlg.to_parquet(OUT_DIR / "dialogues.parquet", index=False)
    print(f"Saved {len(utt):,} utterances and {len(dlg)} dialogues -> {OUT_DIR.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
