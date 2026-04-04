"""
lib_python.py — Gestione dipendenze Python per Blender PnP.

Compatibilità testata:
  • Blender 3.x  (Python 3.10, pip tramite ensurepip)
  • Blender 4.0–4.1 (Python 3.11, pip incluso)
  • Blender 4.2+  (Python 3.11+, extension system — addon legacy, pip ancora valido)
  • Windows / macOS / Linux

Strategia di installazione:
  1. Assicurarsi che pip sia disponibile (ensurepip, opzionale)
  2. Chiamare [sys.executable, "-m", "pip", "install"] senza PYTHONNOUSERSITE
     così pip può ricorrere al --user directory se site-packages è read-only
     (tipico su Linux con Blender da package manager)
  3. Raccogliere stdout+stderr e riportarli al chiamante per un feedback pulito
"""

import os
import sys
import subprocess

# Pacchetti richiesti dall'addon
REQUIRED_PACKAGES = [
    "opencv-python",  # cv2 — PnP e proiezione
    "scipy",          # scipy.optimize.least_squares — Bundle Adjustment
]


# ── Cache ─────────────────────────────────────────────────────────────────────

_deps_available: bool | None = None
_scipy_available: bool | None = None


def _reset_cache():
    global _deps_available, _scipy_available
    _deps_available = None
    _scipy_available = None


def is_opencv_installed() -> bool:
    """
    Controlla se le dipendenze principali sono disponibili.
    Il risultato è cachato per evitare import ripetuti ad ogni ridisegno.
    Usa is_opencv_installed() come nome pubblico per retrocompatibilità.
    """
    global _deps_available
    if _deps_available is None:
        try:
            import cv2    # noqa: F401
            import numpy  # noqa: F401
            _deps_available = True
        except ImportError:
            _deps_available = False
    return _deps_available


def is_scipy_installed() -> bool:
    """Controlla se scipy è disponibile. Il risultato è cachato."""
    global _scipy_available
    if _scipy_available is None:
        try:
            import scipy  # noqa: F401
            _scipy_available = True
        except ImportError:
            _scipy_available = False
    return _scipy_available


# ── pip helper ────────────────────────────────────────────────────────────────

def _ensure_pip() -> tuple[bool, str]:
    """
    Assicura che pip sia disponibile nel Python di Blender.
    Su Blender 4.x pip è già incluso; su versioni precedenti serve ensurepip.
    Ritorna (successo, messaggio).
    """
    try:
        import importlib
        if importlib.util.find_spec("pip") is not None:
            return True, "pip già disponibile"
    except Exception:
        pass

    try:
        import ensurepip
        ensurepip.bootstrap(upgrade=True)
        return True, "pip installato tramite ensurepip"
    except Exception as e:
        return False, f"Impossibile avviare pip: {e}"


def _run_pip(*args: str) -> tuple[bool, str]:
    """
    Esegue [sys.executable, "-m", "pip", *args] e ritorna (successo, output).

    Non imposta PYTHONNOUSERSITE così pip può usare --user se il
    site-packages di Blender è read-only (comune su Linux).
    """
    cmd = [sys.executable, "-m", "pip", *args]
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,   # unifica stdout e stderr
        text=True,
    )
    return result.returncode == 0, result.stdout


# ── API pubblica ──────────────────────────────────────────────────────────────

def install_opencv() -> tuple[bool, str]:
    """
    Installa opencv-python e scipy nel Python di Blender.
    Ritorna (successo, log) — il log contiene stdout/stderr di pip.

    Dopo un'installazione riuscita, resetta la cache di is_opencv_installed()
    così il chiamante può rilevare immediatamente il cambio di stato.
    """
    pip_ok, pip_msg = _ensure_pip()
    if not pip_ok:
        return False, pip_msg

    ok, log = _run_pip(
        "install",
        "--upgrade",
        "--no-warn-script-location",
        *REQUIRED_PACKAGES,
    )

    if ok:
        _reset_cache()

    return ok, log


def uninstall_opencv() -> tuple[bool, str]:
    """
    Rimuove i pacchetti installati dall'addon.
    Ritorna (successo, log).
    """
    ok, log = _run_pip(
        "uninstall", "-y",
        *REQUIRED_PACKAGES,
    )

    if ok:
        _reset_cache()

    return ok, log
