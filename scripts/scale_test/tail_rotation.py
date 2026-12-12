"""Extra order rotations only. Requires both private TEST installations and unchanged private source."""
from hashlib import file_digest
from pathlib import Path
import sys

ORDERS = {"busy2": "BDA", "skew2": "BAD", "busy3": "DAB", "skew3": "ADB"}
PINS = {
    "tail_series.py": "564a94f021002585024176e356fd6c0edffc7c8d53c3c2d8c8e8c5d8179187dd",
    "tail_clocks.py": "75f34cacfa1c26765741d37856da8d8e4a0d7a6de82354356e4730c570f8b7d6",
    "admission_run.py": "545e40fd3f4d51c6149e15fef5b368d188bb002040e135b40c10288079c3b36d",
}


def rotate(driver, output, previous, candidate, python):
    root = Path(driver).resolve()
    for file, pin in PINS.items():
        with (root / file).open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != pin:
                raise ValueError("driver mismatch")
    sys.path.insert(0, str(root))
    import tail_series
    for name, order in ORDERS.items():
        profile = name[:-1]
        tail_series.ORDER = {profile: order}
        base = Path(output)
        trial = base / name
        tail_series.series(trial, previous, candidate, python)
        for key in order:
            target = base / (name + "-" + key)
            if target.exists():
                raise FileExistsError(target)
            (trial / (profile + "-" + key)).rename(target)
        trial.rmdir()


if __name__ == "__main__":
    rotate(*sys.argv[1:])
