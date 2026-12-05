# Reporte individual de mejora arquitectónica con apoyo de un LLM

> Lo marcado `NO PROBADO` o `PENDIENTE` no se verificó; lo marcado *inferencia* se dedujo del código sin ejecutarlo. Las evidencias están en [`evidencias/`](evidencias/).

## 1. Datos de identificación y versión evaluada

| Dato | Información |
|---|---|
| Nombre de quien entrega | Fabián Martínez Alonso |
| Grupo y equipo, si aplica | Individual: Fabián Martínez Alonso |
| Repositorio o copia evaluada | <https://github.com/XVIIBAF16/lambda-architecture> (fork de <https://github.com/jrruiz68/lambda-architecture>); copia local `~/Documents/lambda/lambda-architecture` |
| Rama | `laboratorio-llm` |
| Commit inicial | `a2ca335` · 2026-09-08 · «Correcion en Readme» |
| Commit final | Código: `06b1bf7` (2026-12-05). Entrega: último commit de `laboratorio-llm`, el que agrega este reporte (ver `git log`) |
| Fecha de elaboración | 2026-12-05 |
| Agente/modelo y forma de acceso | Claude Code (CLI) con Claude Opus 5.5, en la terminal de la misma Mac |
| Sistema operativo usado | macOS 13.7.8 (22H730), Intel x86_64; además Linux Debian 13 en contenedor `python:3.12-slim` sobre Colima, y Windows 11 Home 10.0.26300 (64 bits) |

## 2. Resumen ejecutivo

- **Necesidad o problema observado:** el centro de comando `main_launcher.py` no podía arrancar ningún módulo en macOS ni en Linux: `start_proc` usaba `subprocess.STARTUPINFO`, que solo existe en Windows, y mostraba `❌ Error al iniciar subproceso: module 'subprocess' has no attribute 'STARTUPINFO'`.
- **Mejora propuesta e implementada:** la función `popen_platform_kwargs()` entrega `startupinfo` a `Popen` solo cuando `os.name == "nt"`; en los demás sistemas, `Popen` se llama sin ese argumento. Todo lo demás de la llamada queda igual.
- **Resultado comprobado:** la prueba `tests/test_launcher_subprocess.py` ejecuta el `start_proc` real con un script que imprime «ok». Antes del cambio falla con el error anterior en macOS y en Linux. Después pasa en ambos, y el launcher registra `▶ INICIANDO`, `ok` y `⏹ PROCESO FINALIZADO`.
- **Limitación más importante:** en macOS la ventana Tkinter **no se abrió**, porque el Python de esta Mac no tiene Tk; ahí solo se comprobó el arranque de subprocesos sin GUI. En Windows 11 sí se abrió la GUI y lanzó un módulo, pero no se comprobó que no aparezcan ventanas de consola extra, ni el flujo completo con la infraestructura.

## 3. Estado inicial y alcance

### 3.1 Estado del proyecto antes de intervenir

- **Commit y rama de partida:** `master` @ `a2ca335`.
- **Cambios locales previos que se conservaron:** en `docker-compose.yml`, el servicio `mlflow` usa `--serve-artifacts --artifacts-destination /mlruns` en lugar de `--default-artifact-root ./mlruns`. Sin este ajuste, `train_model.py` no podía subir el modelo desde la Mac (reporte del 2026-11-05, problema 4). Se guardó tal cual en el commit `aef46cf`. Siguen sin versionar, por estar en `.gitignore`: `.env`, `venv/`, `batch/mlflow.db`, `batch/mlruns/`, `data/datalake/` y `data/postgres/`. En el `venv` también siguen fijadas a mano las versiones `pandas 2.3.3` y `mlflow<3`.
- **Entorno donde se inspeccionó y ejecutó:** macOS 13.7.8 x86_64; Python 3.12.7 (Homebrew) en `venv/`; Colima 0.10.3 con Docker Engine 29.5.2.
- **Comportamiento inicial que se observó:** el fallo se reprodujo primero con `venv/bin/python -c "import subprocess; subprocess.STARTUPINFO()"`, que da `AttributeError` (documentado en `AVANCE_SABADO.md`). Después se reprodujo con el propio `start_proc` en [`evidencias/01_antes_del_cambio.txt`](evidencias/01_antes_del_cambio.txt).

### 3.2 Alcance de la mejora

