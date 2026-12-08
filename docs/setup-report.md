# Dissertation setup report

**Verified on 8 December 2026.** The normal bootstrap built all three TinyCC variants in `.build/tinycc/<mode>/` on native Apple Silicon. Every fixed-fixture smoke check passed. The installed Python package imported in isolated mode with `PYTHONPATH` unset. The pinned GitHub mirror checkout was clean and matched both the commit and root source-tree hashes.

## Changes on disk

| Area | Files and behavior |
| --- | --- |
| Python toolchain | `pyproject.toml`, `.python-version`, and `uv.lock` define the Python pin, locked dependencies, analysis group, pytest settings, and Ruff rules. The workspace has a populated local `.venv`. |
| Rust toolchain | `Cargo.toml`, `Cargo.lock`, and `rust-toolchain.toml` pin the Rust workspace. `rust/fuzz_engine/` contains a LibAFL `BytesInput` example that round-trips bytes from a fixed C fixture. |
| Build and verification | `src/agentic_fuzzing/bootstrap.py` verifies the mirror checkout, prepares the native configuration, builds each mode, and records the results. `target.py` runs fixed compiler fixtures. `coverage.py` reads LLVM source-region profiles. `configs/toolchain.toml` records the TinyCC commit, tree hash, architecture, timeout, and flags. |
| Fixtures and tests | `targets/toy/branches.c` tests LLVM instrumentation. `targets/toy/edge_map.c` exports the toy SanitizerCoverage map. The five valid C fixtures in `corpus/tinycc/` cover numeric expressions, types, control flow, arrays, pointers, and functions. The malformed fixture lives in `tests/fixtures/`. |
| Pilot configuration | `configs/actions.toml` contains a provisional action list, uniform-random baseline, batch size, and candidate reward. It is a configuration format for future implementation. |
| Generated files | `.gitignore` excludes the local TinyCC checkout, build output, virtual environments, caches, and generated coverage files. The project tracks its own source, fixtures, corpus, tests, configuration, documentation, and lockfiles. |

## Verification

| Check | Result |
| --- | --- |
| Python install and import | Passed. The locked offline sync installed a regular wheel. `python -I` imported it from `.venv/lib/python3.12/site-packages` and ran the bootstrap CLI with `PYTHONPATH` unset. |
| Python tests | **16 passed, 0 failed, 0 skipped.** All three TinyCC integration cases and both toy instrumentation cases ran. |
| Python test coverage | `pytest-cov` reported **61%** statement coverage for the installed package and **97%** for `target.py`. |
| Rust | `cargo test --locked --offline` passed its byte-preservation test. |
| Lint and format | Ruff lint, Ruff format, Rustfmt, and `git diff --check` passed. |
| TinyCC checkout and builds | The existing detached mirror checkout matched both hashes and had an empty status, including ignored and untracked files. The bootstrap compiled and linked all three variants in their project-local build directories. The pinned revision and dependency lockfiles were preserved. |
| TinyCC smoke checks | Each build accepted all five valid fixtures and rejected the malformed fixture with a normal diagnostic. The sanitizer build reported no findings on these fixtures. |
| TinyCC source regions | The region sets for `expressions.c` and `pointers.c` differed by **717** regions. The malformed input still produced a profile covering **2,531** regions. |
| Toy source regions | Inputs `A` and `B` each covered **3** source regions, with **1** unique region each. |
| Toy edge coverage | The four-byte guard maps set indices `{0, 1, 3}` for `A` and `{0, 2, 3}` for `B`. A fresh repeat of `A` returned the same set. |

The initial configure trace stopped at the shell redirection that creates
`config.mak`. A minimal shell redirection returned `Operation not permitted`
in the workspace and succeeded under `/private/tmp`. A project-local Make
probe also failed when `c2str` tried to write the predefined header. The
bootstrap now runs only the vendor configure probes and header generator in
scratch space, then stages their configuration files in each normal build
directory. Make compiles and links TinyCC there. The workspace remains usable
under the observed shell restriction.

Before the packaging fix, `python -Iv` reported skipping the editable
install's hidden `.pth` file. The regular wheel install avoids that mechanism.
The uv cache is project-local, and pytest uses the installed package.

The smoke runner calls `tcc -c input.c -o output.o` in a fresh temporary directory with a five-second timeout. It classifies acceptance, rejection with a source diagnostic, a compiler signal or sanitizer report, timeout, and infrastructure failure. This TinyCC revision emits little-endian ELF64 AArch64 relocatable objects for `-c` on Darwin. The smoke test validates that header, and the fixture workflow ends after object creation and inspection.

