# DocVerdict Product Overview

## What This Does

DocVerdict measures whether documentation changes make AI agent task execution better.

Instead of subjective doc review, it runs repeated benchmark trials and scores output quality against strict checks.

## Core Concept

DocVerdict evaluates two documentation conditions:

- **RAW**: current or unoptimized docs
- **OPT**: structured/optimized docs

If OPT consistently outperforms RAW on meaningful benchmarks, the optimization is worth shipping.

## Why This Matters

Many doc changes look better but do not improve execution.

DocVerdict turns that into measurable evidence:

- average score
- perfect-rate
- failure reasons
- threshold pass/fail gating for CI