- **Problema y evidencia:** `main_launcher.py`, método `start_proc`, líneas 364‑365 del commit original. Es el «Método A» de operación según el `README.md` y `docs/07_guia_operacion_y_solucion_fallos.md`.
- **Persona, proceso o calidad beneficiada:** quien usa el laboratorio en macOS o Linux y quiere operar la arquitectura desde la GUI en vez de abrir seis terminales. El atributo de calidad que mejora es la portabilidad.
- **Qué sí incluye:** el arranque de subprocesos en `start_proc` y una prueba automatizada de ese arranque.
- **Qué queda fuera:**
  - las rutas relativas de `self.modules` y de los módulos, que obligan a lanzar desde la raíz del repo;
  - las fuentes `Consolas` y `Segoe UI` (líneas 69‑71), que no existen en macOS;
  - la instalación de Tk;
  - los módulos de las capas, `docker-compose.yml`, el modelo, las tablas y la API.
- **Criterios de aceptación definidos antes de implementar** (sección 4 de `AVANCE_SABADO.md`):
  1. Antes del cambio, el fallo se reproduce. Se comprobó con la prueba, no con la GUI.
  2. Después del cambio, un módulo arranca desde `start_proc` y su salida llega a la consola del launcher.
  3. En Windows se mantiene exactamente la misma llamada.
  4. `git diff` de la mejora solo toca `main_launcher.py`, más las pruebas y la documentación.
  5. Existe una comprobación sin GUI para la rama no‑Windows.

### 3.3 Decisión de diseño

| Alternativa considerada | Ventaja | Costo o riesgo | Decisión |
|---|---|---|---|
| A. `startupinfo` solo en Windows, en una función auxiliar `popen_platform_kwargs()` | Cambio de pocas líneas en un solo archivo. Se puede probar sin GUI y simular el caso Windows | Agrega una función nueva al módulo | **Elegida**: corrige un fallo reproducido en mi equipo y permite comprobarlo antes y después |
| A'. El mismo `if` escrito dentro de `start_proc`, sin función | Diff todavía más pequeño | No se puede probar el caso Windows sin ejecutar todo `start_proc` | Descartada por la comprobabilidad |
| B. Resolver rutas desde la raíz del proyecto (Reto B del manual) | Problema real (`RECORD_PATH='data/raw/100'`, `DATALAKE_BASE='data/datalake'`) | Toca varios módulos y cambia dónde se escriben los datos | Descartada por alcance; queda como siguiente iteración |
| C. Endpoint de salud en `query_api.py` | Útil para observar el sistema | No responde a un fallo que yo haya observado | Descartada |

**Decisión final:** se autorizó cambiar solo `start_proc` en `main_launcher.py` y agregar `tests/`. La rama `laboratorio-llm` y el plan se aprobaron el 2026-12-05.
**Contratos que se debían preservar:**
- cada módulo es un proceso independiente lanzado con `[sys.executable, "-u", ruta]`, con `stdout/stderr=PIPE`, `text=True`, `encoding='utf-8'` y `env` con `PYTHONIOENCODING`;
- el launcher solo orquesta y muestra la salida;
- el tópico `ecg_raw`, las tablas `cardiac_anomalies` y `vitals_daily_batch`, los puertos 9092/5432/5001/8000 y la configuración por `.env`.

## 4. Arquitectura antes y después

Las tres vistas describen el **commit final** (`06b1bf7` en adelante). Los componentes de datos no cambiaron respecto de `AVANCE_SABADO.md`. Lo que cambió está marcado con ★.

### 4.1 Vista estática: componentes y dependencias

