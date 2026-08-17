"""Update every intelligence feed collector in sequence."""
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

COLLECTORS = [
    "rss_collector.py",
    "cisa_collector.py",
    "cve_collector.py",
]


def run_all():
    """Run each collector as a subprocess, reporting failures."""
    failed = []
    for script in COLLECTORS:
        path = ROOT_DIR / "collectors" / script
        print(f"\n=== Running {script} ===")
        result = subprocess.run(
            [sys.executable, str(path)],
            capture_output=True,
            text=True,
        )
        print(result.stdout.strip())
        if result.returncode != 0:
            failed.append(script)
            print(result.stderr.strip())

    if failed:
        print(f"\nIntelligence update finished with failures: {', '.join(failed)}")
    else:
        print("\nAll Intelligence Sources Updated")


if __name__ == "__main__":
    run_all()
