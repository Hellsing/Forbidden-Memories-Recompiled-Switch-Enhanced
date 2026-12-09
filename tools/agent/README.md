# Agent tooling

Dependency-free Python scripts that make the repository rules executable.

| Script | Does | Changes anything? |
| --- | --- | --- |
| `preflight.py` | Reports what this machine can verify | No |
| `rules_check.py` | Checks repository invariants | No |
| `verify.py` | Runs supported verification phases, writes `.ecc/reports/` | Writes a report only |
| `release_preflight.py` | One PASS / FAIL / NOT PERFORMED report for a release | Writes a report only |
| `perf_report.py` | Parses `perf frame` lines into a JSON report and compares two runs | Writes a report only |
| `setup_repo.py` | Configures this clone's hooks and pull strategy | Local git config only |

## Usage

```sh
python tools/agent/preflight.py
python tools/agent/rules_check.py
python tools/agent/rules_check.py --staged
python tools/agent/rules_check.py --ci --json
python tools/agent/verify.py
python tools/agent/release_preflight.py --version vX.Y.Z.N
python tools/agent/release_preflight.py --version vX.Y.Z.N --audit
python tools/agent/perf_report.py parse log.txt --out tmp/perf/report.json
python tools/agent/perf_report.py compare base.json candidate.json --tolerance 2
python tools/agent/setup_repo.py
python -m unittest discover -s tools/agent/tests
```

Python 3.9+ and Git. No third-party packages.

`release_preflight.py` exits `0` when every release gate passed, `1` when one
failed, `2` when nothing failed but evidence is missing, and `3` when the tool
itself could not run. A gate it cannot evaluate on this machine is
`NOT PERFORMED` and names what it needs — it is never reported as a pass.

## Rules enforced

- no tracked `game/`, `tmp/`, `dist/`, `.ecc/`, disc images, save files or keys;
- no high-confidence GitHub tokens or private keys;
- no tracked file over 20 MB (warn over 5 MB);
- required agent, rule, hook and workflow files exist;
- `.gitignore` keeps retail data and build output out;
- no fork merge attributes return to `.gitattributes`;
- the removed PC/upstream paths do not return;
- code mods under `mods/*` have a manifest with `library`/`libraries`;
- workflows avoid `pull_request_target` and `write-all`;
- the release workflow uses `ubuntu-24.04`, `tools/switch/` and the package
  smoke test;
- a tag context is `vX.Y.Z.N`, `vX.Y.Z.N-beta` or `vX.Y.Z.N-dev`, built on
  `VERSION` (`tools/agent/versioning.py`).

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | No failures (warnings allowed unless `--strict`) |
| 1 | At least one failure |
| 2 | Tool could not run (not a git repo, git failed) |

## Adding a check

1. Add a pure function or a small check in `rules_check.py`.
2. Add a unit test in `tools/agent/tests/test_rules_check.py`.
3. Wire it into `run()`.
4. If the rule is procedural rather than mechanical, add it to
   `docs/agent/rules/` or a skill instead.

Do not put network calls, destructive actions or release automation here. The
tools report and block; a human decides.
