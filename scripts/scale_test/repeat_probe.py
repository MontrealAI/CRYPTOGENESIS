"""Exercise keyless observer readback on disposable installed console fixtures."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cryptogenesis import useful_work
from qualification.validation_transcendence import require

sys.path.insert(0,str(Path(__file__).resolve().parent))
import linked_firstuse
import repeat_outcome as check


def automated(wheel, pin):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        measured = linked_firstuse.probe(wheel,pin,False,root)
        op = measured["operator"]
        guides = {event["step"]:event["stdout_sha256"] for event in measured["events"]}
        ready, retired = op["ready"], op["retired"]
        public = root/"evidence"
        validator = check.validator(public, ready["role"],ready["checkpoint"],retired["checkpoint"])
        result = []
        for lang in ("en","fr"):
            public = root/f"work-{lang}"/"public"
            # Local self-check only. Real observers supply an independently retained pin.
            user = check.user(public, useful_work.History(public).pin)
            entry = check.bind(validator,pin,guides[lang+"_operator_guide"],lang)
            result.append(dict(language=lang, user_sha256=check.observation.digest(user),
                               operator=entry, paid=user["paid"], fees=user["fees"]))
        require(all(not row["operator"]["human_acceptance"] for row in result), "unexpected human credit")
        return dict(automated=True, human_participants=0, qualification="HOLD", wheel_sha256=pin,
                    operator_outcome_sha256=sha256(json.dumps(validator,sort_keys=True).encode()).hexdigest(),
                    recorded=len(measured["events"]), results=result)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("wheel",type=Path)
    parser.add_argument("--sha256",required=True)
    args = parser.parse_args()
    print(json.dumps(automated(args.wheel,args.sha256),indent=2))
