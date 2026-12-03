# 3. One LLM interface, Claude and OpenAI adapters

Date: 2026-12-03 · Status: accepted

## Context
Scoring, extraction and outreach drafts need structured LLM output. The agency is an OpenAI partner;
Claude is the default for this project. Cost must be visible per run.

## Decision
A small provider interface returns validated Pydantic models through tool calling / structured output.
Two adapters, Claude (default) and OpenAI, are selected with `LLM_PROVIDER` in `.env`.
Every call records input/output tokens and cost against the current run.

## Alternatives
- **A framework (LangChain etc.).** More surface than the three calls we need, and harder to explain line by line.
- **A single provider.** Simpler, but a lock-in that clients of an AI agency ask about.

## Consequences
- Prompts and output schemas are shared; adapters only translate the request and response.
- Model prices live in one table that `docs/cost.md` is derived from.
- A monthly budget cap stops scoring before overspending.
