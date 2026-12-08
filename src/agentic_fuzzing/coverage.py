"""Read Clang source-based coverage for one instrumented process."""

import json
import subprocess
from pathlib import Path

from .target import Region


def covered_regions(binary: Path, profile: Path, profdata: str, cov: str) -> frozenset[Region]:
    if not profile.is_file() or profile.stat().st_size == 0:
        raise FileNotFoundError(f"No LLVM coverage profile produced by {binary}")
    indexed = profile.with_suffix(".profdata")
    commands = (
        [profdata, "merge", "-sparse", str(profile), "-o", str(indexed)],
        [cov, "export", str(binary), f"-instr-profile={indexed}"],
    )
    for command in commands:
        result = subprocess.run(command, capture_output=True, text=True, timeout=15, check=False)
        if result.returncode:
            raise RuntimeError(
                f"{command[0]} failed ({result.returncode}): {result.stderr.strip()}"
            )
    document = json.loads(result.stdout)
    if document["type"] != "llvm.coverage.json.export" or not document["version"].startswith("2."):
        raise ValueError(f"Unexpected llvm-cov export format: {document['version']}")

    regions = set()
    for data in document["data"]:
        for function in data["functions"]:
            for line, col, end_line, end_col, count, file_id, _, kind in function["regions"]:
                if count > 0 and kind == 0:
                    regions.add((function["filenames"][file_id], line, col, end_line, end_col))
    return frozenset(regions)