```mermaid
flowchart LR
  L["main_launcher.py<br/>LambdaCommandCenter.start_proc"]
  PK["★ popen_platform_kwargs()<br/>{} o {startupinfo} según os.name"]
  T["★ tests/test_launcher_subprocess.py"]
  TR["batch/train_model.py"]
  S["data_sources/sensor_simulador.py"]
  D["streaming/anomaly_detector.py"]
  DL["streaming/raw_to_datalake.py"]
  SC["batch/scheduler.py"]
  BP["batch/batch_daily_processor.py"]
  API["serving/query_api.py (FastAPI)"]
  RAW[("data/raw/100")]
  K[["Kafka ecg_raw"]]
  ML[["MLflow model_ecg"]]
  LAKE[("data/datalake/AAAA-MM-DD/raw_ecg.jsonl")]
  PG[("PostgreSQL medical_iot")]

  L -->|"llama"| PK
  T -.->|"prueba start_proc y popen_platform_kwargs"| L
  L -.->|"subprocess.Popen(sys.executable -u ruta, **kwargs)"| TR & S & D & DL & SC & API
  TR -->|"wfdb.rdrecord"| RAW
  TR -->|"log_model model_ecg"| ML
  S -->|"wfdb.rdrecord"| RAW
  S -->|"KafkaProducer JSON"| K
  K -->|"offset latest"| D
  D -->|"load_model"| ML
  D -->|"INSERT cardiac_anomalies"| PG
  K -->|"group datalake-group"| DL
  DL -->|"append JSONL"| LAKE
  SC -->|"subprocess.run cada 60 s"| BP
  BP -->|"lee JSONL del día"| LAKE
  BP -->|"UPSERT vitals_daily_batch"| PG
  API -->|"SELECT"| PG
```

| Elemento del diagrama | Responsabilidad observada | Archivo, función o configuración | Cambio realizado |
|---|---|---|---|
| `LambdaCommandCenter.start_proc` | Lanza un módulo como subproceso y conecta su salida a la consola de la GUI | `main_launcher.py` | **Sí**: ya no crea `STARTUPINFO` directamente; pasa `**popen_platform_kwargs()` |
| `popen_platform_kwargs()` | Decide los argumentos de `Popen` que dependen del SO | `main_launcher.py`, nivel de módulo | **Nuevo** |
| `tests/test_launcher_subprocess.py` | Prueba `start_proc` sin ventana y los dos casos de la función | `StartProcTest`, `PopenKwargsTest` | **Nuevo** |
| Módulos de las capas (sensor, detector, data lake, batch, API, entrenamiento) | Sin cambios | `self.modules` en `main_launcher.py` | No |

**Descripción y evidencia:** el launcher sigue dependiendo de los módulos solo por su ruta y por `Popen`. No importa su código, así que la mejora no crea dependencias nuevas entre capas. Lo confirma `git diff a2ca335 06b1bf7 --stat`: solo cambian `main_launcher.py`, `docker-compose.yml` (el ajuste previo), `tests/` y `docs/laboratorio_llm/`.

### 4.2 Vista física: despliegue y entorno de ejecución

```mermaid
flowchart TB
  subgraph HOST["Mac anfitrión · macOS 13.7.8 x86_64 · Python 3.12.7 (venv)"]
    L["main_launcher.py ★ ahora puede lanzar procesos en macOS"]
    P["Procesos Python: train_model · sensor_simulador · anomaly_detector<br/>raw_to_datalake · scheduler → batch_daily_processor · query_api :8000"]
    FS[("data/raw · data/datalake")]
  end
  subgraph VM["VM Colima 0.10.3 · Docker Engine 29.5.2"]
    ZK["zookeeper :2181"]
    KF["kafka :9092"]
    PG[("postgres:15 :5432")]
    MF["mlflow :5001→5000 (--serve-artifacts)"]
    GF["grafana:10.0.0 :3000"]
    LX["★ contenedor de prueba python:3.12-slim<br/>(Debian 13, Python 3.12.16), efímero"]
  end
  L -.->|"Popen"| P
  P -->|"localhost:9092"| KF
  P -->|"localhost:5432"| PG
  P -->|"HTTP localhost:5001"| MF
  P -->|"rutas relativas al cwd"| FS
  KF --- ZK
  GF -->|"postgres:5432"| PG
```

| Nodo o entorno | Elementos que ejecuta/aloja | Tecnología y versión confirmadas | Evidencia o estado |
|---|---|---|---|
| Mac anfitrión | Launcher, procesos Python, datos | macOS 13.7.8 x86_64, Python 3.12.7 | `evidencias/01_…`, `02_…` |
| VM Colima | Contenedores de infraestructura | Colima 0.10.3, Docker 29.5.2 | La pila completa corrió el 2026-11-05 (reporte anterior); **no se volvió a levantar** para esta mejora |
| Contenedor `python:3.12-slim` | Solo la prueba del launcher (en Linux) | Debian 13, Python 3.12.16, sin Tk | `evidencias/03_linux_contenedor.txt` |
| Equipo Windows | Solo la prueba del launcher | Windows 11 Home 10.0.26300, 64 bits; Python 3.12.10 con Tk 8.6 | `evidencias/04_windows.txt` |

