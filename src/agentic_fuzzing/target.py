"""Compile checked-in C fixtures to temporary object files."""

import os
import re
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

Region = tuple[str, int, int, int, int]
CoverageReader = Callable[[Path], frozenset[Region]]
SANITIZER = re.compile(
    r"(?:AddressSanitizer|UndefinedBehaviorSanitizer|LeakSanitizer):|: runtime error:"
)
SOURCE_DIAGNOSTIC = re.compile(r"(?m)^input\.c:\d+(?::\d+)?:[^\n]*\berror:")


class Outcome(StrEnum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    CRASH = "compiler_crash_or_sanitizer"
    TIMEOUT = "timeout"
    INFRASTRUCTURE_FAILURE = "infrastructure_failure"


@dataclass(frozen=True)
class Compilation:
    outcome: Outcome
    returncode: int | None = None
    stdout: str = ""
    stderr: str = ""
    detail: str = ""
    coverage: frozenset[Region] | None = None
    coverage_error: str | None = None
    object_header: bytes = b""


def compile_fixture(
    compiler: Path,
    source: bytes,
    timeout: float,
    coverage_reader: CoverageReader | None = None,
) -> Compilation:
    compiler = compiler.resolve()
    try:
        with tempfile.TemporaryDirectory(prefix="tinycc-fixture-") as directory:
            working = Path(directory)
            output = working / "output.o"
            raw_profile = working / "compile.profraw"
            (working / "input.c").write_bytes(source)
            env = {
                **os.environ,
                "LC_ALL": "C",
                "LLVM_PROFILE_FILE": str(raw_profile),
                "ASAN_OPTIONS": "halt_on_error=1:detect_leaks=0",
                "UBSAN_OPTIONS": "halt_on_error=1",
            }
            run = subprocess.run(
                [str(compiler), "-c", "input.c", "-o", "output.o"],
                cwd=working,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
            header = b""
            detail = ""
            if run.returncode < 0 or SANITIZER.search(run.stderr):
                outcome = Outcome.CRASH
            elif run.returncode == 0 and output.is_file() and output.stat().st_size > 0:
                outcome = Outcome.ACCEPTED
                with output.open("rb") as artifact:
                    header = artifact.read(32)
            elif run.returncode == 1 and SOURCE_DIAGNOSTIC.search(run.stdout + "\n" + run.stderr):
                outcome = Outcome.REJECTED
            else:
                outcome = Outcome.INFRASTRUCTURE_FAILURE
                detail = "Missing object file or unexpected compiler exit without a source error."

            regions = None
            coverage_error = None
            if coverage_reader is not None:
                try:
                    regions = coverage_reader(raw_profile)
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
                    coverage_error = str(error)

            return Compilation(
                outcome,
                run.returncode,
                run.stdout,
                run.stderr,
                detail,
                regions,
                coverage_error,
                header,
            )
    except subprocess.TimeoutExpired as error:
        return Compilation(
            Outcome.TIMEOUT,
            stdout=(error.stdout or b"").decode(errors="replace"),
            stderr=(error.stderr or b"").decode(errors="replace"),
            detail=f"Compiler exceeded {timeout} seconds.",
        )
    except OSError as error:
        return Compilation(Outcome.INFRASTRUCTURE_FAILURE, detail=str(error))
