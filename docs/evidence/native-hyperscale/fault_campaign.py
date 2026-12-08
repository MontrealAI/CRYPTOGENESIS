"""Run the existing native failure campaign with coalesced TEST discovery."""

from functools import partial
from pathlib import Path
from sys import argv
from unittest.mock import patch

from cryptogenesis.codec import canonical
from qualification import component_campaign
from qualification.remote_component_consensus import RemoteComponentNetwork


if __name__ == "__main__":
    with patch.object(component_campaign, "RemoteComponentNetwork",
                      partial(RemoteComponentNetwork, coalesced_poll=True)):
        report = component_campaign.run(Path(argv[1]), 7, Path(argv[2]), remote=True)
    print(canonical(report).decode("ascii"))
