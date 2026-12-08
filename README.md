# LinUCB dissertation workspace

This workspace builds TinyCC and verifies compile-only fixtures, LLVM coverage,
and the Rust/LibAFL dependencies on native Apple Silicon.

## TinyCC source provenance

- Canonical upstream: `https://repo.or.cz/tinycc.git`
- Configured download: `https://github.com/TinyCC/tinycc.git`, an unofficial mirror
- Pinned commit: `f830a1697e159056b75de40a60464bc43ee670a3`
- Expected root source-tree hash: `a45fd3e11d5c0cf1dd3ad79088b6a6d39c1b3b76`

The upstream host blocks UK access and publishes its reasons in its
[UK geoblocking notice](https://repo.or.cz/uk-blocked.html). The upstream
commit record and the checkout fetched from the mirror matched on both
hashes for this revision. The verification applies to this specific revision.
[Canonical TinyCC commit](https://repo.or.cz/tinycc.git/commit/f830a1697e159056b75de40a60464bc43ee670a3)
· [Unofficial GitHub mirror](https://github.com/TinyCC/tinycc)

The bootstrap verifies the origin, both hashes, and checkout cleanliness.
Keep the source in ignored `vendor/tinycc/` and the binaries in ignored
`.build/tinycc/<mode>/`. Keep project code, configuration, docs, fixtures,
tests, and lockfiles in Git. Preserve any future TinyCC modifications as
tracked patches outside `vendor/` or in a deliberately managed fork.

## Set up and verify

Run from the repository root with Python 3.12.12, uv 0.13.13, Rust 1.100.0,
Git, Make, and native macOS arm64 Apple Command Line Tools with Clang/LLVM
17.0.0 and the macOS SDK. The first dependency sync and source fetch require
network access.

```sh
unset PYTHONPATH
uv sync --locked --no-editable --group analysis
uv run --locked --no-sync python -I -c 'import agentic_fuzzing; print(agentic_fuzzing.__file__)'
uv run --locked --no-sync python -I -m agentic_fuzzing.bootstrap fetch-tinycc
for mode in plain coverage sanitizer; do
    uv run --locked --no-sync python -I -m agentic_fuzzing.bootstrap build-tinycc "$mode" &&
    uv run --locked --no-sync python -I -m agentic_fuzzing.bootstrap smoke-tinycc "$mode" || exit 1
done
uv run --locked --no-sync python -I -m agentic_fuzzing.bootstrap smoke-toy
uv run --locked --no-sync python -I -m agentic_fuzzing.bootstrap smoke-toy-edges
uv run --locked --no-sync pytest -ra
cargo test --locked
cargo fmt --all --check
uv run --locked --no-sync ruff check .
uv run --locked --no-sync ruff format --check .
```

The package is installed as a regular wheel. Rerun the sync after editing
Python source before using `--no-sync`. The bootstrap runs TinyCC's
configuration probes and predefined-header generator in a scratch directory.
It copies the generated configuration into each project-local mode directory,
where Make compiles and links TinyCC. Each mode has a build manifest and
command logs.

## Coverage measurements

`smoke-toy` and `smoke-tinycc coverage` use LLVM source-based coverage and
report executed **source regions**. The TinyCC profile measures the compiler
while it consumes C fixtures and writes ELF64 AArch64 objects. The workflow
does not execute generated code.

`smoke-toy-edges` compiles the fixed branch fixture with
`-O0 -fsanitize-coverage=edge,trace-pc-guard,no-prune`. Its uninstrumented
collector exports one byte per compiler-emitted guard. For a fixed binary,
byte index `i` corresponds to guard ID `i + 1`. The byte is 1 if the guard
ran at least once in that process and 0 otherwise. This is presence coverage
at compiler-instrumented control-flow edges, including compiler-inserted
entry sites. It records neither hit counts nor source-region coordinates.
See [Clang SanitizerCoverage](https://clang.llvm.org/docs/SanitizerCoverage.html).

The test runs `A`, `B`, and `A` again in fresh processes, checks the known
branch outputs, and verifies that each branch has a unique edge and that
rerunning `A` gives the same edge set. The bytes are suitable for a LibAFL
`u8` map observer. A future integration can verify the map length against the
binary, clear the observer before an execution, and populate it with that
execution's map. Guard IDs are comparable within the same binary. The file
is exported on normal exit. A crash, timeout, or missing file does not
provide a valid all-zero observation. This path currently covers the toy
fixture. TinyCC's coverage build still reports source regions.

See the [setup report](docs/setup-report.md) and
[environment snapshot](docs/environment.json) for observed results.
