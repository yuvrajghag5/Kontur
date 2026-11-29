"""Set up and start Kontur with one command, whatever Python 3 version you have:

    python run.py              (Windows; `py run.py` works too)
    python3 run.py             (macOS or Linux; not tested)

Kontur's packages are pinned for Python 3.11, so it always runs in its own
Python 3.11 environment, .venv311. The Python that starts this file (3.8 or
newer) only runs the setup. The first run:

1. finds Python 3.11 on the computer. If there is none, it downloads a private
   copy into .setup/ with uv (https://docs.astral.sh/uv/). The computer's own
   Python versions are not changed;
2. creates the environment .venv311 with it;
3. installs requirements.txt inside that environment;
4. starts Kontur inside it.

Later runs only do step 4, unless requirements.txt has changed. If a run is
interrupted, run the same command again. There is no need to activate the
environment: its own Python is used directly, which does the same job.

It only works inside the complete Kontur folder and never downloads Kontur
itself: on its own, for example in an empty folder, it stops before it creates
or downloads anything.

Extra options go to the server, e.g. `python run.py --port 8001`. Git is needed,
because one package (CLIP, which YOLOE uses) is installed from GitHub. To ignore any installed Python
3.11 and download the private copy, set KONTUR_DOWNLOAD_PYTHON=1 (for testing).
This file uses only Python's own library: it runs before anything is installed.
"""

import hashlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

WINDOWS = sys.platform == "win32"
ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv311"
REQUIREMENTS = ROOT / "requirements.txt"
# Holds the fingerprint of the requirements.txt that was installed. It is written
# only after a complete install, so an interrupted one is never taken as done,
# and an updated requirements.txt is installed on the next start.
DONE = ENV / "kontur-installed.txt"

SETUP = ROOT / ".setup"                 # used only if Python 3.11 has to be downloaded
UV_ENV = SETUP / "uv"                   # uv, in a small environment of its own
UV_VERSION = "0.13.7"                   # fixed, so a new release cannot change the setup

# Prints "3 11 64" for a 64-bit Python 3.11 (PyTorch has no 32-bit version).
WHICH = "import sys, struct; print(sys.version_info[0], sys.version_info[1], struct.calcsize('P') * 8)"
WANTED = ["3", "11", "64"]


def stop(message):
    sys.exit("\n  Kontur could not start.\n  " + message.replace("\n", "\n  ") + "\n")


def say(message):
    print("  " + message, flush=True)


def python_in(folder):
    return folder / ("Scripts/python.exe" if WINDOWS else "bin/python")


def check_project():
    """Stop before creating or downloading anything if this is not the whole project."""
    missing = [name for name in ("requirements.txt", "app/server.py", "app/static/index.html")
               if not (ROOT / name).is_file()]
    if missing:
        stop("run.py only works inside the complete Kontur folder, but this is missing here:\n"
             "{}\n\n(Folder: {})\n\n"
             "Get the whole Kontur repository, then run run.py inside its folder.\n"
             "Nothing was created or downloaded.".format(", ".join(missing), ROOT))


def clean_settings():
    """The environment variables for every command this file runs, without those
    that could mix in another Python's files, or make a launcher install one."""
    env = dict(os.environ)
    for name in ("PYTHONHOME", "PYTHONPATH", "__PYVENV_LAUNCHER__", "PYLAUNCHER_ALLOW_INSTALL"):
        env.pop(name, None)
    env["PYTHON_MANAGER_AUTOMATIC_INSTALL"] = "false"
    return env


def run(command, **more):
    """Run a command in the project folder and show its output. Returns its exit
    code, or None if it could not be started."""
    try:
        return subprocess.call([str(c) for c in command], cwd=str(ROOT), env=dict(clean_settings(), **more))
    except OSError:
        return None


