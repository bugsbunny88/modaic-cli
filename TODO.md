# Modaic CLI — Sequenced TODO


## Phase 0 — Contract Hardening (P0)

Everything downstream depends on a stable output contract. Do these first.

### 0.1 Unified JSON envelope builder
- [ ] Add `_envelope.py` with `success(command, data, meta)` and `failure(command, error, meta)` constructors
- [ ] Required fields: `schema_version`, `ok`, `command`, `data`, `error`, `meta`
- [ ] Introduce `SCHEMA_VERSION = "1"` constant
- [ ] Replace raw `emit()` / `emit_error()` calls in all commands with envelope helpers
- **Why first:** Every subsequent command and test depends on this shape.
- **Files:** `src/modaic_cli/cli/_output.py`, `src/modaic_cli/cli/_envelope.py` (new)

### 0.2 Structured error payloads
- [ ] Error envelope must include `code` (stable string, e.g. `E_USER_INPUT`), `message`, optional `suggestion`, optional `recovery_command`
- [ ] Update `_exit_for_error()` in `_errors.py` to emit structured error envelope (not bare `{"error": "..."}`)
- [ ] Define canonical error code strings (`E_USER_INPUT`, `E_AUTH`, `E_NOT_FOUND`, `E_NETWORK`, `E_MISSING_DEPENDENCY`, `E_INTERNAL`)
- **Depends on:** 0.1
- **Files:** `src/modaic_cli/cli/_errors.py`, `src/modaic_cli/cli/_output.py`

### 0.3 Stderr/stdout discipline in JSON mode
- [ ] Success envelopes always to stdout
- [ ] Error envelopes always to stderr
- [ ] No bare text leaks in `--json` mode (audit all `typer_echo` / `print` / `sys.stdout.write` calls)
- **Depends on:** 0.1
- **Files:** all `src/modaic_cli/cli/*.py`

### 0.4 Envelope conformance tests
- [ ] Golden-file tests: every `--json` command returns all required envelope keys
- [ ] Error path tests: grouped command with parent `--json` + exception produces structured error
- [ ] Stderr isolation test: JSON error payload appears only on stderr, never stdout
- **Depends on:** 0.1, 0.2, 0.3
- **Files:** `tests/test_envelope_conformance.py` (new)

### 0.5 Root-level `--json` passthrough
- [ ] Add `--json` flag on root `modaic` app so it propagates to all subcommands
- [ ] Subcommand `json_out` falls back to root context when not specified directly
- **Depends on:** 0.1
- **Files:** `src/modaic_cli/cli/_app.py`, `src/modaic_cli/cli/_errors.py` (`_resolve_json_flag`)

### 0.6 Batch submit: surface inferred provider
- [x] `batch submit` JSON response must include both `model` and `provider` (derived)
- [x] Human-readable output should also show provider
- **Depends on:** 0.1
- **Files:** `src/modaic_cli/cli/batch.py`

---

## Phase 1 — Reliability-First Command Surface (P1)

Core reliability commands that define Modaic's product identity.

### 1.1 `gate` command group
- [ ] Add `gate` Typer group with `gate check` subcommand
- [ ] Deterministic threshold semantics: explicit pass/fail based on numeric threshold
- [ ] JSON output: `{"passed": bool, "score": float, "threshold": float, "reasons": [...]}`
- [ ] Exit codes: 0 = pass, 1 = fail (deterministic, no hidden drift)
- [ ] Failure payload includes machine-readable `reasons` array
- **Depends on:** Phase 0 complete
- **Files:** `src/modaic_cli/cli/gate.py` (new), `src/modaic_cli/cli/_app.py`

### 1.2 `eval` command group (skeleton)
- [ ] Add `eval` Typer group
- [ ] Subcommands: `eval run`, `eval list`, `eval inspect`
- [ ] Wire into `_app.py`
- [ ] All output through JSON envelope
- **Depends on:** Phase 0 complete
- **Files:** `src/modaic_cli/cli/eval.py` (new), `src/modaic_cli/cli/_app.py`