**Descripción, diferencias entre entornos y evidencia:** la arquitectura desplegada no cambia: mismos nodos, contenedores y puertos. El cambio es en qué sistema operativo del anfitrión puede ejecutarse el launcher. El contenedor de Linux **no forma parte del despliegue**: solo se usó para probar. La GUI necesita Tk, que no está instalado en el Python de la Mac ni en la imagen `slim`; en Windows sí viene con Python y ahí se abrió (`evidencias/png/windows_gui_train.jpg`).

### 4.3 Vista dinámica: escenario en tiempo de ejecución

**Escenario elegido:** en macOS, el launcher recibe la orden de iniciar un módulo (`start_proc(key)`), lanza el subproceso, muestra su salida y detecta que terminó. En la prueba, el módulo es un script que imprime «ok».
**Resultado esperado:** la consola del módulo muestra `▶ INICIANDO`, luego la salida del script y luego `⏹ PROCESO FINALIZADO`. El LED se enciende y después se apaga.
**Resultado observado:** `['▶ INICIANDO: Script de prueba', 'ok', '⏹ PROCESO FINALIZADO (Cerrado)']` y `led_changes == [True, False]` en macOS y en Linux. Antes del cambio solo aparecía `❌ Error al iniciar subproceso: …STARTUPINFO`.

```mermaid
sequenceDiagram
  participant U as Usuario / prueba
  participant L as start_proc
  participant K as popen_platform_kwargs
  participant P as subprocess.Popen
  participant M as Módulo (script)
  participant W as Hilos stream_watcher / wait_proc
  participant Q as msg_queue (consola)

  U->>L: start_proc("PRUEBA")
  L->>K: ¿argumentos según SO?
  alt os.name == "nt"
    K-->>L: {startupinfo}
  else macOS / Linux
    K-->>L: {}
  end
  L->>P: [sys.executable, "-u", ruta], PIPE, utf-8, env, **kwargs
  P->>M: inicia proceso
  L->>Q: ▶ INICIANDO
  M-->>W: stdout "ok"
  W->>Q: ok
  M-->>W: termina (código 0)
  W->>Q: ⏹ PROCESO FINALIZADO
```

**Descripción y evidencia por paso:** la bifurcación `alt` está en `popen_platform_kwargs()`. La rama `{}` se ejecutó de verdad en macOS y Linux; la rama `nt` solo con un doble de prueba (`PopenKwargsTest`). Los tres mensajes de la cola salen de `start_proc`, `stream_watcher` y `wait_proc`, y se ven en `evidencias/02_…` y `03_…`. Cuando la GUI está abierta, `update_loop` lee esa cola y la escribe en la consola. Eso se observó en Windows 11: en la tarjeta «1. Pre-Entrenamiento» aparecen `▶ INICIANDO`, la salida `[ERR]` del script y `⏹ PROCESO FINALIZADO` (`evidencias/png/windows_gui_train.jpg`). En macOS no se ejecutó porque no hay Tk.

### 4.4 Correspondencia y efecto de la mejora

| Elemento o relación modificada | Vista estática | Vista física | Vista dinámica | Evidencia en código/prueba |
|---|---|---|---|---|
| `start_proc` → `Popen` | Nueva dependencia interna con `popen_platform_kwargs` | El launcher ya puede lanzar procesos en el anfitrión macOS/Linux | Nueva bifurcación según el SO antes de `Popen` | `main_launcher.py`; `02_…`, `03_…` |
| `tests/` | Componente nuevo de prueba | Se ejecuta en el anfitrión y en el contenedor de prueba | Reemplaza al usuario en el escenario | `tests/test_launcher_subprocess.py` |
| Módulos, Kafka, PostgreSQL, MLflow | Sin cambio | Sin cambio | Sin cambio a partir de que el módulo arranca | `git diff --stat` |

**Coherencia entre las vistas:** `start_proc` y `popen_platform_kwargs` tienen los mismos nombres en las tres vistas. Corren en el nodo «Mac anfitrión» y participan en los primeros pasos del escenario; desde que `Popen` inicia el módulo, el recorrido de datos es el de `AVANCE_SABADO.md`.
**Pendientes o inferencias:**
- *Inferencia:* que la GUI completa funcione en macOS con Tk instalado. Se comprobaría instalando `python-tk@3.12` y pulsando «▶ INICIAR».
- Puede haber fallos visuales por las fuentes de Windows.

