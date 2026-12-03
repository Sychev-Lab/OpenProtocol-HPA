# OPH · regenera oph_assets.h antes de cada build de PlatformIO.
# platformio.ini:
#   extra_scripts = pre:tools/oph_prebuild.py
#   custom_oph_device = ../OpenProtocol-HPA/devices/hatBlat     ; carpeta del equipo en el repo OPH
#   custom_oph_tools  = ../OpenProtocol-HPA/tools               ; opcional
import os
import subprocess
import sys

Import("env")  # noqa: F821  (lo inyecta PlatformIO)

project = env["PROJECT_DIR"]  # noqa: F821
device = env.GetProjectOption("custom_oph_device", "")  # noqa: F821
tools = env.GetProjectOption("custom_oph_tools", os.path.join(os.path.dirname(device), "..", "tools"))  # noqa: F821
if device:
    device = os.path.normpath(os.path.join(project, device))
    out = os.path.join(env.subst("$PROJECT_SRC_DIR"), "oph_assets.h")  # noqa: F821
    tool = os.path.normpath(os.path.join(project, tools, "embed_header.py"))
    r = subprocess.run([sys.executable, tool, device, "-o", out])
    if r.returncode:
        print("OPH: no se pudo generar oph_assets.h")
        env.Exit(1)  # noqa: F821