LLVM source-based coverage counts executed **source regions**, identified by source file and start and end coordinates. The runner retains TinyCC profiles from rejected inputs. The separate toy edge map records whether each Clang-inserted guard ran and can be consumed as a LibAFL byte map. TinyCC edge instrumentation and LibAFL consumption are future integration work. [LLVM source-based coverage documentation](https://clang.llvm.org/docs/SourceBasedCodeCoverage.html) · [Edge map definition and limits](../README.md#coverage-measurements)

## Versions and target

- macOS **26.1**, Darwin **25.1.0**, **arm64**. Apple Clang **17.0.0** (`clang-1700.4.4.1`), Apple `llvm-cov` and `llvm-profdata` **17.0.0**, macOS SDK **26.1**, GNU Make **3.81**, and Git **2.50.1**.
- Python **3.12.12**, the installed 3.12 patch release. uv **0.13.13**. NumPy **2.5.5**, scikit-learn **1.9.1**, pandas **3.1.2**, and Matplotlib **3.11.2**.
- pytest **9.2.0**, pytest-cov **7.1.0**, pytest-timeout **2.4.0**, coverage **7.18.0**, and Ruff **0.17.6**.
- Rust and Cargo **1.100.0**, Rustfmt **1.11.0**, LibAFL and LibAFL Bolts **0.16.1**. The package manifest specifies Rust 1.93.1 as its minimum. The project pins the installed, tested Rust version. [LibAFL 0.16.1](https://docs.rs/crate/libafl/0.16.1)
- TinyCC **0.9.28rc** is pinned to `f830a1697e159056b75de40a60464bc43ee670a3`. The configured download uses the GitHub mirror. The compiler reports AArch64 Darwin and the configured target remains native `arm64-osx`. [TinyCC upstream](https://repo.or.cz/tinycc.git) · [GitHub mirror](https://github.com/TinyCC/tinycc)

The [machine-readable environment snapshot](environment.json) records the
actual checkout, detected toolchain, build commands and flags, and SHA-256 for
each resulting binary. The untracked `results/workspace-verification.log`
contains the full command output and exit codes. Each mode also has
`configure.log`, `make.log`, and `build.json`.

## Reproduce the checks

Run the [setup and verification commands](../README.md#set-up-and-verify) from
the workspace root. The final checks all passed. The initial direct configure
and predefined-header probes failed as described above. The mirror fetch command
verified the existing local checkout. A fresh network download was not part of
the final run.

```sh
unset PYTHONPATH
uv run --locked --no-sync python -I -m agentic_fuzzing.bootstrap environment --output docs/environment.json
```

## Planned research work

The build and fixed-fixture verification are ready for subsequent research work.

Python will own experiment configuration, logging, and policy state. Rust will own LibAFL integration and the execution loop. A future Python worker can stay alive for the whole experiment and exchange versioned JSON Lines messages with Rust over a subprocess pipe. For each decision Rust can send a decision ID, action IDs, seed context, and the pre-decision feature vector. Python returns the chosen action, and Rust later reports the outcome and reward inputs under that decision ID. Configurable execution batches let Rust apply the action for multiple executions per decision. Changing batch size changes both policy decision frequency and communication overhead. The current Rust example exercises the native Rust API.

`sklearn.linear_model.Ridge` provides ridge regression. LinUCB also needs regularised per-action state, confidence scores, action selection, and online updates to the selected action. NumPy can implement the required linear algebra. Start with a failing test, implement the smallest correct behavior, run the relevant tests, then refactor. Future policy tests should cover regularised initialisation, hand-calculated updates and confidence scores, selected-action updates, comparison with Ridge under matching regularisation and intercept settings, seeded tie-breaking, invalid dimensions, and non-finite inputs. Use temporary directories, seeded randomness, pytest for Python, and `cargo test` for Rust logic.

LibAFL supplies bit flipping, arithmetic on bytes and integer-sized chunks, token insertion and replacement, and splicing. Token-aware numeric-literal replacement would need C-specific code. Byte arithmetic operates on encoded bytes, while literal editing operates on recognized C tokens. Dictionary mutations use a supplied token list. Taint-guided mutations use execution-derived input influence. Dictionary and splice operations can produce malformed C, and token-aware edits can still change program semantics or introduce semantic errors. [LibAFL mutator API](https://docs.rs/libafl/0.16.1/libafl/mutators/index.html)

For the future pilot, record run ID, random seed, policy, selected action, pre-decision context, reward, new and cumulative target coverage, execution count, elapsed time, compilation result, crashes, sanitizer findings, timeouts, batch size, and policy/IPC timing overhead. Define **compilation acceptance rate** as accepted divided by accepted plus rejected, and report other outcomes independently. Retain rejected inputs' coverage, keep reward configurable, and use newly covered regions as the first reward candidate. Leave acceptance filtering and automatic rejection penalties out of the pilot. Compare mutators by coverage gain, acceptance rate, execution cost, and which compiler components their profiles exercised. Use the same target build, configuration, initial corpus, mutation options, and budgets across policies, with repeated, recorded seeds.

The current program stops at fixed-fixture verification and a LibAFL byte round-trip. Policy execution, mutation scheduling, the Python–Rust worker, and pilot runs are future work. FuzzBench, additional targets, and a Random Forest policy are later extensions.
