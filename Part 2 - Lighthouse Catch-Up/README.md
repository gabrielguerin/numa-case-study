# Lighthouse catch-up tool

Better Stays case study, Part 2. This section will contain the self-contained Python solution for the incident-board catch-up exercise.

## Input data

The supplied build pack is preserved under data/ with its original directory layout. See [data/README.md](data/README.md) and [Marco's notes](data/lighthouse/NOTES.md). The working input copies were taken verbatim from the original build pack; treat them as fixtures.

## Layout

- data/ — original fixture copies (board, Slack exports, users, log and notes).
- src/ — Python implementation.
- tests/ — focused automated tests.
- prompts/ — user-authored Part 2 prompts recorded verbatim from the new exercise sessions. See the [central prompt-log instructions](../prompts/README.md) for shared prompts.
- AGENTS.md — concise collaboration instructions for the technical repository.
- README.md — run instructions, decisions, assumptions, limitations, ownership, monitoring, recovery, verification, production readiness and the AI-use note.

## Testing

**Every Python change requires tests, even a single-line modification.** When adding or changing Python code, add or update automated tests within the same increment that cover at least two relevant use cases. Include the intended behavior and another meaningful scenario, such as a boundary condition, invalid input, repeated execution, a failure path or a previously observed regression. Tailor the cases to the changed behavior and use the fictional fixtures where appropriate.

Run the affected tests and then the full existing test suite before committing. Prefer the standard-library unittest framework for this small local tool. Once tests exist, the default suite command from this section is:

```bash
python3 -m unittest discover -s tests -v
```

If another test runner is adopted, keep the exact full-suite command current here. Verify that tests were actually discovered and executed. If a test fails, diagnose and fix the issue before committing. Record which cases were exercised and the actual test results in the work log or handoff.

## Status

Initialized for the exercise. The implementation and executable instructions will be added when the work begins. The tool must run locally against the supplied files using one or two commands, be safe to run again, produce an importable corrected board and a reasoned audit/summary, and include a failure-detection check. Preserve meaningful commits as the implementation develops. The project repository is intended for public sharing by URL once Gabriel is ready to publish it.
