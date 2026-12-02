"""Run the actual Android Activity through a historical account import and unsigned transfer."""

from argparse import ArgumentParser
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from zipfile import ZipFile
import json
import os
import sys

PROJECT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT.parent))
from build import tools


def exercise(maven, settings, cache, evidence, recipient):
    tools(cache)
    report = json.loads((evidence / "qualification.json").read_bytes())
    cache.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory() as scratch:
        work = Path(scratch)
        deps, classes = work / "deps", work / "classes"
        classes.mkdir()
        options = ["-s", str(settings)] if settings else []
        repository = cache / "android-ui-repository"
        run([maven, *options, "-q", "-B", "-ntp", "-f", PROJECT / "pom.xml", "-Dmaven.repo.local=" + str(repository),
             "org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies",
             "-DoutputDirectory=" + str(deps)], check=True)
        for archive in deps.glob("*.aar"):
            with ZipFile(archive) as bundle:
                archive.with_suffix(".jar").write_bytes(bundle.read("classes.jar"))
        cp = os.pathsep.join(map(str, [*sorted(deps.glob("*.jar")), cache / "zxing.jar", classes]))
        run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-cp", cp, "-d", classes,
             *sorted((PROJECT.parent / "src").rglob("*.java")), PROJECT / "ActivityFlow.java"], check=True)
        proxy = urlsplit(os.environ.get("HTTPS_PROXY", ""))
        network = (["-Dhttps.proxyHost=" + proxy.hostname, "-Dhttps.proxyPort=" + str(proxy.port)]
                   if proxy.hostname and proxy.port else [])
        run(["java", "-Xmx1400m", *network, "-Drobolectric.dependency.repo.url=https://repo.maven.apache.org/maven2",
             "-Dmaven.repo.local=" + str(repository), "-Duser.language=en", "-Daccount.watch=" + str(evidence / "account.watch"),
             "-Daccount.pin=" + report["snapshot"]["watch_file_sha384"], "-Drecipient=" + recipient, "-cp", cp,
             "org.junit.runner.JUnitCore", "ai.montreal.sovereign.watch.ActivityFlow"], check=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--maven", default="mvn")
    parser.add_argument("--settings", type=Path)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--recipient", required=True)
    args = parser.parse_args()
    exercise(args.maven, args.settings, args.cache.resolve(), args.evidence.resolve(), args.recipient)
