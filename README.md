# Python performance playbook

Techniques for writing fast Python on CPython 3.15. Each one comes with a benchmark you can rerun on the default build, with the JIT on, and on the free-threaded build.

## Techniques

| Topic | Technique | Reach for it when |
|---|---|---|
| Startup | [Lazy imports](techniques/startup/lazy-imports/README.md) | A command or service imports modules that many runs never use |
| Bytes | [`bytearray.take_bytes()`](techniques/bytes/take-bytes/README.md) | You fill a `bytearray`, then hand its contents off as `bytes` |

What to cover next is in [BACKLOG.md](BACKLOG.md).

## Run a benchmark

```sh
uv python install 3.15 3.15t
uv run scripts/bench.py techniques/bytes/take-bytes          # all three builds, a few minutes
uv run scripts/bench.py techniques/bytes/take-bytes --fast   # rough numbers while iterating
```

Numbers depend on the machine. Compare variants within one table, never times across tables.

## Work on it in a Claude Code cloud session

1. In the [environment settings](https://code.claude.com/docs/en/cloud-environments#allow-specific-domains), keep network access at **Limited** with **Allow package managers** checked, and add these allowed domains:

   ```text
   releases.astral.sh
   docs.python.org
   peps.python.org
   ```

   uv downloads Python 3.15 from the first one. The other two hold the documentation. None of them is on the default list.
2. Make sure the [Claude GitHub App](https://github.com/apps/claude) can access this repository.
3. Start a session at [claude.ai/code](https://claude.ai/code), or from this folder:

   ```sh
   claude --cloud "Take the first three unchecked items in BACKLOG.md and open a PR."
   ```

When a session starts, [scripts/cloud-session-start.sh](scripts/cloud-session-start.sh) installs both 3.15 builds and the project's tools, then tells Claude about anything that failed. [AGENTS.md](AGENTS.md) holds the rules Claude follows.
