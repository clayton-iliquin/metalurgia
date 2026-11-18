---
model_id: balance.error_model.napier1996_sizing
name: Sizing error model of NAPIER1996 Table 5.6
family: balance
maturity: N1
sources: [NAPIER1996]
expected_accuracy: []
oracles: []
---

# Sizing error model (NAPIER1996 Table 5.6)

## Purpose

Default standard deviations for the % retained of a sieve analysis, used to weight size
distributions in a survey reconciliation (`balance.reconcile.wls`). It is the only
preset error model of the library and applies only when it is named in the survey
(`"retained_pct": {"preset": "napier1996_sizing"}`); every other measurement needs an
explicit sd or a user-written error model (decision record 015, section 4).
Implementation: `metalurgia.balance.NAPIER1996_SIZING`.

## Equations

NAPIER1996 Table 5.6 (p. 127), the "Whiten" sizing errors: for more than 9 % retained in
a √2 size fraction the sd is 1 % absolute; otherwise `0.1 + x/10`. The library writes it
as

`sd(x) = min(1, 0.1 + 0.1 x)` (x in % retained)

which is the same rule (both branches give 1.0 at x = 9).

## Symbols and units

| Symbol | Argument | Unit | Description |
|---|---|---|---|
| `x` | the measured % retained | % | Mass retained in one size fraction |
| `sd` | `ErrorModel.sd(x)` | % (absolute) | Its standard deviation |

## Parameters

None (a published table). An `ErrorModel(abs=, rel=, cap=)` with other numbers is a
user model, not this preset.

## Validity range

| Variable | Min | Max | Source |
|---|---|---|---|
| `x` | 0 | 100 | NAPIER1996 Table 5.6 |

Written for √2 sieve series; for coarser series the errors per fraction are larger. The
sd is evaluated on the measured value and frozen during the reconciliation.

## Differences from reference software

None compared. JKMBal uses this model (NAPIER1996 §5.6.2); the sd of the % solids and of
flows used there are not printed.

## Verification

| Layer | Cases | Tolerance | Status |
|---|---|---|---|
| Reference | NAPIER1996 Table 5.6: 0.1 → 0.11, 0.5 → 0.15, 1 → 0.2, 5 → 0.6, 10, 20, 50 → 1.0 (record 009: a definitional table counts for N1) | half a printed unit | Pass |
| Invariants | The rule above and below 9 % (hypothesis) | 1e-12 | Pass |

## Expected accuracy

None reported: no registered source gives the error of this model against measured
data, so none is stated (decision record 020). The verification level above says how
faithfully the code reproduces its sources, not how close the model is to a real plant.

## References

- `NAPIER1996`: Table 5.6 (p. 127); §5.6.2 (pp. 125–127).
