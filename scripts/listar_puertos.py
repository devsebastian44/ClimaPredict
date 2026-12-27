"""Lista puertos seriales disponibles y resalta candidatos Arduino/CH340 (docs/05)."""

from __future__ import annotations

import sys

try:
    from serial.tools import list_ports
except ImportError:
    print("PySerial no está instalado. Ejecute: pip install -r requirements.txt", file=sys.stderr)
    sys.exit(1)

VIDS_COMPATIBLES = {0x2341: "Arduino", 0x2A03: "Arduino.org", 0x1A86: "CH340"}


def main() -> int:
    puertos = list(list_ports.comports())
    if not puertos:
        print("No se detectaron puertos seriales conectados.")
        return 0

    print("Puertos seriales detectados:\n")
    for p in puertos:
        vid_txt = hex(p.vid) if p.vid is not None else "N/A"
        pid_txt = hex(p.pid) if p.pid is not None else "N/A"
        etiqueta = f"  [COMPATIBLE: {VIDS_COMPATIBLES[p.vid]}]" if p.vid in VIDS_COMPATIBLES else ""
        print(f"- {p.device}: {p.description} (VID={vid_txt}, PID={pid_txt}){etiqueta}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
