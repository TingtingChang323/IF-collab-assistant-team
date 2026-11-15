"""Group-level metrics from final labels. These are the only numbers a coach report may use."""

import pandas as pd

from ifcollab.domain import behaviors


def group_metrics(final: dict[str, dict], transcript: pd.DataFrame, n_agent_failed: int) -> dict:
    """Per behavior: count, rate per 100 utterances, and number of speakers who showed it at least once.

    `n_agent_failed` = utterances the agent could not label (the human reviewer labeled them).
    """
    total = len(transcript)
    per_behavior = {}
    for b in behaviors.behaviors():
        hits = [uid for uid, rec in final.items() if b.id in {l["label"] for l in rec["labels"]}]
        per_behavior[b.id] = {"name": b.name, "count": len(hits),
                              "rate_per_100": round(100 * len(hits) / total, 1) if total else 0.0,
                              "n_speakers": int(transcript.loc[hits, "speaker"].nunique()) if hits else 0}
    return {"n_utterances": total, "n_speakers": int(transcript.speaker.nunique()), "n_agent_failed": n_agent_failed,
            "behaviors": per_behavior}


def examples(final: dict[str, dict], transcript: pd.DataFrame, limit: int = 3) -> dict[str, list[dict]]:
    """Per behavior, up to `limit` labeled utterances that show it: the report's example tables and the only text it may quote.

    Human-reviewed records (source "revised") come first, then transcript order, so the coach's own corrections are shown.
    Each example: utt_id, turn, speaker, text, evidence, rationale, reviewed.
    """
    out = {b: [] for b in behaviors.ids()}
    order = sorted(final, key=lambda uid: (final[uid].get("source") != "revised", transcript.loc[uid, "turn"]))
    for uid in order:
        rec = final[uid]
        for l in rec["labels"]:
            if l.get("evidence") and len(out[l["label"]]) < limit:
                row = transcript.loc[uid]
                out[l["label"]].append({"utt_id": uid, "turn": int(row.turn), "speaker": row.speaker, "text": row.text,
                                        "evidence": l["evidence"], "rationale": rec.get("rationale") or "",
                                        "reviewed": rec.get("source") == "revised"})
    return out


def label_matrix(ids: list[str], labels: dict[str, set[str]]) -> pd.DataFrame:
    """0/1 matrix, one column per behavior."""
    return pd.DataFrame([[int(b in labels[i]) for b in behaviors.ids()] for i in ids], index=ids, columns=behaviors.ids())


def agreement(gold: pd.DataFrame, pred: pd.DataFrame) -> dict:
    """Per behavior support, predicted, precision, recall, F1, kappa (NaN when undefined); plus macro and micro F1."""
    from sklearn.metrics import cohen_kappa_score, f1_score, precision_recall_fscore_support

    rows = {}
    for b in behaviors.ids():
        p, r, f, _ = precision_recall_fscore_support(gold[b], pred[b], average="binary", zero_division=0)
        k = cohen_kappa_score(gold[b], pred[b]) if gold[b].nunique() + pred[b].nunique() > 2 else float("nan")
        rows[b] = {"support": int(gold[b].sum()), "predicted": int(pred[b].sum()), "precision": p, "recall": r, "f1": f, "kappa": k}
    return {"behaviors": rows, "macro_f1": f1_score(gold, pred, average="macro", zero_division=0),
            "micro_f1": f1_score(gold, pred, average="micro", zero_division=0)}
