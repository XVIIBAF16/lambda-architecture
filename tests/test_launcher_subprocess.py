"""Comprueba el arranque de subprocesos de main_launcher.py sin abrir la GUI.

Se ejecuta desde la raíz del repositorio:
    venv/bin/python -m unittest tests.test_launcher_subprocess -v

Si el intérprete no tiene Tk (p. ej. Python de Homebrew sin python-tk),
se registra un tkinter sustituto solo para poder importar el módulo; la
ventana nunca se crea. Esta prueba NO demuestra que la GUI abra.
"""
import os
import queue
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

try:
    import tkinter  # noqa: F401
except ImportError:
    fake_tk = types.ModuleType("tkinter")
    for name in ("scrolledtext", "messagebox", "font"):
        setattr(fake_tk, name, types.ModuleType(f"tkinter.{name}"))
        sys.modules[f"tkinter.{name}"] = getattr(fake_tk, name)
    sys.modules["tkinter"] = fake_tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import main_launcher  # noqa: E402


def launcher_without_gui(script_path):
    """Instancia LambdaCommandCenter sin __init__ (sin ventana) con un módulo de prueba."""
    app = object.__new__(main_launcher.LambdaCommandCenter)
    app.msg_queue = queue.Queue()
    app.processes = {}
    app.infra_status = {"Kafka (9092)": True, "MLflow (5001)": True}
    app.modules = {"PRUEBA": {"name": "Script de prueba", "path": script_path}}
    app.led_changes = []
    app.set_led = lambda key, is_on: app.led_changes.append(is_on)
    return app


def drain(app):
    messages = []
    while not app.msg_queue.empty():
        messages.append(app.msg_queue.get()[1])
    return messages


class StartProcTest(unittest.TestCase):
    def test_start_proc_lanza_y_captura_salida(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = os.path.join(tmp, "imprime_ok.py")
            with open(script, "w", encoding="utf-8") as f:
                f.write("print('ok')\n")

            app = launcher_without_gui(script)
            app.start_proc("PRUEBA")

            deadline = time.time() + 10
            while "PRUEBA" in app.processes and time.time() < deadline:
                time.sleep(0.05)
            time.sleep(0.2)  # deja terminar los hilos lectores de stdout/stderr
            messages = drain(app)

        print("\n  mensajes del launcher:", messages)
        self.assertFalse([m for m in messages if m.startswith("❌")], messages)
        self.assertIn("▶ INICIANDO: Script de prueba", messages)
        self.assertIn("ok", messages)
        self.assertEqual(app.led_changes, [True, False])


class PopenKwargsTest(unittest.TestCase):
    def test_sin_startupinfo_fuera_de_windows(self):
        with mock.patch.object(main_launcher.os, "name", "posix"):
            self.assertEqual(main_launcher.popen_platform_kwargs(), {})

    def test_conserva_startupinfo_en_windows(self):
        # Doble de prueba: en macOS no existen STARTUPINFO ni STARTF_USESHOWWINDOW.
        class FakeStartupInfo:
            dwFlags = 0

        with mock.patch.object(main_launcher.os, "name", "nt"), \
             mock.patch.object(subprocess, "STARTUPINFO", FakeStartupInfo, create=True), \
             mock.patch.object(subprocess, "STARTF_USESHOWWINDOW", 1, create=True):
            kwargs = main_launcher.popen_platform_kwargs()

        self.assertIsInstance(kwargs["startupinfo"], FakeStartupInfo)
        self.assertEqual(kwargs["startupinfo"].dwFlags & 1, 1)


if __name__ == "__main__":
    unittest.main()
