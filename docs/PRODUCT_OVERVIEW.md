# DocVerdict product overview

DocVerdict checks whether a task output meets a fixed list of criteria. It saves the answer, scores, failures and provenance, then returns a pass/fail exit code for a selected candidate condition.

The public example is offline. RAW and OPT name two hand-written output fixtures, one flawed and one passing. Repeating them demonstrates scoring, reporting and the gate. No model is called, so the fixture gap says nothing about documentation's effect on model reliability.

A future live comparison needs equal information in both prompts and identical tasks, instructions, scoring and model settings. [Protocol v2](../agent-doc-eval/protocols/v2/README.md) prepares this comparison but has no live results. Effect size, uncertainty and model generalization remain unmeasured.

Read the [offline example](OFFLINE_RESULT_V2.md) and [mandatory validity contract](SCORING_CONTRACT.md). A passing gate means the selected condition met absolute thresholds and static task checks. It is not a full API or cluster validation.