### 1.3 `judge` command group (skeleton)
- [ ] Add `judge` Typer group
- [ ] Subcommands: `judge run`, `judge list`, `judge inspect`
- [ ] Wire into `_app.py`
- **Depends on:** Phase 0 complete
- **Files:** `src/modaic_cli/cli/judge.py` (new), `src/modaic_cli/cli/_app.py`

### 1.4 `experiment` command group (skeleton)
- [ ] Add `experiment` Typer group
- [ ] Subcommands: `experiment run`, `experiment list`, `experiment inspect`
- [ ] Wire into `_app.py`
- **Depends on:** Phase 0 complete
- **Files:** `src/modaic_cli/cli/experiment.py` (new), `src/modaic_cli/cli/_app.py`

### 1.5 `dataset` command group (skeleton)
- [ ] Add `dataset` Typer group
- [ ] Subcommands: `dataset list`, `dataset inspect`, `dataset validate`
- [ ] Reuse existing `_data.py` loader infrastructure
- [ ] Wire into `_app.py`
- **Depends on:** Phase 0 complete
- **Files:** `src/modaic_cli/cli/dataset.py` (new), `src/modaic_cli/cli/_app.py`

### 1.6 Structured suggestions for strict parse failures
- [ ] When Typer rejects unknown commands/flags in `--json` mode, emit structured suggestion in error envelope
- [ ] Include `suggestion` and `recovery_command` fields where possible
- **Depends on:** 0.2
- **Files:** `src/modaic_cli/cli/_errors.py`, `src/modaic_cli/cli/_app.py`

### 1.7 Gate determinism tests
- [ ] `gate check` returns identical pass/fail for identical inputs (no randomness)
- [ ] JSON failure payload includes `reasons` array
- [ ] Exit code 0 for pass, 1 for fail — no other exit codes for threshold decisions
- **Depends on:** 1.1
- **Files:** `tests/test_gate.py` (new)

### 1.8 Reliability command smoke tests
- [ ] Smoke tests for `eval`, `judge`, `experiment`, `dataset` help and `--json` paths
- [ ] Extend existing `test_cli_smoke.py` pattern
- **Depends on:** 1.2, 1.3, 1.4, 1.5
- **Files:** `tests/test_cli_smoke.py` (extend)

---

## Phase 2 — Extension Governance (P2)

Optional capability modules with audit and lifecycle controls.

### 2.1 `x` namespace group
- [ ] Add `x` Typer group as optional capability namespace
- [ ] Move `optimize` under `x optimize` (keep top-level `optimize` as deprecated alias during transition)
- [ ] Add `x index` placeholder group
- [ ] Wire into `_app.py`
- **Depends on:** Phase 1 complete (reliability commands are primary)
- **Files:** `src/modaic_cli/cli/x.py` (new), `src/modaic_cli/cli/_app.py`

### 2.2 Standardize optional dependency errors
- [ ] Introduce `E_MISSING_DEPENDENCY` error code
- [ ] All lazy imports in `x optimize`, `x index`, `batch` use consistent error with install hint
- [ ] Structured JSON error with `recovery_command` (e.g. `pip install modaic-cli[batch]`)
- **Depends on:** 0.2, 2.1
- **Files:** `src/modaic_cli/cli/optimize.py`, `src/modaic_cli/cli/batch.py`, new x modules

### 2.3 Extension audit artifacts
- [ ] On extension runs (`x optimize`, `x index`), emit to cache dir (e.g. `~/.cache/modaic/logs/<run_id>/` or configurable):
  - `run-manifest.json` (versioned schema)
  - `trace.jsonl` (structured trace events)
  - `audit.md` (human-readable summary)
- [ ] Include `schema_version` in artifact files
- **Depends on:** 2.1
- **Files:** `src/modaic_cli/modaic/audit.py` (new), extension command files

