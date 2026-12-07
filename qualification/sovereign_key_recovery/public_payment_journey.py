"""Retain only the public input to keyless replay around the installed TEST journey."""
import sys
from pathlib import Path
from shutil import copyfile

from qualification.sovereign_key_recovery import journey


def main():
    target = Path(sys.argv[1]).resolve()
    target.mkdir(parents=True, exist_ok=False)
    original = journey._exercise

    def retain(root, fixture, *args):
        result = original(root, fixture, *args)
        copyfile(root / "public-genesis.json", target / "genesis.json")
        seals = target / "seals"
        seals.mkdir()
        for height in range(1, result["height"] + 1):
            name = f"{height:08d}.json"
            copyfile(fixture.seals / name, seals / name)
        return result

    journey._exercise = retain
    journey.main(sys.argv[2:])


if __name__ == "__main__":
    main()
