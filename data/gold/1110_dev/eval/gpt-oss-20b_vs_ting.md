# gpt-oss-20b vs ting (1110_dev)

Scored 145 of 150 utterances. 5 have no valid label and are excluded.

**Limits of this score.** The gold labels were edited after seeing model labels (not blind), and some codebook v1.2 examples come from this run, so scores are likely optimistic. Check Support before reading a row: a behavior with very few positives (B3 here) has a meaningless F1.

## Model scores

| Behavior | Support | Predicted | Precision | Recall | F1 | Kappa |
| --- | --- | --- | --- | --- | --- | --- |
| B1 | 17 | 18 | 0.39 | 0.41 | 0.40 | 0.32 |
| B2 | 14 | 25 | 0.52 | 0.93 | 0.67 | 0.62 |
| B3 | 2 | 2 | 0.00 | 0.00 | 0.00 | -0.01 |
| B4 | 18 | 5 | 0.60 | 0.17 | 0.26 | 0.22 |
| B5 | 5 | 8 | 0.38 | 0.60 | 0.46 | 0.44 |

Macro-F1 0.36, micro-F1 0.46.

## Baseline: claude vs ting

| Behavior | Support | Predicted | Precision | Recall | F1 | Kappa |
| --- | --- | --- | --- | --- | --- | --- |
| B1 | 17 | 14 | 0.79 | 0.65 | 0.71 | 0.68 |
| B2 | 14 | 19 | 0.68 | 0.93 | 0.79 | 0.76 |
| B3 | 2 | 0 | 0.00 | 0.00 | 0.00 | 0.00 |
| B4 | 18 | 9 | 0.78 | 0.39 | 0.52 | 0.48 |
| B5 | 5 | 7 | 0.43 | 0.60 | 0.50 | 0.48 |

Macro-F1 0.50, micro-F1 0.65.

## Reliability

- Valid on first attempt: 93.3%
- Valid after repair: 96.7%
- Failed after all attempts: 5
- Seconds per utterance: median 4.8, max 27.4

## Disagreements

- **delidata:9e1cd22c:005** (Speaker A): we all know we need to flip the 4 and the E to start and agree on those right?
    - Gold: ['B2'] / Model: ['B5']
- **delidata:9e1cd22c:006** (Speaker A): I think we also need to flip the 5
    - Gold: None / Model: ['B1']
- **delidata:9e1cd22c:014** (Speaker A): we know the 5 is an off right, so we need to verify that there is not a vowel on the other side
    - Gold: ['B4'] / Model: ['B1']
- **delidata:9e1cd22c:016** (Speaker C): Okay, so I will select 5 as well then. Good point, Speaker A.
    - Gold: ['B4'] / Model: ['B1']
- **delidata:9e1cd22c:017** (Speaker D): I was thinking we need to pick two also
    - Gold: None / Model: ['B1']
- **delidata:9e1cd22c:019** (Speaker B): The task states that "all cards with vowels on one side have an even number on the other" so I would personally not pick 5 since it's an odd not even number.
    - Gold: ['B1', 'B4'] / Model: None
- **delidata:9e1cd22c:020** (Speaker D): Then we need to pick the E?
    - Gold: None / Model: ['B2']
- **delidata:9e1cd22c:024** (Speaker A): @Speaker B picking the 5 is required to prove the counterpoint that if we have a 5 it will be a non vowel
    - Gold: ['B1'] / Model: None
- **delidata:9e1cd22c:027** (Speaker D): Has everyone picked?
    - Gold: None / Model: ['B2']
- **delidata:9e1cd22c:028** (Speaker A): 4, E, and 5 is my final answer unless anyone has new info to share
    - Gold: None / Model: ['B5']
- **delidata:9e1cd22c:031** (Speaker C): Considering that the task claims most people get it wrong, and our first instincts mostly seemed to be E and 4, I think Speaker A is probably right about selecting 5 as well.
    - Gold: ['B1'] / Model: None
- **delidata:9e1cd22c:033** (Speaker D): Sorry, I mean the final decision and submit hit button?
    - Gold: None / Model: ['B3']
- **delidata:33d37870:004** (Speaker A): So I think we need to select the card with an A on it to test the rule
    - Gold: ['B4'] / Model: None
- **delidata:33d37870:017** (Speaker C): then ok shall we select A
    - Gold: None / Model: ['B5']
- **delidata:33d37870:018** (Speaker B): @Speaker C true so selecting A will verify the statement
    - Gold: ['B4'] / Model: ['B1']
- **delidata:33d37870:022** (Speaker C): is that possible
    - Gold: None / Model: ['B2']
- **delidata:33d37870:024** (Speaker A): But there is only one card with a vowel
    - Gold: ['B1'] / Model: None
- **delidata:33d37870:027** (Speaker A): so do we select A and hit "submit game"
    - Gold: ['B4'] / Model: ['B2', 'B5']