### 2.4 `x index` MVP
- [ ] `x index inspect` — show index metadata
- [ ] `x index query` — run a query against an index
- [ ] Defer write/build-heavy index flows until API contracts stabilize
- **Depends on:** 2.1, 2.3
- **Files:** `src/modaic_cli/cli/x_index.py` (new)

---

## Phase 3 — Policy, Governance, and Ergonomics (P3)

Safety, redaction, assist mode, and compatibility documentation.

### 3.1 Redaction and retention controls
- [ ] Add policy config for `retain_days` (default retention period)
- [ ] Add `purge` command for cleaning expired artifacts
- [ ] Default secret masking in audit artifacts (API keys, tokens)
- [ ] Surface controls in CLI (`--retain-days`, `--purge`)
- **Depends on:** 2.3
- **Files:** `src/modaic_cli/modaic/audit.py`, new CLI commands

### 3.2 Destructive action safety policy
- [ ] Enforce `--yes` / `--force` for mutating commands in non-interactive mode (`program push`, `purge`)
- [ ] Add `--dry-run` where meaningful
- [ ] Commands must fail (exit 2) if destructive and no explicit confirmation in non-TTY
- **Depends on:** Phase 0 complete
- **Files:** `src/modaic_cli/cli/program.py`, `src/modaic_cli/cli/hub.py`, new commands

### 3.3 `--assist` interactive mode
- [ ] Add `--assist` root flag
- [ ] When enabled: fuzzy command matching, typo correction, interactive prompts
- [ ] Disabled by default; only allowed when stdout is a TTY
- [ ] Must not activate in `--json` mode
- **Depends on:** Phase 0 complete
- **Files:** `src/modaic_cli/cli/_app.py`

### 3.4 Safety behavior tests
- [ ] Destructive commands fail without `--force`/`--yes` in non-interactive mode
- [ ] `--assist` cannot activate with `--json` or non-TTY
- **Depends on:** 3.2, 3.3
- **Files:** `tests/test_safety.py` (new)

### 3.5 Compatibility table and migration docs
- [ ] Publish schema version compatibility table
- [ ] Migration notes for breaking changes
- [ ] Automation cookbook (CI, agent, shell orchestration examples)
- [ ] Optional modules guide (install extras, dependency expectations)
- **Depends on:** Phases 0-2 substantially complete
- **Files:** `docs/compatibility.md`, `docs/migration.md`, `docs/automation-cookbook.md`

### 3.6 Contract conformance test suite
- [ ] Formal conformance tests covering JSON envelope, exit codes, and gate behavior with golden JSON fixtures
- [ ] Run as part of CI gate — release blocked if conformance fails
- **Depends on:** Phases 0-2
- **Files:** `tests/test_contract_conformance.py` (new), `tests/fixtures/` (new)

---

## Hygiene (ongoing, no phase dependency)

### H.1 Backward compatibility during transition
- [ ] Existing `optimize`, `program`, `hub`, `batch` commands keep working (during 2.1 move to `x` namespace)
- [ ] Deprecation warnings for commands moving under `x` namespace
- [ ] Add backward compatibility tests

---

## Acceptance Criteria for v1 Readiness

All must be true before declaring v1:

1. Automated conformance tests pass (envelope, exit codes, gate semantics)
2. Every `--json` command returns full envelope on success and error paths
3. `modaic gate check` exists with deterministic pass/fail and stable exit behavior
4. Extension runs generate versioned audit artifacts
5. Redaction + retention controls implemented and documented

---

## Dependency Graph (simplified)

```
Phase 0 (envelope + errors + tests)
  └─> Phase 1 (gate + eval + judge + experiment + dataset)
        └─> Phase 2 (x namespace + audit artifacts + x index)
              └─> Phase 3 (redaction + safety + assist + docs + conformance)

Hygiene tasks run in parallel with any phase.
```
