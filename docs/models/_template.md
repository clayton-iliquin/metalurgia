---
model_id: classification.hydrocyclone.plitt
name: Plitt hydrocyclone model
family: classification
maturity: N2
sources: [PLITT1976, KING2012]
oracles: [MC3-CycloSim]
---

<!--
Model card template (ROADMAP annex A). Copy to docs/models/<model_id>.md and write it
BEFORE the code (ROADMAP 7.1, step 1). Model cards are written in English (decision 002).
Maturity levels N0-N3: ROADMAP section 5. Source keys: docs/references.md.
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

## Validation
| Layer | Cases | Tolerance | Status |
|---|---|---|---|

## References
