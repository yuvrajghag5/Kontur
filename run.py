"""Set up and start Kontur with one command, from any folder:

    py -3.11 run.py            (Windows)
    python3.11 run.py          (macOS or Linux; not tested)

The first run creates a private Python environment (.venv311) and installs the
packages. Later runs skip that and only start Kontur. If the first run is
interrupted, run the same command again. Extra options go to the server, e.g.
`py -3.11 run.py --port 8001`.

It needs Python 3.11 (the version every package is pinned for) and Git (one
package is installed from GitHub). This file uses only Python's own library,
because it runs before anything is installed.
"""

import hashlib
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv311"
PYTHON = ENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
REQUIREMENTS = ROOT / "requirements.txt"
# Holds the fingerprint of the requirements.txt that was installed. It is written
# only after a complete install, so an interrupted one is never taken as done,
# and an updated requirements.txt is installed on the next start.
DONE = ENV / "kontur-installed.txt"
COMMAND = "py -3.11 run.py" if sys.platform == "win32" else "python3.11 run.py"


def stop(message):
    sys.exit("\n  Kontur could not start.\n  " + message.replace("\n", "\n  ") + "\n")


def fingerprint():
    # line endings are ignored: Git may change them, the packages stay the same
    return hashlib.sha256(REQUIREMENTS.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def create_environment():
    if sys.version_info[:2] != (3, 11):
        stop("Setting it up needs Python 3.11, but this is Python {}.{}.\n"
             "Install Python 3.11 from https://www.python.org/downloads/ if needed, then run:\n\n"
             "    {}".format(sys.version_info[0], sys.version_info[1], COMMAND))
    print("  Creating the Python environment ({}) ...".format(ENV.name), flush=True)
    try:
        venv.EnvBuilder(with_pip=True).create(str(ENV))
    except Exception as e:
        stop("The Python environment could not be created:\n{}\n\n"
             "Delete the folder {} and try again.".format(e, ENV))


def check_environment():
    """The environment must work and use Python 3.11 (a copied or moved one may not)."""
    try:
        version = subprocess.run([str(PYTHON), "-c", "import sys; print(*sys.version_info[:2])"],
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.split()
    except OSError:
        version = []
    if version != [b"3", b"11"]:
        stop("The Python environment does not work or does not use Python 3.11.\n"
             "Delete the folder {}, then run:\n\n    {}".format(ENV, COMMAND))


def install_packages(wanted):
    if shutil.which("git") is None:
        stop("Git is needed to install one of the packages.\n"
             "Install it from https://git-scm.com/downloads, open a new terminal, then run:\n\n"
             "    " + COMMAND)
    print("  Installing the packages. This can take several minutes ...\n", flush=True)
    code = subprocess.call([str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check",
                            "-r", str(REQUIREMENTS)], cwd=str(ROOT))
    if code != 0:
        stop("The packages could not be installed (see the error above).\n"
             "Check your internet connection, then run the same command again.")
    DONE.write_text(wanted, encoding="utf-8")


def main():
    if not PYTHON.exists():
        create_environment()
    check_environment()
    wanted = fingerprint()
    if not DONE.exists() or DONE.read_text(encoding="utf-8").strip() != wanted:
        install_packages(wanted)
    print("\n  Starting Kontur. The first start also downloads the AI models (about 675 MB).\n"
          "  Press Ctrl+C to stop.", flush=True)
    return start_server(sys.argv[1:])


def start_server(options):
    server = subprocess.Popen([str(PYTHON), "-m", "app.server"] + options, cwd=str(ROOT))
    while True:
        try:
            return server.wait()
        except KeyboardInterrupt:
            # Ctrl+C reaches the server too, and it closes by itself. Keep waiting:
            # subprocess.call() would kill it after 0.25 s, perhaps during a save.
            pass


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n  Stopped.")