## 5. Implementación y cuidado de la arquitectura

### 5.1 Cambios realizados

| Archivo | Cambio realizado | Razón | Efecto arquitectónico esperado |
|---|---|---|---|
| `docker-compose.yml` | Ajuste previo de MLflow (`--serve-artifacts`), guardado sin modificar | Conservar lo que ya funcionaba | Ninguno nuevo; es el estado de partida |
| `main_launcher.py` | Nueva `popen_platform_kwargs()`; `start_proc` pasa `**popen_platform_kwargs()` en vez de crear `STARTUPINFO` (+9/−4 líneas) | Criterios 2 y 3 | El launcher es portable; nada cambia en Windows |
| `tests/__init__.py`, `tests/test_launcher_subprocess.py` | Prueba sin GUI | Criterios 1, 3 y 5 | Ninguno sobre el sistema en ejecución |
| `docs/laboratorio_llm/…` | Avance, evidencias y este reporte | Entrega | — |

- **Responsabilidad que se mantuvo o se reasignó:** el launcher sigue siendo solo orquestador. No se reasignó ninguna responsabilidad.
- **Interfaces/formato/configuración que se conservaron:** el comando `[sys.executable, "-u", path]`, las tuberías, `text=True`, `encoding='utf-8'`, `env` con `PYTHONIOENCODING` y `self.modules` (ver diff en el commit `06b1bf7`).
- **Cambios descartados por quedar fuera de alcance:** rutas relativas, fuentes, instalación de Tk y el aviso `version` obsoleto en `docker-compose.yml`.
- **Revisión del diff:** el 2026-12-05 se revisó `git diff` antes del commit. Se detectó que la edición había quitado un espacio al final de la línea de `Popen`. Se restauró para que el diff mostrara solo el cambio real, y la evidencia `02_…` se regeneró ejecutando de nuevo los comandos.

### 5.2 Pruebas y comprobaciones

| Comando o paso reproducible | Entorno | Resultado esperado | Resultado observado | Evidencia/archivo | Estado |
|---|---|---|---|---|---|
| `venv/bin/python -m unittest tests.test_launcher_subprocess -v` (desde la raíz, commit `39cacad`, antes del cambio) | macOS 13.7.8, Python 3.12.7, sin Tk | Falla `StartProcTest` con el error de `STARTUPINFO` | 1 falla + 2 errores; mensaje `❌ Error al iniciar subproceso: module 'subprocess' has no attribute 'STARTUPINFO'` | `evidencias/01_antes_del_cambio.txt` | PASA (reproduce el fallo) |
| El mismo comando en `06b1bf7` | Igual | 3 pruebas OK | `Ran 3 tests … OK`; mensajes `▶ INICIANDO`, `ok`, `⏹ PROCESO FINALIZADO` | `evidencias/02_despues_del_cambio.txt` | PASA |
| `venv/bin/python -m py_compile main_launcher.py` | Igual | Compila | `compila` | `evidencias/02_…` | PASA |
| La misma prueba con el código de antes y de después, en un contenedor `python:3.12-slim` | Debian 13, Python 3.12.16, Docker 29.5.2 sobre Colima | Falla antes y pasa después | Igual que en macOS | `evidencias/03_linux_contenedor.txt` | PASA |
| `PopenKwargsTest.test_conserva_startupinfo_en_windows` | macOS y Linux con doble de prueba | Con `os.name="nt"` devuelve `startupinfo` con `STARTF_USESHOWWINDOW` | OK | `02_…`, `03_…` | PASA (solo unitaria) |
| Abrir la GUI y pulsar «▶ INICIAR» | macOS + Tk | Consola con la salida del módulo | No se ejecutó: falta `_tkinter` | — | NO PROBADO |
| Escenario completo sensor → API lanzado desde la GUI con la pila Docker | macOS + Colima | Datos hasta `/unified/PACIENTE-100` | No se ejecutó | — | NO PROBADO |
| `py -m unittest tests.test_launcher_subprocess -v` (desde la raíz, commit `da5c62c`) | Windows 11 Home 10.0.26300, Python 3.12.10, Tk 8.6 | 3 pruebas OK; `start_proc` usa el `STARTUPINFO` real | `Ran 3 tests … OK`; el launcher lanzó el proceso y capturó «ok». Los símbolos `▶`/`⏹` se ven mal en el archivo por la codificación de PowerShell al guardarlo; la aserción sobre esos textos pasó | `evidencias/04_windows.txt` | PASA |
| `py main_launcher.py` y «▶ INICIAR» en «1. Pre-Entrenamiento» (paso 5 de `PRUEBA_WINDOWS.md`) | Windows 11, Python con Tk, sin dependencias del proyecto | Abre la ventana; la tarjeta muestra el arranque, la salida del script y el fin | Abrió la ventana con los 6 módulos; consola: `▶ INICIANDO: 1. Pre-Entrenamiento`, `[ERR] … ModuleNotFoundError: No module named 'wfdb'` (esperado: faltan dependencias), `⏹ PROCESO FINALIZADO (Cerrado)` | `evidencias/png/windows_gui_train.jpg` | PASA |
| Ausencia de ventanas de consola extra al iniciar un módulo | Windows 11 | Ninguna ventana extra | La captura solo muestra la ventana del launcher; no se registró por separado | — | NO PROBADO |
| Mismo test con el código de antes (paso 4 de `PRUEBA_WINDOWS.md`) | Windows 11 | Pasa igual que después | No se ejecutó | — | NO PROBADO |

