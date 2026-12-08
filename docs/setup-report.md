# Dissertation setup report

**Verified on 8 December 2026.** The Python workspace and the minimal Rust/LibAFL example work on native Apple Silicon. The pinned TinyCC revision was available from the configured GitHub mirror. Its plain, coverage, and sanitizer builds passed the fixed-fixture smoke checks using a temporary local build directory.

## Changes on disk

| Area | Files and behavior |
| --- | --- |
| Python toolchain | `pyproject.toml`, `.python-version`, and `uv.lock` define the Python pin, locked dependencies, analysis group, pytest settings, and Ruff rules. The workspace has a populated local `.venv`. |
| Rust toolchain | `Cargo.toml`, `Cargo.lock`, and `rust-toolchain.toml` pin the Rust workspace. `rust/fuzz_engine/` contains a LibAFL `BytesInput` example that round-trips bytes from a fixed C fixture. |
| Build and verification | `src/agentic_fuzzing/bootstrap.py` provides the upstream fetch, three local build modes, smoke checks, and environment reporting. `target.py` runs fixed compiler fixtures. `coverage.py` reads LLVM profiles. `configs/toolchain.toml` records the TinyCC revision, architecture, timeout, and flags. |
| Fixtures and tests | `targets/toy/branches.c` tests LLVM instrumentation. `corpus/tinycc/` contains five self-contained C cases covering numeric expressions, declarations and types, loops and branches, arrays and pointers, and small functions. `tests/fixtures/rejected.c` is the deliberately malformed case. Tests live in `tests/unit/` and `tests/integration/`. |
| Pilot configuration | `configs/actions.toml` contains a provisional action list, uniform-random baseline, batch size, and candidate reward. It is a configuration format for future implementation. |
| Generated files | `.gitignore` excludes the local TinyCC checkout, build output, virtual environments, caches, and generated coverage files. The project tracks its own source, fixtures, corpus, tests, configuration, documentation, and lockfiles. |

## Verification

| Check | Result |
| --- | --- |
| Python dependency resolution | `uv lock --check --offline` passed. A locked sync dry run with the analysis group checked 27 packages and proposed zero changes. `pip check` found no broken requirements. |
| Python tests | **15 passed** with the three TinyCC build variants available. This includes the real LLVM toy integration test and three TinyCC integration cases. |
| Python test coverage | `pytest-cov` reported **51%** statement coverage across the Python package and **97%** for `target.py`. |
| Rust | `cargo test --locked --offline` passed one test. The example preserved all **100 bytes** of the C fixture. |
| Lint and format | Ruff and Rustfmt initially flagged scaffold formatting, plus an unused Python import. Those were fixed and all checks passed on rerun. |
| Toy LLVM coverage | The first build failed to locate `stdio.h`. Passing the macOS SDK path fixed it. Inputs `A` and `B` each covered **3** source regions, with **1** unique region each. |
| Sanitizer toolchain | A clean run of the toy C program linked and ran with AddressSanitizer and UndefinedBehaviorSanitizer enabled. |
| TinyCC fetch and builds | The original upstream fetch failed with `Could not resolve host: repo.or.cz`. The local checkout from the GitHub mirror matched the existing pin. All three variants built from that checkout and accepted five valid fixtures. Each rejected the malformed fixture with a normal diagnostic. The configure command timed out under `.build/tinycc/plain/` in the task session, so verification used a temporary build directory. |
| TinyCC coverage | `expressions.c` and `pointers.c` differed by **717** covered source regions. The rejected fixture also produced a profile with **2,531** covered regions. |

The smoke runner calls `tcc -c input.c -o output.o` in a fresh temporary directory with a five-second timeout. It classifies acceptance, rejection with a source diagnostic, a compiler signal or sanitizer report, timeout, and infrastructure failure. This TinyCC revision emits little-endian ELF64 AArch64 relocatable objects for `-c` on Darwin. The smoke test validates that header, and the fixture workflow ends after object creation and inspection.

