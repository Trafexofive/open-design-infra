# GITFLOW

Small, boring, and hard to lose work with. No git-flow ceremony, no long-lived
release branches, no merge commits.

## Branches

- `main` — always runnable. `python server.py` works at every commit.
- Work branches are short-lived, one concern each: `feat/command-bus`,
  `fix/gen-parse`, `docs/architecture`, `chore/layout`.
- Branch, commit, verify, merge back with `git merge --ff-only`. Delete the branch.

```bash
git switch -c feat/command-bus
# work, verify, commit
git switch main
git merge --ff-only feat/command-bus
git branch -d feat/command-bus
```

If fast-forward fails, the branch is stale — rebase it, don't merge-commit:

```bash
git switch feat/command-bus && git rebase main
```

## Commit messages

`type(scope): imperative summary` — one line, <= 72 chars. Body only when the
"why" is not obvious from the diff.

| type | use |
|---|---|
| `feat` | new capability the operator can see |
| `fix` | repairs wrong behaviour |
| `refactor` | no behaviour change |
| `test` | tests only |
| `docs` | ARCHITECTURE.md, DECISIONS.md, README, docs/ |
| `chore` | layout, gitignore, systemd, nginx, deps |
| `perf` | measurable speedup |

Scopes: `server`, `store`, `commands`, `providers`, `agent`, `ui`, `tests`, `docs`, `deploy`.

```
feat(store): append typed commands to sqlite event log
fix(providers): read message.images when content is a parts array
chore(layout): move backend modules under services/
```

One logical change per commit. If the message needs "and", split the commit.

## Safety rails

1. **Never `git add -A`.** Stage explicit paths. `.gitignore` already drops
   `data/`, which is the operator's whole workspace.
2. **Never `git push --force` to `main`.** `--force-with-lease` on a work
   branch only.
3. **Never rewrite already-merged history.** Rebase only local, unpushed branches.
4. **Back up before destructive ops.** `data/` is not in git by design:
   ```bash
   tar -C . -czf ~/backups/atelier-data-$(date +%F-%H%M).tgz data/
   ```
   Do this before a migration, a schema bump, or anything that rewrites assets.
5. **Commit before a refactor, not after.** Dirty tree + big rewrite = no
   rollback. `git stash` is not a backup.
6. **`git status` before `git commit`.** Read the file list. Wrong directory is
   the most common accident, and it is free to catch.
7. **No secrets in history.** Keys live in env (or `/etc/atelier.env`). If one
   lands in a commit, rotate the key — amending the commit does not un-leak it.

## Milestones

Tag phase completions so a future session can diff against a known-good point:

```bash
git tag -a p1-command-bus -m "command bus + event log, tests green"
```

## Pre-commit check

```bash
python -m unittest discover -s tests -v
python -c "import server"            # import graph loads
```

Both green, then commit.