def is_python311(command, also=""):
    """Does this command start a working 64-bit Python 3.11 (that can import `also`)?"""
    try:
        r = subprocess.run([str(c) for c in command] + ["-c", also + WHICH], env=clean_settings(),
                           cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0 and r.stdout.decode("utf-8", "replace").split() == WANTED


# ---------------------------------------------------------------- 1 and 2: Python 3.11 and its environment


def find_python311():
    """The command for a Python 3.11 that can create environments, or None."""
    if os.environ.get("KONTUR_DOWNLOAD_PYTHON") == "1":
        return None
    for command in ([sys.executable], ["py", "-3.11"], ["python3.11"]):
        if command[0] and is_python311(command, also="import venv, ensurepip; "):
            return command
    return None


def get_uv():
    """uv, installed in its own small environment with the Python running this file."""
    uv = UV_ENV / ("Scripts/uv.exe" if WINDOWS else "bin/uv")
    if run([uv, "--version"]) == 0:
        return uv
    say("Getting uv {}, which downloads Python 3.11 ...".format(UV_VERSION))
    if (run([sys.executable, "-m", "venv", "--clear", UV_ENV]) != 0
            or run([python_in(UV_ENV), "-m", "pip", "install", "--disable-pip-version-check",
                    "uv==" + UV_VERSION]) != 0
            or run([uv, "--version"]) != 0):
        stop("Python 3.11 is not installed, and uv, which downloads it, could not be set up\n"
             "(see the error above). Check your internet connection and run the same command\n"
             "again, or install Python 3.11 (64-bit) from https://www.python.org/downloads/.")
    return uv


def move_aside():
    """Keep an environment that cannot be used under another name. Nothing is deleted."""
    backup = ENV.with_name("{}-old-{}".format(ENV.name, time.strftime("%Y%m%d-%H%M%S")))
    say("{} does not work with 64-bit Python 3.11. Keeping it as {} and making a new one.".format(
        ENV.name, backup.name))
    try:
        ENV.rename(backup)
    except OSError as e:
        stop("The folder {} could not be renamed:\n{}\n\n"
             "Close Kontur and any program using that folder (for example VS Code), then\n"
             "run the same command again.".format(ENV, e))


def create_environment():
    python = find_python311()
    if python:
        say("Creating the Python 3.11 environment ({}) ...".format(ENV.name))
        code = run(python + ["-m", "venv", ENV])
    else:
        say("No usable Python 3.11 was found, so Kontur gets its own copy.")
        uv = get_uv()
        say("Downloading Python 3.11 and creating the environment ({}) ...".format(ENV.name))
        # "only-managed" = uv's own download, never a Python from the computer. It
        # stays in .setup/, and the Windows registry and PATH are not changed.
        # --seed adds pip, which installs the packages below.
        code = run([uv, "--no-config", "--no-cache", "venv", "--seed", "--python", "3.11", ENV],
                   UV_PYTHON_PREFERENCE="only-managed", UV_PYTHON_DOWNLOADS="automatic",
                   UV_PYTHON_INSTALL_DIR=str(SETUP / "python"),
                   UV_PYTHON_INSTALL_REGISTRY="0", UV_PYTHON_INSTALL_BIN="0")
    if code != 0 or not is_python311([python_in(ENV)]):
        stop("The Python 3.11 environment could not be created (see any error above).\n"
             "Check your internet connection and run the same command again. If it still\n"
             "fails, install Python 3.11 (64-bit) from https://www.python.org/downloads/.")


# ---------------------------------------------------------------- 3: the packages


def fingerprint():
    # line endings are ignored: Git may change them, the packages stay the same
    return hashlib.sha256(REQUIREMENTS.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def install_packages(wanted):
    if shutil.which("git") is None:
        stop("Git is needed to install one of the packages.\n"
             "Install it from https://git-scm.com/downloads, open a new terminal, then run\n"
             "the same command again.")
    say("Installing the packages in {}. This can take several minutes.".format(ENV.name))
    say('("Cloning ... ultralytics/CLIP" is one of these packages, which YOLOE uses.)\n')
    if run([python_in(ENV), "-m", "pip", "install", "--disable-pip-version-check", "-r", REQUIREMENTS]) != 0:
        stop("The packages could not be installed (see the error above).\n"
             "Check your internet connection, then run the same command again.")
    DONE.write_text(wanted, encoding="utf-8")


# ---------------------------------------------------------------- 4: Kontur


def start_server(options):
    print("\n  Starting Kontur. The first start also downloads the AI models (about 675 MB).\n"
          "  Press Ctrl+C to stop.", flush=True)
    server = subprocess.Popen([str(python_in(ENV)), "-m", "app.server"] + options,
                              cwd=str(ROOT), env=clean_settings())
    while True:
        try:
            return server.wait()
        except KeyboardInterrupt:
            # Ctrl+C reaches the server too, and it closes by itself. Keep waiting:
            # subprocess.call() would kill it after 0.25 s, perhaps during a save.
            pass


def main():
    if sys.version_info < (3, 8):
        stop("This is Python {}.{}. The setup needs Python 3.8 or newer (any version):\n"
             "https://www.python.org/downloads/".format(*sys.version_info[:2]))
    check_project()
    if not is_python311([python_in(ENV)]):
        if ENV.exists():
            move_aside()
        create_environment()
    wanted = fingerprint()
    if not DONE.exists() or DONE.read_text(encoding="utf-8").strip() != wanted:
        install_packages(wanted)
    return start_server(sys.argv[1:])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n  Stopped.")