LLVM coverage counts executed **source regions** in the instrumented process, identified by source file and start and end coordinates. It considers a region covered when its execution count is positive. The runner collects a profile from rejected inputs when available and records profile errors independently of the compilation outcome. With an instrumented TinyCC binary this would measure compiler execution, including paths taken before rejecting an input. Python statement coverage and code emitted into TinyCC object files are separate measurements. [LLVM source-based coverage documentation](https://clang.llvm.org/docs/SourceBasedCodeCoverage.html)

## Versions and target

- macOS **26.1**, Darwin **25.1.0**, **arm64**. Apple Clang **17.0.0** (`clang-1700.4.4.1`), Apple `llvm-cov` and `llvm-profdata` **17.0.0**, macOS SDK **26.1**, GNU Make **3.81**, and Git **2.50.1**.
- Python **3.12.12**, the installed 3.12 patch release. uv **0.13.13**. NumPy **2.5.5**, scikit-learn **1.9.1**, pandas **3.1.2**, and Matplotlib **3.11.2**.
- pytest **9.2.0**, pytest-cov **7.1.0**, pytest-timeout **2.4.0**, coverage **7.18.0**, and Ruff **0.17.6**.
- Rust and Cargo **1.100.0**, Rustfmt **1.11.0**, LibAFL and LibAFL Bolts **0.16.1**. The package manifest specifies Rust 1.93.1 as its minimum. The project pins the installed, tested Rust version. [LibAFL 0.16.1](https://docs.rs/crate/libafl/0.16.1)
- TinyCC **0.9.28rc** is pinned to `f830a1697e159056b75de40a60464bc43ee670a3`. The configured download uses the GitHub mirror. The compiler reports AArch64 Darwin and the configured target remains native `arm64-osx`. [TinyCC upstream](https://repo.or.cz/tinycc.git) · [GitHub mirror](https://github.com/TinyCC/tinycc)

The [machine-readable environment snapshot](environment.json) predates the mirror verification. The environment command below records the current configuration and any build manifests in the project's build directory. The coverage build adds Clang profile instrumentation and coverage mapping. The separate sanitizer build uses AddressSanitizer and UndefinedBehaviorSanitizer and halts on findings.

## Reproduce the checks

Run from the workspace root. Use Python 3.12.12, uv 0.13.13, native Apple Command Line Tools and Rust 1.100.0.

```sh
uv sync --locked --group analysis
uv run --locked --no-sync pytest --cov=agentic_fuzzing --cov-report=term-missing
uv run --locked --no-sync ruff check .
uv run --locked --no-sync ruff format --check .
cargo fmt --all --check
cargo test --locked
cargo run --locked -p fuzz-engine

PYTHONPATH=src .venv/bin/python -m agentic_fuzzing.bootstrap smoke-toy
PYTHONPATH=src .venv/bin/python -m agentic_fuzzing.bootstrap environment --output results/environment.json
```

The CLI examples set `PYTHONPATH` explicitly. A direct call through the inspected virtual environment failed to resolve the editable package during verification, although its metadata was present. Ruff's format check can be replaced with `uv run --locked --no-sync ruff format .` to apply formatting. The lockfiles record exact transitive versions.

## Download and build TinyCC after cloning

From the clone root, first run `uv sync --locked --group analysis` to prepare
the Python environment. The initial dependency sync and TinyCC download require
network access. Building requires the documented native macOS arm64 toolchain,
including Git, Apple Command Line Tools with Clang/LLVM 17.0.0 and the macOS SDK,
and Make.

```sh
export PYTHONPATH=src
.venv/bin/python -m agentic_fuzzing.bootstrap fetch-tinycc &&
    .venv/bin/python -m agentic_fuzzing.bootstrap build-tinycc plain &&
    .venv/bin/python -m agentic_fuzzing.bootstrap smoke-tinycc plain
```

Use `coverage` or `sanitizer` in place of `plain` in both commands to build and
check those variants.

The bootstrap fetches the exact revision from `configs/toolchain.toml` into
`vendor/tinycc/` and checks out a detached HEAD. A rerun reuses an existing
checkout with the expected origin and revision. It stops if either differs.
The build requires a clean checkout and refreshes build products and the manifest
under `.build/tinycc/<mode>/`. Keep the checkout and compiled binaries local.

Preserve future TinyCC changes as tracked patch files outside `vendor/`, with
their base revision and application order recorded, or in a deliberately
managed fork pinned to an exact commit. If patches are adopted, document how
the build applies them reproducibly. The current bootstrap builds the unmodified
upstream checkout.

## Planned research work

The next milestone is to rerun the verified builds in the project-local build directory from a terminal that can write there. That will leave the binaries and manifests available for the standard project checks.

Python will own experiment configuration, logging, and policy state. Rust will own LibAFL integration and the execution loop. A future Python worker can stay alive for the whole experiment and exchange versioned JSON Lines messages with Rust over a subprocess pipe. For each decision Rust can send a decision ID, action IDs, seed context, and the pre-decision feature vector. Python returns the chosen action, and Rust later reports the outcome and reward inputs under that decision ID. Configurable execution batches let Rust apply the action for multiple executions per decision. Changing batch size changes both policy decision frequency and communication overhead. The current Rust example exercises the native Rust API.

`sklearn.linear_model.Ridge` provides ridge regression. LinUCB also needs regularised per-action state, confidence scores, action selection, and online updates to the selected action. NumPy can implement the required linear algebra. Start with a failing test, implement the smallest correct behavior, run the relevant tests, then refactor. Future policy tests should cover regularised initialisation, hand-calculated updates and confidence scores, selected-action updates, comparison with Ridge under matching regularisation and intercept settings, seeded tie-breaking, invalid dimensions, and non-finite inputs. Use temporary directories, seeded randomness, pytest for Python, and `cargo test` for Rust logic.

LibAFL supplies bit flipping, arithmetic on bytes and integer-sized chunks, token insertion and replacement, and splicing. Token-aware numeric-literal replacement would need C-specific code. Byte arithmetic operates on encoded bytes, while literal editing operates on recognized C tokens. Dictionary mutations use a supplied token list. Taint-guided mutations use execution-derived input influence. Dictionary and splice operations can produce malformed C, and token-aware edits can still change program semantics or introduce semantic errors. [LibAFL mutator API](https://docs.rs/libafl/0.16.1/libafl/mutators/index.html)

For the future pilot, record run ID, random seed, policy, selected action, pre-decision context, reward, new and cumulative target coverage, execution count, elapsed time, compilation result, crashes, sanitizer findings, timeouts, batch size, and policy/IPC timing overhead. Define **compilation acceptance rate** as accepted divided by accepted plus rejected, and report other outcomes independently. Retain rejected inputs' coverage, keep reward configurable, and use newly covered regions as the first reward candidate. Leave acceptance filtering and automatic rejection penalties out of the pilot. Compare mutators by coverage gain, acceptance rate, execution cost, and which compiler components their profiles exercised. Use the same target build, configuration, initial corpus, mutation options, and budgets across policies, with repeated, recorded seeds.

The current program stops at fixed-fixture verification and a LibAFL byte round-trip. Policy execution, mutation scheduling, the Python–Rust worker, and pilot runs are future work. FuzzBench, additional targets, and a Random Forest policy are later extensions.
