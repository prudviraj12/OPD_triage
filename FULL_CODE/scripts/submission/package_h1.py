"""Package M1887_H1.zip from a fresh clone of the committed project, without .git metadata.

    python -m scripts.submission.package_h1            # fresh local clone of the committed branch
    python -m scripts.submission.package_h1 --remote   # fresh clone of origin/main (must equal local HEAD)

The archive holds only README.md, .gitignore, FULL_CODE/ and submission/ (plus LICENSE if one is
committed) at its top level, with no parent folder. Only files tracked by Git are included.
"""

import argparse
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from ml.data_processing.official_data import SUB
from ml.evaluation.submission import validate

TEAM, USE_CASE = "M1887", "H1"
# Generated, local or secret content that must never be shipped.
FORBIDDEN = re.compile(
    r"(^|/)(node_modules|\.venv|__pycache__|\.pytest_cache|\.ruff_cache|\.ipynb_checkpoints|dist|build"
    r"|\.vscode|\.git|\.opd|saved_models|test-results|playwright-report)/"
    r"|(^|/)\.env$|\.(joblib|sqlite3?|db|log|pem|key|pfx|zip|tsbuildinfo)$"
)


def git(*args, cwd):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--remote", action="store_true", help="clone origin/main instead of the local repository")
    parser.add_argument("--branch", default="main")
    args = parser.parse_args()

    validate()
    project = SUB.parent.parent
    members = [".gitignore", "README.md", "submission", "FULL_CODE"]
    if (project / "LICENSE").is_file():
        members.append("LICENSE")
    if git("status", "--porcelain", "--", *members, cwd=project):
        raise SystemExit("Commit the intended tracked changes before packaging the fresh clone.")
    local_head = git("rev-parse", "HEAD", cwd=project)
    source = git("remote", "get-url", "origin", cwd=project) if args.remote else str(project)

    target = project / f"{TEAM}_{USE_CASE}.zip"
    temporary = target.with_suffix(".zip.tmp")
    with TemporaryDirectory() as directory:
        clone = ["git", "clone", "--quiet", "--branch", args.branch, source, directory]
        if not args.remote:
            clone[2:2] = ["--local", "--no-hardlinks"]
            clone.remove("--branch")
            clone.remove(args.branch)
        subprocess.run(clone, check=True)
        commit = git("rev-parse", "HEAD", cwd=directory)
        if commit != local_head:
            raise SystemExit(
                f"The fresh clone is at {commit[:12]} but the local HEAD is {local_head[:12]}. Push or pull first."
            )
        subprocess.run(
            ["git", "archive", "--format=zip", "--output", str(temporary), "HEAD", "--", *members],
            cwd=directory,
            check=True,
        )

    with ZipFile(temporary) as archive:
        names = archive.namelist()
        allowed = {"README.md", ".gitignore", "LICENSE", "submission", "FULL_CODE"}
        if {n.split("/")[0] for n in names} - allowed or "FULL_CODE/setup.bat" not in names:
            raise ValueError("Unexpected project layout in committed tree")
        shipped = [n for n in names if FORBIDDEN.search(n)]
        if shipped:
            raise ValueError(f"Generated or secret files would be shipped: {shipped[:5]}")
        if (
            archive.read("submission/H1_predictions.csv").splitlines()
            != SUB.read_bytes().splitlines()
        ):
            raise ValueError("Committed predictions differ from validated predictions")
        if archive.testzip() is not None:
            raise ValueError("Archive integrity check failed")
        files = sum(1 for n in names if not n.endswith("/"))
    temporary.replace(target)
    print(f"{target}\ncommit {commit}\nsource {'origin/' + args.branch if args.remote else 'local clone'}"
          f"\n{files} files, {target.stat().st_size / 1_048_576:.1f} MiB, integrity OK")


if __name__ == "__main__":
    main()
