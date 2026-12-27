"""Bilingual installer for an independently authenticated, offline RC7 TEST kit."""
import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PAIR = "SOVEREIGN-TEST-RC7-Pair"
EXPECTED = "05a924fed37b51558a2788dd591d5a0d471d7cffab11c33dac78539da563dfaf"
WHEEL = "cryptogenesis_omega_constitutional_test-8.8.8rc7-py3-none-any.whl"
WHEEL_SHA = "7e0c2d9f436876d6e5035138d6d1923edeaf324caf235c09a81cf601cca0643b"
SOURCE = "629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136"


def need(ok, en, fr):
    if not ok:
        raise ValueError(en + " / " + fr)


def read_pair():
    path = HERE / (PAIR + ".zip")
    need(path.is_file() and not path.is_symlink() and path.stat().st_size == 23587926,
         "Missing or incomplete paired archive", "Archive absente ou incomplète")
    data = path.read_bytes()
    need(sha256(data).hexdigest() == EXPECTED, "Wrong archive", "Empreinte incorrecte")
    return data


def run(dest, data, wallet_only, say):
    windows = sys.platform == "win32"
    linux = sys.platform == "linux"
    arch = platform.machine().lower()
    known = {"win32": {"amd64"}, "darwin": {"arm64", "x86_64"}, "linux": {"x86_64"}}
    need(arch in known.get(sys.platform, set()) and sys.implementation.name == "cpython" and
         sys.version_info[:2] == ((3, 12) if linux else (3, 14)),
         "Use CPython 3.12 on Linux x64 or 3.14 on Windows x64 and macOS",
         "Utilisez CPython 3.12 sous Linux x64 ou 3.14 sous Windows x64 et macOS")
    need(windows or os.geteuid() != 0, "Use a regular account", "Utilisez un compte ordinaire")
    need(dest.is_absolute() and dest.parent.is_dir() and not os.path.lexists(dest)
         and dest.name not in ("", ".", "..") and os.pathsep not in str(dest),
         "Choose a new absolute path", "Choisissez un nouveau chemin absolu")
    dest = dest.parent.resolve(strict=True) / dest.name
    need(not dest.is_relative_to(HERE) and not any((p / "cryptogenesis/wallet_app.py").is_file()
         for p in dest.parents), "Install outside the kit and Git", "Installez hors de la trousse et de Git")
    say("Installing into " + str(dest), "Installation dans " + str(dest))
    with TemporaryDirectory() as temp:
        with ZipFile(io.BytesIO(data)) as archive:
            archive.extractall(temp)
        kit = Path(temp).resolve() / PAIR
        # Never modify an existing environment or transfer a user's wallet.
        if linux and not wallet_only:
            subprocess.run([sys.executable, "-IB", kit / "install.py", dest], cwd=kit, check=True)
            record = json.loads((dest / "installation.json").read_bytes())
            need(record["software"] == SOURCE and record["archived_height"] == 6 and not record["live"]
                 and not (dest / "INCOMPLETE").exists(), "Incomplete replay", "Relecture incomplète")
        else:
            dest.mkdir(mode=0o700)
            pending = dest / "INCOMPLETE"
            pending.write_text("HOLD\n", encoding="ascii")
            wallet = dest / "wallet"
            py = wallet / ("Scripts/python.exe" if windows else "bin/python")
            wheel = kit / WHEEL
            env = dict(os.environ, PIP_NO_INDEX="1", PIP_CONFIG_FILE=os.devnull,
                       PIP_DISABLE_PIP_VERSION_CHECK="1")
            subprocess.run([sys.executable, "-I", "-m", "venv", wallet], env=env, cwd=dest, check=True)
            subprocess.run([py, "-I", "-m", "pip", "--isolated", "install", "--disable-pip-version-check",
                            "--no-index", "--no-deps", "--no-compile", wheel], env=env, cwd=dest, check=True)
            info = json.loads(subprocess.check_output([py, "-IB", kit / "check_desktop.py", wheel],
                                                      env=env, cwd=dest, timeout=180))
            need(info["version"] == "8.8.8rc7" and info["wheel_sha256"] == WHEEL_SHA and
                 info["platform"] == sys.platform and info["machine"].lower() == arch and
                 info["verified_members"] == 995 and info["record_rows"] == 996 and
                 info["local_submissions"] == 1 and info["held"] == 5 and info["cold_restart"] and
                 info["stale_timestamp_refused"] and info["authority"] == "NONE" and
                 info["live"] is False and info["finality"] is False,
                 "Wallet check failed", "Échec du contrôle du portefeuille")
            record = dict(software=SOURCE, live=False, authority="NONE", wallet=info)
            with (dest / "installation.json").open("x", encoding="utf-8") as stream:
                json.dump(record, stream, sort_keys=True, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            pending.unlink()
    say("Installed. Recovery check passed. No service started.",
        "Installation terminée. Reprise vérifiée. Aucun service démarré.")
    say("Keep your private TEST profile and every pending receipt. Do not resend.",
        "Gardez votre profil TEST privé et chaque reçu en attente. Ne renvoyez rien.")


def main():
    parser = argparse.ArgumentParser(description="RC7 TEST · Offline only / Hors ligne seulement")
    parser.add_argument("--fr", action="store_true", help="Français")
    parser.add_argument("--wallet-only", action="store_true", help="Wallet only / Portefeuille seul")
    parser.add_argument("destination", nargs="?", type=Path, help="New absolute folder / Nouveau dossier absolu")
    args = parser.parse_args()

    def say(en, fr):
        print(fr if args.fr else en, flush=True)

    try:
        need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,
             "Use Python -IB", "Utilisez Python -IB")
        os.umask(0o077)
        data = read_pair()
        say("Verified the paired archive. TEST only.", "Archive vérifiée. Essai seulement.")
        if args.destination:
            run(args.destination, data, args.wallet_only, say)
        else:
            say("To install, add a new absolute path.", "Pour installer, ajoutez un nouveau chemin absolu.")
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        say("STOP. Keep any incomplete folder. ", "ARRÊT. Conservez tout dossier incomplet. ")
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