**Tipos de prueba:** todas son automatizadas y de unidad o componente. `StartProcTest` usa el `Popen` real con un proceso real, pero sin ventana. Si falta Tk, sustituye `tkinter` solo para poder importar el módulo. **No hay prueba de integración con Kafka, PostgreSQL ni MLflow** para esta mejora: esa infraestructura no participa en el cambio, y el flujo completo se observó el 2026-11-05 con los procesos lanzados a mano.

### 5.3 Portabilidad y diferencias entre sistemas operativos

- **Problema reproducible:** en macOS 13.7.8 con Python 3.12.7, al ejecutar `start_proc` aparece `module 'subprocess' has no attribute 'STARTUPINFO'` y no arranca ningún módulo. Lo mismo ocurre en Debian 13 con Python 3.12.16.
- **Causa confirmada:** `subprocess.STARTUPINFO` y `STARTF_USESHOWWINDOW` solo existen cuando `os.name == "nt"`. Se confirmó con `hasattr(subprocess, 'STARTUPINFO')`, que da `False` en `darwin`.
- **Ajuste realizado:** `popen_platform_kwargs()` en `main_launcher.py`.
- **Sistemas/entornos probados:** ver la tabla siguiente.
- **Límite de la afirmación de compatibilidad:**
  - no se afirma que la GUI funcione en macOS ni en Linux, solo que el arranque de subprocesos ya no falla;
  - en Windows 11 se comprobó con la prueba automatizada que el arranque sigue funcionando con `STARTUPINFO`, y en la GUI que «▶ INICIAR» lanza el módulo y muestra su salida; no se registró si aparecen ventanas de consola extra.
- **Obstáculo de entorno, no del código:** el Python de Homebrew no trae Tk. Instalar `python-tk@3.12` habría actualizado `python@3.12` de 3.12.7 a 3.12.16, que es la base del `venv`. No se hizo para no arriesgar el entorno que ya funciona.

| Entorno probado | Versión | Comando/caso | Resultado | Evidencia |
|---|---|---|---|---|
| macOS (Intel) | 13.7.8, Python 3.12.7 | `unittest tests.test_launcher_subprocess` | PASA (antes: FALLA) | `01_…`, `02_…` |
| Linux (contenedor) | Debian 13, Python 3.12.16 | Igual | PASA (antes: FALLA) | `03_…` |
| Windows 11 Home | 10.0.26300, Python 3.12.10 | `unittest tests.test_launcher_subprocess` | PASA (sin regresión) | `04_windows.txt` |

## 6. Uso del agente de LLM

