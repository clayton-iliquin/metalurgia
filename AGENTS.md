# AGENTS.md

How work on metalurgia is organised, for coding agents and for people new to the project.
It defines the workflow terms used in [`ROADMAP.md`](ROADMAP.md) (in Spanish),
[`CHANGELOG.md`](CHANGELOG.md), the decision records and the model cards. Read
[`CONTRIBUTING.md`](CONTRIBUTING.md) for setup and checks, `ROADMAP.md` for the plan and
the rules, [`GLOSSARY.md`](GLOSSARY.md) for the domain vocabulary and
[`docs/dev/conventions.md`](docs/dev/conventions.md) for code conventions.

## Roles

The project has one human owner. AI agents do most of the building and reviewing, each
in a separate role.

- **Owner** (Spanish docs: *responsable*): the human who owns the project. Decides scope,
  priorities and trade-offs, accepts decision records, gives the final review of each
  milestone or family, provides plant data and runs the licensed reference software. Only
  the owner publishes the repository.
- **Mentor**: an AI agent that advises on product and architecture. It is consulted before
  an iteration is planned and whenever a choice touches the public API, the model
  catalog, the circuit topology, the `Unit` interface or the trust contract (source,
  validity range, verification level). It reads and advises only; it writes no code and
  makes no commits. When it advises to stop, the question goes to the owner.
- **Coordinator**: the AI agent session that plans the iterations with the mentor, writes
  the briefs for the builder and the reviewer, and brings their questions to the owner.
- **Builder**: an AI agent that carries out one iteration from its brief: code, tests,
  model cards, documentation and commits. It does not review its own work, and it stops
  and reports instead of guessing when the brief would change the public API or the
  catalog beyond its scope.
- **Reviewer** (*revisor*): an AI agent that reviews every iteration against its brief,
  the rules of `ROADMAP.md` and the sources. It reports findings by severity and approves
  or not; it does not edit the code.

Each role keeps its own working notes (current state, open questions) outside the
repository. They are not part of the project: nothing here depends on them, and tracked
files hold nothing specific to a machine (no local paths, user names, install locations
or file names of the books).

## Milestones and iteration codes

The status table at the top of `ROADMAP.md` lists the milestones and their iterations;
section 8 describes each milestone.

- **H0 to H7**: the milestones of the v2 rewrite. A letter or suffix marks a part of one
  (H2b, H4a-MVP; iterations 3a and 3b of H3).
- **CAT-n**: the model catalog. **MCP-n**: the MCP server and its tools. **DOC-n**:
  documentation passes (not in the status table).
- **P1, P2, P3**: promotion of the v0.1 code by family, one iteration each, with a
  provenance audit; a letter marks a step (P1a, P1b).
- **L1, L2, L3, L4**: the launch of the public alpha (decision record 025): L1
  documentation and cleanup, L2 demo notebooks and the version number `0.2.0a1`; L3 a new
  demo on a published plant survey ("Can I trust my survey?") and the version `0.2.0a2`;
  L4 the example notebooks moved to the catalog functions and stored executed. **A**: the
  agent, with the skill rewritten for the Python API.
- A **-fix** suffix (P1b-fix) is a short follow-up iteration that fixes the findings of a
  review; a second one is -fix2 (P1b-fix2).

## Status words

Used in the `ROADMAP.md` status table, the CHANGELOG and the decision records (Spanish
in parentheses):

- **Pending** (*pendiente*): not started. **In progress** (*en curso*): some iterations
  done.
- **Built** (*construido*): the builder finished it; it is **under review**
  (*en revisión*).
- **Approved** (*aprobado*): the reviewer approved it, possibly with minor findings left
  for a -fix iteration.
- **Completed** (*completado*): approved and reviewed with the owner, the last item of the
  definition of done of an iteration (ROADMAP 7.3).
- A decision record is **proposed** (*propuesta*) until the owner accepts it,
  **accepted** (*aceptada*) once the owner accepts it, and **superseded by NNN**
  (*reemplazada por NNN*) when a later record NNN replaces it; the record stays.

## Trust contract

- **Verification level** N0, N1, N2 (catalog field `maturity`): how faithfully the code
  reproduces its sources. **Expected accuracy**: errors against measured data reported by
  a registered source, or none. Both are defined in ROADMAP section 5 and decision record
  020.
- **Sources** (ROADMAP section 4): equations come from primary publications or reference
  books (F1, F2), cited by the key in [`docs/references.md`](docs/references.md), the
  equation number and the printed page. Reference software (F3) is only a numerical
  oracle. From books and manuals the repository keeps numbers and citations, never their
  text; from reference software, never code, cell formulas or manual text.
- **Model cards**: one per catalog entry in [`docs/models/`](docs/models/), with the
  equations, validity range, verification table and, for promoted v0.1 code, the
  provenance audit.

## Decision records

[`docs/decisions/`](docs/decisions/), numbered, in Spanish. A record is written only when a
decision is hard to reverse, surprising and a real trade-off; anything else goes in the
CHANGELOG.

## Generated API reference

[`docs/api-reference.md`](docs/api-reference.md) is generated from the docstrings and the
catalog by `python tools/gen_api_reference.py`; never edit it by hand. Regenerate it in the
same commit as any change to a public signature, docstring, `__all__`, documented
constant or catalog entry; `python tools/gen_api_reference.py --check` fails when it is
out of date.

## Commits

- Work happens on branch `v2`. `main` is the published, stable branch: it only moves by
  fast-forward from `v2` when an iteration closes with green CI (decision record 025);
  v0.1 stays at the tag `v0.1.0`. Alpha tags `v0.2.0aN` mark checkpoints;
  `v0.2.0` is V0.
- Small commits, one logical change each: a summary line in the imperative and a body
  that says what changed and why. No trailers.
- Agents never push or add remotes, and never rewrite history unless the owner asks.

## Writing

- Code, identifiers, docstrings and error messages in English; the ROADMAP and the
  decision records in Spanish, with full accents; guides in both languages.
- Markdown wrapped at 100 columns (table rows excepted).
- Do not use the middle dot character (U+00B7); use a colon or a comma.
- Use the terms of `GLOSSARY.md` in new code and documentation.
