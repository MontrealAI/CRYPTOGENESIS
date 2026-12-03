"""Build a reproducible unsigned APK from pinned public build tools on Linux x86-64."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import os
import shutil

GOOGLE = "https://dl.google.com/android/maven2"
CENTRAL = "https://repo.maven.apache.org/maven2"
CENTRAL_MIRROR = "https://maven-central.storage-download.googleapis.com/maven2"
ARTIFACTS = {
    "android.jar": (CENTRAL + "/com/google/android/android/4.1.1.4/android-4.1.1.4.jar",
                    "84072541cbb711eff89f7277100ff854929a446dba7ceb1b195c340e0b4fd3cb"),
    "r8.jar": (GOOGLE + "/com/android/tools/r8/8.3.37/r8-8.3.37.jar",
               "59753e70a74f918389cc87f1b7d66b5c0862932559167425708ded159e3de439"),
    "aapt2.jar": (GOOGLE + "/com/android/tools/build/aapt2/8.6.1-11315950/aapt2-8.6.1-11315950-linux.jar",
                  "955f14e61cac2e1d70a4703b1aa539ca4f348469ac64a155dcce47bda3de52c8"),
    "apksig.jar": (GOOGLE + "/com/android/tools/build/apksig/8.6.1/apksig-8.6.1.jar",
                   "c070ed1394629d74641aa0906f60b2ffa1ee77e6366a1f93437f59717b1aeb89"),
    "zxing.jar": (CENTRAL + "/com/google/zxing/core/3.5.3/core-3.5.3.jar",
                  "8d8064c1636fdaef7189dd9055c7d59950a8940a12f2293956446ec3c109fd82")
}


def fetch_tool(file, url, expected):
    if url.startswith(CENTRAL + "/"):
        suffix = url[len(CENTRAL):]
        urls = (url, CENTRAL_MIRROR + suffix, "https://repo1.maven.org/maven2" + suffix)
    else:
        urls = (url, url, url)
    for attempt, candidate in enumerate(urls):
        with NamedTemporaryFile(dir=file.parent, delete=False) as temp:
            path = Path(temp.name)
        try:
            with urlopen(candidate, timeout=60) as response, path.open("wb") as stream:
                shutil.copyfileobj(response, stream)
            if sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError("download digest differs for " + file.name)
            os.replace(path, file)
            return
        except (HTTPError, URLError, TimeoutError) as exc:
            if isinstance(exc, HTTPError) and exc.code not in (408, 429, 500, 502, 503, 504):
                raise
            if attempt == len(urls) - 1:
                raise
            print(f"Transient {file.name} download failure ({exc}); retrying pinned bytes.", flush=True)
            sleep(2 ** attempt)
        finally:
            path.unlink(missing_ok=True)


def tools(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in ARTIFACTS.items():
        file = cache / name
        if not file.exists():
            fetch_tool(file, url, expected)
        if sha256(file.read_bytes()).hexdigest() != expected:
            raise ValueError("cached tool digest differs for " + name)


def build(cache, output):
    if output.exists():
        raise FileExistsError(output)
    project = Path(__file__).resolve().parent
    tools(cache)
    with TemporaryDirectory() as temporary:
        cwd = Path(temporary)
        classes, dex = cwd / "classes", cwd / "dex"
        classes.mkdir()
        dex.mkdir()
        with ZipFile(cache / "aapt2.jar") as source:
            aapt = Path(source.extract("aapt2", cwd))
        aapt.chmod(0o700)
        raw = cwd / "resource.apk"
        run([aapt, "link", "-I", cache / "android.jar", "--manifest", project / "AndroidManifest.xml",
             "-o", raw], check=True)
        run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-source", "8", "-target", "8", "-encoding", "UTF-8",
             "-g:none", "-cp", os.pathsep.join(str(cache / k) for k in ("android.jar","zxing.jar")), "-d", classes,
             *sorted((project / "src").rglob("*.java"))], check=True)
        run(["java", "-cp", cache / "r8.jar", "com.android.tools.r8.D8", "--release", "--min-api", "26",
             "--lib", cache / "android.jar", "--output", dex, cache / "zxing.jar", *sorted(classes.rglob("*.class"))],
            check=True)
        # AAPT2 stores and aligns resources.arsc for installation on API 30+.
        # Recompressing or moving that entry invalidates an otherwise verifiable APK.
        with ZipFile(raw, "a") as final:
            items = {file.name: file.read_bytes() for file in dex.glob("*.dex")}
            items["assets/licenses/ZXing.txt"] = (b"ZXing Core 3.5.3, The ZXing Authors.\n"
                                                 + (project / "Zxing-LICENSE.txt").read_bytes())
            for name, data in sorted(items.items()):
                entry = ZipInfo(name, (2020, 1, 1, 0, 0, 0))
                final.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
        with raw.open("rb") as built, output.open("xb") as destination:
            shutil.copyfileobj(built, destination)
    print(sha256(output.read_bytes()).hexdigest(), output)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.cache.resolve(), args.output.resolve())
