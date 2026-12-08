Set up this repository as a reproducible development workspace for my
2026/27 Computer Science dissertation.

Complete dependency installation, project scaffolding, and short toolchain
verification checks. Do not implement the complete agent or launch long
fuzzing campaigns.

PROJECT CONTEXT

I am developing a non-LLM agent using LinUCB, a contextual bandit algorithm,
to select mutation strategies during grey-box fuzzing.

Initial target: TinyCC.
Fuzzing framework: LibAFL.
Agent and experiment orchestration: Python.
Fuzzing engine integration: a small Rust component.
Initial baseline: uniform random mutation-strategy selection.
Possible later extension: a Random Forest-based policy.

The research contribution is adaptive mutation selection.
No LLM integration or deep learning framework is needed.

TARGET SCOPE

Fuzz TinyCC through its executable by supplying mutated C source files
and compiling them to object files.

An illustrative invocation is:
    tcc -c input.c -o output.o

Verify the actual invocation against the selected TinyCC revision.

Allow inputs to exercise preprocessing, parsing, type handling, code
generation, and object-file writing as far as they can reach.

Do not extract or restrict testing to a parser-only component.

Do not link final executables or run programs generated from mutated input.
Keep the compiler configuration and target architecture fixed and recorded.

1. INSPECT THE EXISTING WORKSPACE

Read applicable AGENTS.md files. Inspect repository contents, Git status,
existing environments, installed tools, OS, and CPU architecture.

My usual development computer is an Apple Silicon MacBook, but detect
the actual environment.

Preserve existing work. Reuse compatible configuration.
Use project-local environments and builds wherever practical.

Proceed with routine setup. If an action is blocked, continue independent
work and report the exact blocker.

2. SELECT AND PIN COMPATIBLE DEPENDENCIES

Default to Python 3.12 and pin an exact available patch version.
Explain any necessary departure from this choice.

Use uv, a local .venv, pyproject.toml, .python-version, and uv.lock unless
the repository already has an equivalent established workflow.

Python runtime dependencies:
- numpy
- scikit-learn

Analysis dependency group:
- pandas
- matplotlib

Development dependencies:
- pytest
- pytest-cov
- pytest-timeout
- ruff

Use standard-library TOML reading, JSON, CSV, logging, and subprocess
management where practical.

For native components, install or reuse:
- Git
- Rust and Cargo
- Clang/LLVM
- Make
- Additional build tools only where required

Check current official documentation and manifests before choosing the
LibAFL release, matching companion crates, Rust toolchain, and LLVM version.

Pin Rust in rust-toolchain.toml and record Rust dependencies in Cargo.lock.
Prefer a compatible released LibAFL version; otherwise pin an exact commit.

Obtain TinyCC source from the upstream repository linked at:
https://bellard.org/tcc/

Pin its exact commit and record its source URL.

Do not leave dependencies tracking moving branches.
Do not invent version numbers or assume all latest releases work together.

3. CLARIFY THE LANGUAGE AND LIBRARY BOUNDARIES

Use Python for LinUCB policy logic, configuration, logging, and experiments.
Use Rust for LibAFL integration and the high-frequency fuzzing loop.

Do not assume LibAFL can simply be installed as a Python package.
Only use Python bindings if their compatibility and required functionality
are verified.

Document a future Python–Rust interface with a long-lived worker and
configurable execution batches. Avoid launching Python for every mutation.

Document that batch size changes how often the agent makes decisions.

Explain:
- sklearn.linear_model.Ridge provides ridge regression.
- Ridge alone is not a LinUCB implementation.
- LinUCB additionally needs per-action state, confidence scores, selection,
  and online updates.
- NumPy can support those calculations.

Do not implement the full policy during this setup.

4. BUILD AND VERIFY TINYCC AND LIBAFL

Keep pinned third-party source separate from our code.
Create repeatable fetch and local-build scripts.

Build TinyCC and verify:
- A valid, self-contained C fixture produces an object file.
- A deliberately invalid fixture produces a normal diagnostic.
- Target execution has a timeout.
- Each invocation uses an isolated temporary working directory.

Distinguish these outcomes:
- Compilation accepted.
- Compilation rejected with diagnostics.
- Compiler crash or sanitizer report.
- Timeout.
- Infrastructure failure.

A rejected input is not automatically a compiler crash.
A rejected compilation does not necessarily indicate a syntax error.

Build a minimal Rust/LibAFL example using the selected version's actual API.

Detect platform compatibility. If a Linux container or VM is necessary,
provide a concrete reproducible configuration and state its architecture.
Identify emulation explicitly.

Do not silently switch architectures or change the system configuration
to work around build failures.

5. VERIFY REAL TARGET COVERAGE

