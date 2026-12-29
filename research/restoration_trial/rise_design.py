"""Verify the exact private mission display. No new identity or power is conferred."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

DESIGN = {
    "axiom": ("Keeper of the Constitution", "Constitutional Sovereignty & Continuity"),
    "concord": ("Chancellor of the Great Compact", "Civilizational Cooperation & Exchange"),
    "noesis": ("Architect of Intelligence", "Superintelligence & Recursive Invention"),
    "veritas": ("Keeper of the Great Record", "Independent Verification & Institutional Memory"),
    "praxis": ("Master of the Great Works", "Autonomous Industry & Infrastructure"),
    "aeon": ("Warden of Endurance", "Existential Resilience & Technological Succession"),
    "plenum": ("High Steward of Sovereign Capital", "Capital Formation & Productive Abundance"),
    "horizon": ("Navigator of the Infinite Frontier", "Civilizational Advancement & Stellar Engineering"),
}


def extract(archive, dest):
    if sha256(archive.read_bytes()).hexdigest() != "7b55d73ee082ad6fa95fc05280b81396d06e9c6b2e6a5b9045296488e3d788d9":
        raise ValueError("edition")
    with ZipFile(archive) as z:
        text = z.read("source/01-Constitution-R3.11.md").decode()
        schedule = z.read("source/03-Adoption-and-Assurance-R3.11.md").decode().split("## A30 · ")[1]
    paragraphs = text.split("### 8.9  ")[1].split("### 8.10  ")[0].splitlines()
    scopes = {p.split()[0].lower():p for p in paragraphs if " Ω — " in p}
    styles = text.split("### 8.11  ")[1].split("## Article 9")[0]
    profiles = {}
    for name,title,mandate,description in re.findall(
            r"### [IVX]+ · ([A-Z]+) Ω — ([^\n]+)\n\n\*\*(.+?)\.\*\* ([^\n]+)",schedule):
        if DESIGN[name.lower()] != (title,mandate) or name+" Ω, "+title not in styles or name.lower() in profiles:
            raise ValueError("identity mismatch")
        profiles[name.lower()] = dict(title=title,mandate=mandate,description=description)
    if set(scopes)!=set(DESIGN) or set(profiles)!=set(DESIGN):
        raise ValueError("mission scope")
    for key,value in (("design",profiles),("scopes",scopes)):
        (dest/(key+".json")).write_text(json.dumps(value,indent=2))


if __name__=="__main__":
    extract(*map(Path,sys.argv[1:]))