- **delidata:ba6d5c79:007** (Speaker A): Flipping them all seems like the safest way, but I think they want us to do it in less than four card flips for the challenge
    - Gold: ['B4'] / Model: ['B1', 'B4']
- **delidata:ba6d5c79:009** (Speaker B): First 3 then?
    - Gold: None / Model: ['B2']
- **delidata:ba6d5c79:015** (Speaker B): If the 9 or P was flipped though, it could counter the rule
    - Gold: ['B4'] / Model: ['B1']
- **delidata:ba6d5c79:023** (Speaker B): 2, U, P?
    - Gold: None / Model: ['B2']
- **delidata:ba6d5c79:024** (Speaker A): If you flipped and an odd came up, that helps prove part of it
    - Gold: ['B1'] / Model: ['B4']
- **delidata:ba6d5c79:028** (Speaker A): maybe flip all of them
    - Gold: None / Model: ['B1']
- **delidata:ba6d5c79:030** (Speaker A): because there's no reeal way to know for sure
    - Gold: None / Model: ['B4']
- **delidata:a8508d25:004** (Speaker D): I think we have to select the (U) and the (4) cards to test the rule.
    - Gold: ['B4'] / Model: None
- **delidata:a8508d25:006** (Speaker B): Are we suppose to click u and 4 since they would have vowels and even numbers
    - Gold: ['B4'] / Model: ['B2']
- **delidata:a8508d25:007** (Speaker A): That’s what I picked. I just don’t quite know what they are asking for
    - Gold: ['B1'] / Model: None
- **delidata:a8508d25:011** (Speaker D): The 7 isn't an even number so same thing
    - Gold: None / Model: ['B1']
- **delidata:a8508d25:012** (Speaker C): But, we might need to add the card with the 7 on it to see if it has a vowel or a consonant.
    - Gold: ['B1', 'B4'] / Model: ['B1']
- **delidata:a8508d25:014** (Speaker D): THe rule is asked which has one side even and one side vowel, so that's my understanding
    - Gold: ['B1'] / Model: None
- **delidata:a8508d25:017** (Speaker D): But I was also confused while doing this, so open to ideas.
    - Gold: ['B5'] / Model: None
- **delidata:a8508d25:019** (Speaker C): If the 7 has a vowel on the other side, it doesn't follow the rule.  It doesn't matter what the R has on the other side, since it isn't a vowel.
    - Gold: ['B1', 'B4'] / Model: ['B1']
- **delidata:a8508d25:020** (Speaker D): I just noticed it says, "select ONLY the cards required to verify the rule"
    - Gold: ['B4'] / Model: None
- **delidata:6663c4c8:002** (Speaker B): Well, what do we think?
    - Gold: ['B2', 'B5'] / Model: ['B2']
- **delidata:6663c4c8:005** (Speaker B): That's what I did, too. Seems to me that 4 & E meet the criteria.  Why 3, Speaker C?
    - Gold: ['B2'] / Model: ['B1', 'B2']
- **delidata:6663c4c8:008** (Speaker C): so if 4 has a vowel and E has an even number that makes sense
    - Gold: None / Model: ['B1', 'B3']
- **delidata:6663c4c8:011** (Speaker B): Yeah, but it just shows that those particular cards do or don't meet the criteria.  Is there a way to prove it for ALL cards?
    - Gold: ['B1', 'B2', 'B3'] / Model: ['B2']
- **delidata:6663c4c8:013** (Speaker A): do all the cards have to meet the criteria? it just says card or cards...so it could be one or it could be all or it could be any number between
    - Gold: ['B4'] / Model: ['B2']
- **delidata:6663c4c8:014** (Speaker B): Or is it just for these 4 cards? If so, then turning over any one of them would prove or disprove the rule.
    - Gold: ['B1', 'B4'] / Model: ['B2']
- **delidata:6663c4c8:015** (Speaker C): don't we have to include 3?
    - Gold: None / Model: ['B2']
- **delidata:6663c4c8:019** (Speaker B): It is. Because any one of them could work.  If 3 has a vowel, then the rule doesn't work.  If E has an odd number, that doesn't work either.  So maybe turning over 4 and 3 would do it.
    - Gold: ['B1', 'B4'] / Model: ['B4']
- **delidata:6663c4c8:020** (Speaker A): i think it's saying that only even numbers and vowels have even numbers and vowels on the other side
    - Gold: ['B3'] / Model: None
- **delidata:6663c4c8:021** (Speaker A): so we wouldn't want to choose 3 or L since they don't match
    - Gold: ['B4'] / Model: None
- **delidata:6663c4c8:022** (Speaker A): should we just choose 4 and E and submit those? we're at 10 minutes now...at least I am for this HIT
    - Gold: None / Model: ['B2', 'B5']
- **delidata:6663c4c8:023** (Speaker B): That's what it's SUPPOSED to be, but what if 3 has a vowel?  Then the rule is not correct.  I'm willing to choose whatever.
    - Gold: None / Model: ['B2']
