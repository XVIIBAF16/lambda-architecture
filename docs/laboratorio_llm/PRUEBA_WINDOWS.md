# Prueba de la mejora en Windows

> Guía para comprobar en un equipo Windows real lo que en el reporte quedó como `NO PROBADO`. Puedes seguirla a mano o dársela a un agente como contexto. No inventes resultados: copia la salida tal como aparezca.

## Contexto

- **Repositorio:** <https://github.com/XVIIBAF16/lambda-architecture>, rama `laboratorio-llm`.
- **Qué cambió:** en `main_launcher.py`, `start_proc` llama a `subprocess.Popen(..., **popen_platform_kwargs())`. La función `popen_platform_kwargs()` devuelve `{"startupinfo": STARTUPINFO con STARTF_USESHOWWINDOW}` si `os.name == "nt"` y `{}` en cualquier otro sistema.
- **Antes del cambio** (commit `39cacad` o anterior), `STARTUPINFO` se creaba siempre. En Windows eso funcionaba; en macOS y Linux fallaba.
- **Qué hay que demostrar en Windows:** que **no hay regresión**. El launcher debe seguir lanzando los módulos igual que antes, sin abrir ventanas de consola extra.
- **Ya comprobado** (no hay que repetirlo): macOS 13.7.8 y Linux Debian 13 en contenedor (`evidencias/02_…` y `03_…`).
- **Ventaja de Windows:** el Python de python.org trae Tk, así que **aquí sí se puede abrir la GUI**.

## 0. Requisitos

- Git para Windows.
- Python 3.12 de <https://www.python.org/downloads/>. Durante la instalación marca *Add python.exe to PATH*; deja marcada la opción *tcl/tk and IDLE*, que viene por defecto.
- No hacen falta Docker, Kafka ni PostgreSQL para estas pruebas.

Todos los comandos son para **PowerShell**.

## 1. Clonar y preparar

```powershell
cd $HOME\Documents
git clone https://github.com/XVIIBAF16/lambda-architecture.git
cd lambda-architecture
git switch laboratorio-llm
git log --oneline -3
mkdir docs\laboratorio_llm\evidencias -Force | Out-Null
$env:PYTHONIOENCODING = "utf-8"
```

- `git log` debe mostrar arriba los commits de la rama, por ejemplo `8d5d33e Indica que el trabajo es individual`.
- `PYTHONIOENCODING` evita errores al imprimir emojis (`▶`, `❌`) cuando la salida se guarda en un archivo.

## 2. Registrar el entorno

```powershell
$EV = "docs\laboratorio_llm\evidencias\04_windows.txt"
"# Prueba en Windows - $(Get-Date -Format 'yyyy-MM-dd HH:mm')" | Out-File $EV -Encoding utf8
"## Commit: $(git rev-parse --short HEAD)" | Out-File $EV -Append -Encoding utf8
(Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, OSArchitecture | Out-String) | Out-File $EV -Append -Encoding utf8
py -3.12 -c "import sys, os, tkinter, subprocess; print('python', sys.version.split()[0], '| os.name =', os.name, '| Tk', tkinter.TkVersion, '| STARTUPINFO:', hasattr(subprocess, 'STARTUPINFO'))" 2>&1 | Out-File $EV -Append -Encoding utf8
Get-Content $EV
```

**Esperado:** `os.name = nt`, una versión de Tk (por ejemplo `8.6`) y `STARTUPINFO: True`.
Si `py` no existe, usa `python` en todos los comandos.

## 3. Pruebas automatizadas: después del cambio