First verify instrumentation using a tiny C target with known branches.
Demonstrate that different inputs produce different coverage observations.

Then attempt the equivalent instrumented TinyCC build and smoke test.
Use inputs exercising different C constructs and inspect coverage changes.

Record exactly what the coverage mechanism measures.
Clearly distinguish:
- Python test coverage from pytest-cov.
- Coverage inside the TinyCC compiler.
- Code in the object files TinyCC generates.

We are measuring compiler execution, not execution of generated programs.

If TinyCC instrumentation cannot be completed, document the exact blocker
and keep the working toy example. Do not claim TinyCC coverage works.

Where supported, provide a separate sanitizer-enabled target build for
checking compiler failures. Record its flags and verify compatibility.

6. KEEP THE MUTATION SET PROVISIONAL

Initial candidates:
- Bit flipping.
- Arithmetic changes to bytes or integer-sized chunks.
- Dictionary/token insertion or replacement.
- Splicing.
- Token-aware numeric-literal replacement.

Do not assume the final action set must contain exactly four strategies.
Do not implement all candidates during bootstrap.

Document which candidates have suitable built-in LibAFL implementations
and which would need custom code.

Clarify:
- Byte arithmetic is different from editing a numeric literal in C source.
- Dictionary mutation is different from taint-guided mutation.
- Dictionary mutation and ordinary splicing do not guarantee valid C.
- Token-aware changes do not guarantee semantic validity.

Create a configurable action-list format for later experiments.

7. PREPARE FOR A SHORT PILOT

Provide a small corpus of valid, self-contained C programs covering:
- Expressions and numeric literals.
- Declarations and types.
- Conditionals and loops.
- Arrays and pointers.
- Small functions.

Keep deliberately malformed fixtures separately.

Define future logging fields for:
- Run ID and random seed.
- Policy and selected mutation action.
- Context observed before the decision.
- Reward.
- New and cumulative target coverage.
- Execution count and elapsed time.
- Compilation acceptance/rejection.
- Compiler crashes, sanitizer findings, and timeouts.
- Decision batch size and relevant timing overhead.

Call the observable metric "compilation acceptance rate".
Do not label every rejected input "syntactically invalid".

Retain coverage observations from rejected inputs.
Do not add a mandatory validity filter or automatically give rejected
inputs a negative reward.

Keep reward design configurable. Document new coverage as the initial
candidate reward without implementing an arbitrary composite formula.

Document a later pilot comparing candidate mutators by coverage gain,
acceptance rate, execution cost, and reached compiler functionality.

8. ESTABLISH TEST-DRIVEN DEVELOPMENT

Use this workflow:
1. Write a meaningful failing test.
2. Implement the smallest correct behaviour.
3. Run relevant tests.
4. Refactor while keeping tests passing.

Configure pytest, integration-test markers, timeouts, and Ruff.
Use temporary directories and seeded randomness.
Use cargo test for Rust logic.

Test implemented behaviour, including:
- Valid and invalid TinyCC fixtures.
- Outcome classification.
- Timeout handling.
- Real coverage smoke tests.

Do not create placeholder tests that always pass.
Clearly report integration tests skipped because dependencies are missing.

Document future LinUCB tests:
- Regularised initialisation.
- Hand-calculated updates and confidence scores.
- Updating only the selected action.
- Agreement with sklearn Ridge under matching settings.
- Seeded tie-breaking.
- Invalid dimensions and non-finite inputs.

9. MAKE THE WORKSPACE REPRODUCIBLE

Use a small structure such as:
- src/agentic_fuzzing/
- rust/fuzz_engine/
- tests/unit/
- tests/integration/
- targets/toy/
- vendor/
- corpus/tinycc/
- configs/
- scripts/
- docs/
- results/

Adapt to existing repository conventions.

Provide commands for dependency syncing, fetching source, building,
testing, linting, formatting, coverage smoke tests, and version reporting.

Record exact versions, source revisions, OS, architecture, and build flags
in a machine-readable environment report.

Exclude caches, binaries, and large generated results from Git.

Document that policy comparisons must use the same target build,
configuration, initial corpus, mutation options, and resource budgets,
with repeated runs using recorded seeds.

Leave FuzzBench and additional evaluation targets for a later phase.

10. REPORT WHAT ACTUALLY WORKS

Run all feasible short verification checks.

Finish with:
- Installed dependencies and exact versions.
- Files created or changed.
- Passed, failed, skipped, and blocked checks.
- Whether real TinyCC coverage instrumentation works.
- Exact commands for reproducing the setup.
- The smallest next development milestone.

Separate completed functionality from planned functionality.
Do not claim the agent or full fuzzing integration is implemented.