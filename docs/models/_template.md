---
model_id: classification.hydrocyclone.plitt
name: Plitt hydrocyclone model
family: classification
maturity: N2
sources: [PLITT1976, KING2012]
expected_accuracy: []
oracles: [MC3-CycloSim]
---

<!--
Model card template (ROADMAP annex A). Copy to docs/models/<model_id>.md and write it
BEFORE the code (ROADMAP 7.1, step 1). Model cards are written in English (decision 002).
Verification levels N0-N2 (front matter `maturity`): ROADMAP section 5. Expected
accuracy: only errors reported by a registered source, else `[]` (decision record 020).
Source keys: docs/references.md.
-->

# <Model name>

## Purpose
What the model predicts and what it is used for in operation.

## Equations
Equations with their original numbering (source, page / equation number).

## Symbols and units
| Symbol | Argument | Unit | Description |
|---|---|---|---|

## Parameters
| Parameter | Typical range | How it is obtained (fitted / measured / default) |
|---|---|---|

## Validity range
| Variable | Min | Max | Source |
|---|---|---|---|

Behaviour outside the range (`validity.issues` + `ModelRangeWarning`, ROADMAP 3.4).

## Differences from reference software
Known differences with JKSimMet / Moly-Cop / ModSim and their cause.

## Verification
| Layer | Cases | Tolerance | Status |
|---|---|---|---|

## Expected accuracy

Errors of the model against measured data reported by a registered source, as
reported (never estimated), or "None reported". Front matter `expected_accuracy`
lists their source keys.

| Kind | Metric | Value | Conditions | Source |
|---|---|---|---|---|

## References