| Tarea solicitada | Qué contexto/instrucción le diste | Qué generó o modificó | Qué verificaste y qué corregiste |
|---|---|---|---|
| Exploración y avance (nov 2026) | Manual y plantilla `AVANCE_SABADO.md`; no modificar código | `AVANCE_SABADO.md` con vistas y propuesta | Contrasté las relaciones con el código (p. ej. `cardiac_anomalies` en `anomaly_detector.py` y `query_api.py`) |
| Plan e implementación (2026-12-05) | Implementar solo la propuesta del avance en la rama `laboratorio-llm`, conservando `docker-compose.yml` | Commits `aef46cf`, `39cacad`, `06b1bf7`: prueba primero y luego el cambio | Revisé que el diff solo tocara `start_proc`; se corrigió un espacio borrado sin querer |
| Prueba en Linux | Pregunté si solo funcionaría en Mac | Contenedor `python:3.12-slim` con el código de antes y de después (`4a60e3e`) | El primer intento falló por un montaje (Colima no comparte `/tmp`), no por el código; se repitió pasando el archivo por stdin |
| Documentación | Plantilla `REPORTE_INDIVIDUAL.md` | Borrador de este reporte, incluida la reflexión de la sección 7, a partir de lo que pasó en la sesión | Revisé que cada dato coincidiera con los commits y las evidencias |

- **Una sugerencia del agente que acepté:** escribir la prueba antes del cambio, para tener evidencia del fallo y no solo de la corrección. Así el criterio 1 quedó comprobado sin necesidad de la GUI.
- **Una sugerencia que adapté o rechacé:** no instalar `python-tk@3.12` porque cambiaría la versión de Python del `venv`. A cambio, la prueba de la GUI en macOS queda declarada como `NO PROBADO`; la GUI se probó en Windows, donde Python ya trae Tk.
- **Cómo comprobé que el agente trabajó sobre mi repositorio y versión:** ejecutó `git rev-parse HEAD`, que dio `a2ca335`. Encontró mi cambio sin commit en `docker-compose.yml` y lo conservó. Los commits aparecen en mi fork.
- **Información que no se compartió con el agente:** `.env` no se leyó ni se versionó. Las credenciales son las de ejemplo (`admin/admin`) del `docker-compose.yml`.

## 7. Reflexión individual

1. **¿Qué entendiste sobre la arquitectura que no tenías claro antes?**
   Cuando levanté el sistema en noviembre pensaba que `main_launcher.py` era parte del sistema, como una capa más. Revisándolo para esta mejora me di cuenta de que no es así: el launcher no procesa ningún dato, solo conoce la ruta de cada script y los arranca con `Popen`. Por eso, aunque en mi Mac el launcher no servía, el 5 de noviembre pude correr toda la arquitectura abriendo una terminal por proceso, y los datos llegaron igual de Kafka a PostgreSQL y a la API. El fallo bloqueaba la forma de operar el sistema, no el flujo de datos. Eso me ayudó a separar mejor lo que es la arquitectura Lambda (speed, batch y serving) de las herramientas que hay alrededor para usarla.

2. **¿Qué decisión de diseño tomaste o defendiste personalmente?**
   Decidí no meter un `if` directamente dentro de `start_proc` y mejor sacar la parte que depende del sistema operativo a una función aparte, `popen_platform_kwargs()`. Así pude probar el caso de Windows simulándolo, aunque no tengo Windows. También decidí dejar fuera las rutas relativas y las fuentes de Windows, aunque vi que también son problemas, porque quería un cambio pequeño que pudiera comprobar completo. Otra decisión fue no instalar Tk: hacerlo iba a actualizar el Python de Homebrew sobre el que está mi `venv`, y después de todo lo que me costó dejar funcionando pandas y MLflow en noviembre no quise arriesgarlo.

3. **¿Qué evidencia te permite decir que la mejora funciona o qué te impide afirmarlo todavía?**
   Escribí la prueba antes de cambiar el código, así que tengo las dos cosas: con el código original falla con el mismo error de `STARTUPINFO`, y con el cambio pasa. Eso lo comprobé en mi Mac y en un contenedor de Linux, con un proceso real que imprime «ok» y que el launcher captura. Al final también lo probé en una computadora con Windows 11: ahí las pruebas usan el `STARTUPINFO` real y pasan, así que el cambio no rompió nada allá. Además abrí la ventana y le di «Iniciar» al entrenamiento: arrancó, mostró el error de que faltaba `wfdb` (esa PC no tiene las dependencias) y marcó el proceso como terminado, que era lo que quería ver. Lo que no puedo afirmar es que la ventana funcione en mi Mac, porque ahí no tengo Tk, ni que el sistema completo corra desde la GUI con Kafka y lo demás.

