# Agent tooling

Dependency-free Python scripts that make the repository rules executable.

| Script | Does | Changes anything? |
| --- | --- | --- |
| `preflight.py` | Reports what this machine can verify | No |
| `rules_check.py` | Checks repository invariants | No |
| `verify.py` | Runs supported verification phases, writes `.ecc/reports/` | Writes a report only |
| `upstream_status.py` | Reports upstream drift | Fetches tags only |
| `setup_repo.py` | Configures this clone's hooks and merge driver | Local git config only |

## Usage

```sh
python tools/agent/preflight.py
python tools/agent/rules_check.py
python tools/agent/rules_check.py --staged
python tools/agent/rules_check.py --ci --json
python tools/agent/verify.py
python tools/agent/upstream_status.py
python tools/agent/setup_repo.py
python -m unittest discover -s tools/agent/tests
```

Python 3.9+ and Git. No third-party packages.

## Rules enforced

- no tracked `game/`, `tmp/`, `dist/`, `.ecc/`, disc images, save files or keys;
- no high-confidence GitHub tokens, private keys or literal `SYNC_TOKEN` values;
- no tracked file over 20 MB (warn over 5 MB);
- required agent, rule, hook and workflow files exist;
- `.gitignore` keeps retail data and build output out;
- fork-owned files carry `merge=ours`;
- code mods under `mods/*` have a manifest with `library`/`libraries`;
- workflows avoid `pull_request_target` and `write-all`;
- the sync workflow sets the merge driver and names the upstream;
- the release workflow uses `macos-15` and packages the Switch build;
- a tag context is `vX.Y.Z-switch.N`.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | No failures (warnings allowed unless `--strict`) |
| 1 | At least one failure |
| 2 | Tool could not run (not a git repo, git failed) |

## Adding a check

1. Add a pure function or a small check in `rules_check.py`.
2. Add a unit test in `tests/test_rules_check.py`.
3. Wire it into `run()`.
4. If the rule is procedural rather than mechanical, add it to
   `docs/agent/rules/` or a skill instead.

Do not put network calls, destructive actions or release automation here. The
tools report and block; a human decides.
