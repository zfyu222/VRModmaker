# Decisions & Stall Reports — {{GAME_NAME}} (`{{GAME_SLUG}}`)

Append-only log. Record architectural choices, fallback steps, scope decisions, and 3-attempt stall reports with dates and evidence grades (`[SPEC]`, `[SOURCE]`, `[STATIC]`, `[LIVE]`, `[HEADSET]`, `[AUTHOR]`, `[INFERENCE]`).

## Entry template

```markdown
### D-001 — <Title>
Date: YYYY-MM-DD | Stage: PORT-XX | Grade: [STATIC|LIVE|INFERENCE]
Chose: <chosen approach>
Rejected: <alternatives and concrete reasons>
Cost / Trade-off: <perf, maintenance, or feature impact>
Revisit when: <condition>
```

## Stall report template (3-attempt circuit breaker)

```markdown
### STALL-001 — <Stage or Bug ID>
Date: YYYY-MM-DD
Problem / failing check: <exact error, signature, or VERDICT FAIL line>
Attempt 1: <hypothesis> -> <change> -> <evidence why it failed>
Attempt 2: <hypothesis> -> <change> -> <evidence why it failed>
Attempt 3: <hypothesis> -> <change> -> <evidence why it failed>
Next fallback rung: <alternative hook / stereo rung / documented exclusion>
Needed from human: <single specific question or capture>
```

---

## Log

### D-000 — Initial route selection (pending research confirmation)
Date: {{DATE}} | Stage: PORT-01 | Grade: [INFERENCE]
Chose: Start research on route `{{RECOMMENDED_ROUTE}}` based on static directory/PE detection (`{{ENGINE}}` / `{{GRAPHICS_API}}`).
Rejected: None yet — finalize after completing `RESEARCH.md` and confirming with the human.
Cost / Trade-off: Pending verification against live process and publisher policy.
Revisit when: `vr-mod-research` completes.
