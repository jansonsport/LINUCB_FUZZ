"""Build and verify the pinned toolchain using a small set of fixed fixtures."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import shlex
import struct
import subprocess
import tempfile
import tomllib
from functools import partial
from pathlib import Path

from .coverage import covered_regions
from .target import Outcome, compile_fixture

ROOT = Path.cwd()
CONFIG = tomllib.loads((ROOT / "configs" / "toolchain.toml").read_text())
TINYCC = CONFIG["tinycc"]
BUILD_ROOT = ROOT / ".build" / "tinycc"
SOURCE = ROOT / "vendor" / "tinycc"
CORPUS = ROOT / "corpus" / "tinycc"
REJECTED = ROOT / "tests" / "fixtures" / "rejected.c"


def checked(command, **kwargs):
    result = subprocess.run(
        command, capture_output=True, text=True, timeout=90, check=False, **kwargs
    )
    if result.returncode:
        output = (result.stdout + result.stderr).strip()
        raise RuntimeError(f"{shlex.join(command)} exited {result.returncode}\n{output}")
    return result.stdout.strip()


def llvm_tools():
    if platform.system() != "Darwin":
        raise FileNotFoundError("This bootstrap expects Apple Command Line Tools.")
    paths = {
        tool: checked(["xcrun", "--find", tool]) for tool in ("clang", "llvm-profdata", "llvm-cov")
    }
    for tool, path in paths.items():
        version = checked([path, "--version"])
        if f"version {CONFIG['llvm']['version']}" not in version.splitlines()[0]:
            raise RuntimeError(f"Unexpected LLVM version for {tool}: {version}")
    return paths


def source_at(path):
    root = checked(["git", "-C", str(path), "rev-parse", "--show-toplevel"])
    if Path(root).resolve() != path.resolve():
        raise RuntimeError(f"{path} is not the root of a Git checkout.")
    revision, source_tree = checked(
        ["git", "-C", str(path), "rev-parse", "HEAD", "HEAD^{tree}"]
    ).splitlines()
    return {
        "revision": revision,
        "source_tree": source_tree,
        "origin": checked(["git", "-C", str(path), "remote", "get-url", "origin"]),
        "clean": not checked(
            ["git", "-C", str(path), "status", "--porcelain", "--untracked-files=all"]
        ),
    }


def verify_source(path):
    source = source_at(path)
    for field, expected in (
        ("revision", TINYCC["revision"]),
        ("source_tree", TINYCC["source_tree"]),
        ("origin", TINYCC["source"]),
    ):
        if source[field] != expected:
            raise RuntimeError(
                f"{path} has unexpected {field} {source[field]}. Expected {expected}."
            )
    if not source["clean"]:
        raise RuntimeError(f"{path} contains local changes.")
    return source


def fetch_tinycc():
    if SOURCE.is_symlink():
        raise RuntimeError(f"{SOURCE} is a symlink. Use a checkout at this path.")
    if SOURCE.exists():
        return verify_source(SOURCE)

    SOURCE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tinycc-fetch-", dir=SOURCE.parent) as temporary:
        tree = Path(temporary) / "checkout"
        checked(["git", "init", "-q", str(tree)])
        checked(["git", "remote", "add", "origin", TINYCC["source"]], cwd=tree)
        checked(["git", "fetch", "--depth=1", "origin", TINYCC["revision"]], cwd=tree)
        checked(["git", "checkout", "--quiet", "--detach", "FETCH_HEAD"], cwd=tree)
        source = verify_source(tree)
        tree.rename(SOURCE)
        return source


def prepare_build(build, configure, clang, env):
    # The upstream shell and c2str write configuration files themselves.
    # Isolate those probes. Make compiles and links the compiler in build.
    predefs_compile = [clang, "-DC2STR", str(SOURCE / "conftest.c"), "-o", "c2str"]
    predefs_generate = ["./c2str", str(SOURCE / "include" / "tccdefs.h"), "tccdefs_.h"]
    with tempfile.TemporaryDirectory(prefix="linucb-tinycc-config-") as directory:
        staged = Path(directory)
        output = checked(configure, cwd=staged, env=env)
        (build / "configure.log").write_text(output + "\n")
        checked(predefs_compile, cwd=staged, env=env)
        checked(predefs_generate, cwd=staged, env=env)
        for name in ("config.mak", "config.h", "config.texi", "tccdefs_.h"):
            destination = build / name
            if destination.is_symlink():
                raise RuntimeError(f"Will not overwrite a symlink at {destination}.")
            destination.write_bytes((staged / name).read_bytes())
    return [predefs_compile, predefs_generate]


def build_tinycc(mode):
    actual = (platform.system(), platform.machine())
    expected = (TINYCC["system"], TINYCC["architecture"])
    if actual != expected:
        raise RuntimeError(f"TinyCC build requires {expected}, detected {actual}.")
    if not (SOURCE / "configure").is_file():
        raise FileNotFoundError("Pinned TinyCC source is missing. Run fetch-tinycc first.")
    source = fetch_tinycc()
    tools = llvm_tools()
    sdk = checked(["xcrun", "--show-sdk-path"])
    flags = CONFIG["build"][mode]
    build = BUILD_ROOT / mode
    build.mkdir(parents=True, exist_ok=True)
    manifest = build / "build.json"
    manifest.unlink(missing_ok=True)
    env = {**os.environ, "SDKROOT": sdk}
    for key in ("CFLAGS", "CPPFLAGS", "LDFLAGS", "MAKEFLAGS", "MFLAGS", "ARCHFLAGS"):
        env.pop(key, None)
    configure = [
        "sh",
        str(SOURCE / "configure"),
        f"--cc={tools['clang']}",
        f"--tccdir={SOURCE}",
        *TINYCC["configure_flags"],
        f"--extra-cflags={' '.join(flags['cflags'])}",
        f"--extra-ldflags={' '.join(flags['ldflags'])}",
    ]
    make = [
        "make",
        "-B",
        "-o",
        "tccdefs_.h",
        "-f",
        str(SOURCE / "Makefile"),
        "GITHASH=no",
        *TINYCC["make_targets"],
    ]
    predefs = prepare_build(build, configure, tools["clang"], env)
    (build / "make.log").write_text(checked(make, cwd=build, env=env) + "\n")
    binary = build / "tcc"
    with binary.open("rb") as artifact:
        digest = hashlib.file_digest(artifact, "sha256").hexdigest()
    manifest.write_text(
        json.dumps(
            {
                **source,
                "target": TINYCC["target"],
                "sha256": digest,
                "sdk": sdk,
                "version": checked([str(binary), "-v"], cwd=build),
                "configure": configure,
                "predefs": predefs,
                "make": make,
                "build_directory": str(build.relative_to(ROOT)),
                "binary": str(binary.relative_to(ROOT)),
                "clang_version": checked([tools["clang"], "--version"]),
            },
            indent=2,
        )
        + "\n"
    )
    return binary


def build_binary(mode):
    build = BUILD_ROOT / mode
    binary = build / "tcc"
    manifest = build / "build.json"
    if not manifest.is_file() or not binary.is_file():
        raise FileNotFoundError(f"TinyCC {mode} build missing. Run build-tinycc {mode}.")
    entry = json.loads(manifest.read_text())
    with binary.open("rb") as artifact:
        digest = hashlib.file_digest(artifact, "sha256").hexdigest()
    if (
        entry["revision"] != TINYCC["revision"]
        or entry.get("source_tree") != TINYCC["source_tree"]
        or entry["sha256"] != digest
    ):
        raise RuntimeError(f"TinyCC {mode} build does not match its recorded revision or hash.")
    return binary


def toy_coverage_smoke():
    tools = llvm_tools()
    sdk = checked(["xcrun", "--show-sdk-path"])
    source = ROOT / "targets" / "toy" / "branches.c"
    with tempfile.TemporaryDirectory(prefix="linucb-toy-") as temporary:
        directory = Path(temporary)
        binary = directory / "branches"
        flags = CONFIG["build"]["coverage"]
        checked(
            [
                tools["clang"],
                "-isysroot",
                sdk,
                *flags["cflags"],
                str(source),
                *flags["ldflags"],
                "-o",
                str(binary),
            ],
            cwd=directory,
        )
        observations = {}
        for argument in ("A", "B"):
            profile = directory / f"{argument}.profraw"
            output = checked(
                [str(binary)],
                cwd=directory,
                input=argument,
                env={**os.environ, "LLVM_PROFILE_FILE": str(profile)},
            )
            regions = covered_regions(binary, profile, tools["llvm-profdata"], tools["llvm-cov"])
            observations[argument] = (output, regions)

    (a_output, a_regions), (b_output, b_regions) = observations.values()
    if (a_output, b_output) != ("A branch", "other branch"):
        raise RuntimeError(f"Unexpected branch outputs: {a_output!r}, {b_output!r}")
    if not a_regions - b_regions or not b_regions - a_regions:
        raise RuntimeError("Expected coverage regions unique to each toy branch.")
    return {
        "regions": {"A": len(a_regions), "B": len(b_regions)},
        "unique_regions": {"A": len(a_regions - b_regions), "B": len(b_regions - a_regions)},
    }


def toy_edge_smoke():
    clang = llvm_tools()["clang"]
    sdk = checked(["xcrun", "--show-sdk-path"])
    source = ROOT / "targets" / "toy"
    build = ROOT / ".build" / "toy-edge"
    build.mkdir(parents=True, exist_ok=True)
    binary = build / "branches"
    instrumented = build / "branches.o"
    flags = ["-O0", "-fsanitize-coverage=edge,trace-pc-guard,no-prune"]
    compiler = [clang, "-isysroot", sdk]
    checked([*compiler, *flags, "-c", str(source / "branches.c"), "-o", str(instrumented)])
    checked([*compiler, str(instrumented), str(source / "edge_map.c"), "-o", str(binary)])

    edge_sets = {}
    with tempfile.TemporaryDirectory(prefix="linucb-toy-edge-") as temporary:
        directory = Path(temporary)
        for sample, branch in (("A", "A branch"), ("B", "other branch"), ("A-repeat", "A branch")):
            path = directory / f"{sample}.map"
            output = checked(
                [str(binary)],
                cwd=directory,
                input=sample[0],
                env={**os.environ, "LINUCB_EDGE_MAP": str(path)},
            )
            bitmap = path.read_bytes()
            if output != branch or not bitmap or set(bitmap) - {0, 1}:
                raise RuntimeError(f"Unexpected branch output or edge map for {sample}.")
            edge_sets[sample] = {index for index, bit in enumerate(bitmap) if bit}
            if sample == "A":
                map_size = len(bitmap)
            elif len(bitmap) != map_size:
                raise RuntimeError(f"Unexpected edge map length for {sample}.")

    a, b = edge_sets["A"], edge_sets["B"]
    unique = {"A": len(a - b), "B": len(b - a)}
    if unique != {"A": 1, "B": 1} or not a & b or edge_sets["A-repeat"] != a:
        raise RuntimeError("Expected a shared path, one edge per branch, and a repeatable map.")
    return {"map_size": map_size, "edges": {"A": sorted(a), "B": sorted(b)}, "unique_edges": unique}


def tinycc_smoke(mode):
    binary = build_binary(mode)
    reader = None
    if mode == "coverage":
        tools = llvm_tools()
        reader = partial(
            covered_regions, binary, profdata=tools["llvm-profdata"], cov=tools["llvm-cov"]
        )

    observed = {}
    coverage = {}
    for fixture in [*sorted(CORPUS.glob("*.c")), REJECTED]:
        result = compile_fixture(binary, fixture.read_bytes(), TINYCC["timeout_seconds"], reader)
        expected = Outcome.REJECTED if fixture == REJECTED else Outcome.ACCEPTED
        if result.outcome != expected:
            raise RuntimeError(
                f"{fixture.name}: expected {expected}, got {result.outcome}\n"
                f"{result.detail}\n{result.stdout}{result.stderr}"
            )
        if expected == Outcome.ACCEPTED:
            # TinyCC writes ELF objects for -c, including on Darwin.
            header = result.object_header
            # ELF magic, 64-bit class, little-endian data, then ET_REL and EM_AARCH64.
            if (
                len(header) < 32
                or header[:6] != b"\x7fELF\x02\x01"
                or struct.unpack_from("<HH", header, 16) != (1, 183)
            ):
                raise RuntimeError(f"{fixture.name}: expected {TINYCC['object_format']}.")
        row = {"outcome": result.outcome, "returncode": result.returncode}
        if expected == Outcome.REJECTED:
            row["diagnostic"] = (result.stdout + result.stderr).strip()
        if reader is not None:
            if not result.coverage:
                raise RuntimeError(f"{fixture.name}: {result.coverage_error or 'empty coverage'}")
            coverage[fixture.name] = result.coverage
            row["regions"] = len(result.coverage)
        observed[fixture.name] = row

    report = {"mode": mode, "fixtures": observed}
    if reader is not None:
        differing = coverage["expressions.c"] ^ coverage["pointers.c"]
        if not differing:
            raise RuntimeError("TinyCC coverage was identical for expressions.c and pointers.c.")
        report["different_regions_expressions_vs_pointers"] = len(differing)
    return report


def version(command):
    try:
        return checked(command)
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        return {"unavailable": str(error)}


def build_report(mode):
    manifest = BUILD_ROOT / mode / "build.json"
    return json.loads(manifest.read_text()) if manifest.is_file() else None


def environment_report():
    installed = {}
    for name in [
        "uv",
        "numpy",
        "scikit-learn",
        "pandas",
        "matplotlib",
        "pytest",
        "pytest-cov",
        "pytest-timeout",
        "ruff",
        "coverage",
    ]:
        try:
            installed[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            installed[name] = None
    rust_manifest = tomllib.loads((ROOT / "Cargo.lock").read_text())
    commands = {
        "clang": ["xcrun", "clang", "--version"],
        "llvm_cov": ["xcrun", "llvm-cov", "--version"],
        "llvm_profdata": ["xcrun", "llvm-profdata", "--version"],
        "make": ["make", "--version"],
        "git": ["git", "--version"],
        "rustc": ["rustc", "-Vv"],
        "cargo": ["cargo", "--version"],
        "rustfmt": ["rustfmt", "--version"],
        "uv": ["uv", "--version"],
        "macos_sdk": ["xcrun", "--show-sdk-version"],
    }
    return {
        "os": platform.system(),
        "os_version": platform.mac_ver()[0] or platform.release(),
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "hardware_architecture": version(["uname", "-m"]),
        "python": platform.python_version(),
        "python_requested": (ROOT / ".python-version").read_text().strip(),
        "tools": {name: version(command) for name, command in commands.items()},
        "python_packages": installed,
        "python_lock_present": (ROOT / "uv.lock").is_file(),
        "rust_packages": {
            package["name"]: package["version"]
            for package in rust_manifest["package"]
            if package["name"].startswith("libafl")
        },
        "target_configuration": CONFIG,
        "tinycc_source": verify_source(SOURCE) if SOURCE.exists() else None,
        "tinycc_builds": {mode: build_report(mode) for mode in CONFIG["build"]},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch-tinycc")
    commands.add_parser("smoke-toy")
    commands.add_parser("smoke-toy-edges")
    report = commands.add_parser("environment")
    report.add_argument("--output", type=Path)
    for name in ("build-tinycc", "smoke-tinycc"):
        commands.add_parser(name).add_argument("mode", choices=CONFIG["build"])
    args = parser.parse_args()

    try:
        match args.command:
            case "fetch-tinycc":
                fetch_tinycc()
                print(f"{TINYCC['revision']}  {SOURCE}")
            case "build-tinycc":
                print(build_tinycc(args.mode))
            case "smoke-toy":
                print(json.dumps(toy_coverage_smoke(), indent=2))
            case "smoke-toy-edges":
                print(json.dumps(toy_edge_smoke(), indent=2))
            case "smoke-tinycc":
                print(json.dumps(tinycc_smoke(args.mode), indent=2))
            case "environment":
                content = json.dumps(environment_report(), indent=2) + "\n"
                if args.output:
                    args.output.parent.mkdir(parents=True, exist_ok=True)
                    args.output.write_text(content)
                else:
                    print(content, end="")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
