import sys
from pathlib import Path

import pytest

from agentic_fuzzing.target import Outcome, compile_fixture


@pytest.fixture
def compiler(tmp_path):
    return tmp_path / "compiler"


def write_compiler(path, body):
    path.write_text(f"#!{Path(sys.executable).absolute()}\n{body}")
    path.chmod(0o755)


def test_accepted_only_with_object_and_isolated_runs(compiler):
    write_compiler(
        compiler,
        "from pathlib import Path\n"
        "import sys\n"
        "assert sys.argv[1:] == ['-c', 'input.c', '-o', 'output.o']\n"
        "assert Path('input.c').read_text() == 'int fixture;'\n"
        "assert not Path('output.o').exists()\n"
        "Path('output.o').write_bytes(b'object')\n"
        "print(Path.cwd())\n",
    )
    results = [compile_fixture(compiler, b"int fixture;", 2) for _ in range(2)]
    assert all(result.outcome == Outcome.ACCEPTED for result in results)
    directories = [Path(result.stdout.strip()) for result in results]
    assert directories[0] != directories[1]
    assert not any(directory.exists() for directory in directories)


@pytest.mark.parametrize(
    ("body", "outcome"),
    [
        ("print('input.c:1: error: incompatible types')\nraise SystemExit(1)", Outcome.REJECTED),
        ("import os, signal\nos.kill(os.getpid(), signal.SIGTERM)", Outcome.CRASH),
        (
            "import sys\nprint('ERROR: AddressSanitizer: test fixture', file=sys.stderr)"
            "\nraise SystemExit(1)",
            Outcome.CRASH,
        ),
        (
            "import sys\nprint('fixture.c:1:2: runtime error: test fixture', file=sys.stderr)",
            Outcome.CRASH,
        ),
        ("raise SystemExit(0)", Outcome.INFRASTRUCTURE_FAILURE),
        ("raise SystemExit(1)", Outcome.INFRASTRUCTURE_FAILURE),
        ("print('internal setup error')\nraise SystemExit(2)", Outcome.INFRASTRUCTURE_FAILURE),
        ("import time\ntime.sleep(30)", Outcome.TIMEOUT),
    ],
)
def test_outcomes(compiler, body, outcome):
    write_compiler(compiler, body)
    timeout = 0.2 if outcome == Outcome.TIMEOUT else 2
    assert compile_fixture(compiler, b"int fixture;", timeout).outcome == outcome


def test_missing_compiler(compiler):
    result = compile_fixture(compiler, b"int fixture;", 2)
    assert result.outcome == Outcome.INFRASTRUCTURE_FAILURE
    assert result.detail


def test_coverage_collected_on_rejection(compiler):
    write_compiler(
        compiler,
        "import os\nfrom pathlib import Path\n"
        "Path(os.environ['LLVM_PROFILE_FILE']).write_bytes(b'profile')\n"
        "print('input.c:1: error: expected expression')\nraise SystemExit(1)",
    )
    seen = []

    def read_profile(profile):
        assert profile.read_bytes() == b"profile"
        seen.append(profile)
        return frozenset({("fixture.c", 1, 1, 2, 1)})

    result = compile_fixture(compiler, b"invalid", 2, read_profile)
    assert result.outcome == Outcome.REJECTED
    assert result.coverage == {("fixture.c", 1, 1, 2, 1)}
    assert not seen[0].exists()