4. **¿Qué límite o riesgo arquitectónico revisarías en una siguiente iteración?**
   Las rutas relativas. El launcher y varios módulos (`data/raw/100`, `data/datalake`) asumen que se ejecutan desde la raíz del repositorio; si se lanzan desde otra carpeta, no encuentran los archivos o escriben datos donde no deben. También revisaría el retraso de la speed layer que vi en noviembre: el detector procesaba unas 55 muestras por segundo y el sensor manda unas 100, así que se iba atrasando.

5. **¿Qué harías distinto al trabajar con un agente la próxima vez?**
   No dejarlo para el final. La propuesta la tenía lista desde el 21 de noviembre, pero la implementé hasta el día de la entrega, y por eso las pruebas en Windows y de la ventana las hice con prisa y no todas: me faltó comparar con el código de antes y fijarme bien si salían ventanas extra. También aprendí a no aceptar lo que dice el agente sin ver la salida: en la prueba de Linux el primer intento falló, y no era por el código sino porque Colima no comparte la carpeta `/tmp`. Si no hubiera revisado la salida, habría pensado que el cambio no funcionaba en Linux.

## 8. Reproducción y archivos de entrega

1. **Prerrequisitos:** Python 3.12 y Git. No se necesitan Docker, Kafka ni Tk para la comprobación principal.
2. **Preparación:** `git clone https://github.com/XVIIBAF16/lambda-architecture.git && cd lambda-architecture && git switch laboratorio-llm`.
3. **Comando** (desde la raíz del repo): `python3 -m unittest tests.test_launcher_subprocess -v`
4. **Señal esperada:** `Ran 3 tests … OK` y `mensajes del launcher: ['▶ INICIANDO: Script de prueba', 'ok', '⏹ PROCESO FINALIZADO (Cerrado)']`.
5. **Para ver el fallo original:** `git checkout 39cacad -- main_launcher.py`, ejecutar el mismo comando y después `git checkout laboratorio-llm -- main_launcher.py`.
6. **En Linux sin instalar nada** (con Docker): `docker run --rm -v "$PWD":/src:ro python:3.12-slim sh -c 'cp -r /src/main_launcher.py /src/tests /tmp && cd /tmp && python -m unittest tests.test_launcher_subprocess -v'`
7. **En Windows:** seguir [`PRUEBA_WINDOWS.md`](PRUEBA_WINDOWS.md).
8. **Límites:** la GUI solo se abrió en Windows; en macOS no (ver 5.2).

### Lista de archivos enlazados

- [Código: `main_launcher.py`](../../main_launcher.py) · diff: `git diff a2ca335 06b1bf7 -- main_launcher.py`
- [Propuesta/decisión: `AVANCE_SABADO.md`](AVANCE_SABADO.md)
- [Prueba: `tests/test_launcher_subprocess.py`](../../tests/test_launcher_subprocess.py)
- [Evidencias](evidencias/): `01_antes_del_cambio.txt`, `02_despues_del_cambio.txt`, `03_linux_contenedor.txt`, `04_windows.txt`, `png/windows_gui_train.jpg`
- Commits: `aef46cf` (estado previo), `39cacad` (prueba), `06b1bf7` (mejora), `4a60e3e` (Linux), `24bee09` (Windows)

## 9. Lista de revisión antes de entregar

- [x] El reporte identifica el commit final y el entorno realmente usado.
- [x] La vista estática muestra responsabilidades y dependencias rastreables al código.
- [x] La vista física separa los nodos/entornos reales y no confunde componente con contenedor Docker.
- [x] La vista dinámica explica un escenario observable en tiempo de ejecución.
- [x] Las tres vistas describen la misma versión y usan nombres coherentes.
- [x] Cada caja y relación importante tiene evidencia o está marcada como pendiente/inferencia.
- [x] La mejora y sus exclusiones están delimitadas.
- [x] Los criterios de aceptación se relacionan con pruebas ejecutadas.
- [x] Los resultados no probados y las limitaciones se declaran claramente.
- [x] Los cambios previos del repositorio se conservaron y los cambios propios se identifican.
- [ ] Revisé personalmente los diagramas, el diff, las pruebas y las conclusiones.
- [ ] El reporte incluye mi análisis individual aunque la implementación sea compartida.