```powershell
"`n## Después del cambio (rama laboratorio-llm)" | Out-File $EV -Append -Encoding utf8
"`$ py -3.12 -m unittest tests.test_launcher_subprocess -v" | Out-File $EV -Append -Encoding utf8
py -3.12 -m unittest tests.test_launcher_subprocess -v 2>&1 | Out-File $EV -Append -Encoding utf8
Get-Content $EV -Tail 12
```

**Esperado:**
- `Ran 3 tests … OK`.
- `mensajes del launcher: ['▶ INICIANDO: Script de prueba', 'ok', '⏹ PROCESO FINALIZADO (Cerrado)']`.

En Windows, `StartProcTest` usa el `STARTUPINFO` **real**, no la simulación. Esto es lo que faltaba comprobar.

## 4. Mismo test con el código de antes (para comparar)

```powershell
git checkout 39cacad -- main_launcher.py
"`n## Antes del cambio (main_launcher.py de 39cacad)" | Out-File $EV -Append -Encoding utf8
py -3.12 -m unittest tests.test_launcher_subprocess.StartProcTest -v 2>&1 | Out-File $EV -Append -Encoding utf8
git checkout laboratorio-llm -- main_launcher.py
git status --short
Get-Content $EV -Tail 8
```

**Esperado:** en Windows, `StartProcTest` también **pasa** con el código de antes, porque allí `STARTUPINFO` sí existe. Que pase antes y después es justo lo que demuestra que no hay regresión.

`git status --short` debe mostrar solo `?? docs/laboratorio_llm/evidencias/04_windows.txt`. Si aparece `M main_launcher.py`, ejecuta de nuevo `git checkout laboratorio-llm -- main_launcher.py`.

## 5. Prueba manual de la GUI

Sin dependencias del proyecto, desde la raíz del repositorio:

```powershell
py -3.12 main_launcher.py
```

1. Debe abrirse la ventana «Medical IoT - Lambda Architecture Command Center». Toma una **captura**.
2. Pulsa **▶ INICIAR** en «1. Pre-Entrenamiento». Si sale un aviso de infraestructura, acéptalo.
3. **Esperado:** la consola de la tarjeta muestra `▶ INICIANDO: 1. Pre-Entrenamiento`. Como faltan dependencias, después aparece `[ERR] … ModuleNotFoundError: No module named 'wfdb'` (o similar) y `⏹ PROCESO FINALIZADO (Cerrado)`. Eso **sí cuenta como éxito para esta mejora**: el launcher lanzó el subproceso y capturó su salida.
4. Comprueba que **no se abre ninguna ventana negra de consola extra**. Ese es el comportamiento que conserva `STARTUPINFO`.
5. Toma una **captura** de la tarjeta y guárdala como `docs\laboratorio_llm\evidencias\png\windows_gui_train.png` (crea la carpeta `png`).

**Opcional: un módulo que se queda corriendo.**

```powershell
py -3.12 -m pip install fastapi uvicorn psycopg2-binary python-dotenv
py -3.12 main_launcher.py
```

1. Pulsa **▶ INICIAR** en «5. Query API RESTful».
2. En otra ventana de PowerShell ejecuta `curl.exe http://localhost:8000/`. **Esperado:** `{"mensaje":"Serving Layer Activa..."}`. Esta ruta no usa PostgreSQL.
3. Pulsa detener en la tarjeta y comprueba que aparece `⏹ PROCESO FINALIZADO`.
4. Guarda la captura como `windows_gui_api.png`.

Anota en `04_windows.txt` lo que observaste a mano:

```powershell
@"

## Prueba manual de la GUI
- Ventana abre: SI/NO
- 1. Pre-Entrenamiento: [copiar lo que mostró la consola]
- Ventanas de consola extra: SI/NO
- (Opcional) 5. Query API + curl: [salida]
"@ | Out-File $EV -Append -Encoding utf8
notepad $EV
```

## 6. Subir la evidencia

```powershell
git add docs/laboratorio_llm/evidencias/04_windows.txt docs/laboratorio_llm/evidencias/png
git commit -m "Registra prueba del launcher en Windows"
git push
```

`git push` abrirá el navegador para iniciar sesión en GitHub (Git Credential Manager). No uses el token anterior: ya debería estar revocado.

## 7. Qué actualizar en `REPORTE_INDIVIDUAL.md`

Solo si las pruebas pasaron. Si algo falló, escribe `FALLA` con la salida real.

| Sección | Cambiar |
|---|---|
| 1, «Sistema operativo usado» | Agregar la versión de Windows del paso 2 |
| 2, «Limitación más importante» | Quitar «Windows no se probó…»; dejar solo lo que siga sin probarse |
| 4.2, fila «Windows» | `NO PROBADO` → versión, Python, Tk y `evidencias/04_windows.txt` |
| 5.2, filas «Abrir la GUI…» y «Launcher en Windows real» | Estado `PASA` en Windows, con la evidencia; la GUI en macOS sigue `NO PROBADO` |
| 5.3, tabla de entornos | Fila de Windows con versión y resultado |
| 7, respuesta 3 | Ajustar: Windows y la GUI ya se comprobaron en Windows; la GUI en macOS no |

Después vuelve a generar el `.zip` desde la rama:

```powershell
git archive --format=zip --prefix=lambda-architecture/ -o $HOME\Desktop\Lambda_Mejora_Fabian_Martinez_Alonso.zip laboratorio-llm
```
