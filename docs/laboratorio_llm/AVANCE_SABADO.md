# Avance del sábado · propuesta de mejora y arquitectura inicial

> **Objetivo:** dejar listo un cambio pequeño y verificable para implementar la próxima semana. No se entrega aquí la mejora terminada. Lo marcado como `PENDIENTE` no se ha podido confirmar todavía; lo marcado como *inferencia* se dedujo del código sin ejecutarlo.

## 1. Identificación y estado de partida

| Dato | Información |
|---|---|
| Nombre | Fabián Martínez Alonso |
| Grupo/equipo | `PENDIENTE` |
| Repositorio/ruta de trabajo | Copia local `~/Documents/lambda/lambda-architecture`, clonada de <https://github.com/jrruiz68/lambda-architecture> (remoto `origin`; sin fork propio) |
| Rama y commit inicial | `master` · `a2ca3352d23c54177fd803e36bf2fa8d7bb72abf` (2026-09-08, «Correcion en Readme») — coincide con la versión de referencia del manual |
| Sistema operativo y versión | macOS 13.7.8 (22H730), CPU x86_64, shell zsh |
| Runtime | Python 3.12.7 (Homebrew) en `venv/`; Docker CLI 27.1.2 + Docker Compose 5.7.0 sobre Colima 0.10.3 (VM x86_64, 4 CPU, 8 GB) |
| Agente y forma de acceso | Claude Code (CLI, modelo Claude Opus 5.5) ejecutado en la terminal de la misma Mac. Capacidad comprobada: leyó todos los `.py`, `docker-compose.yml` y `.env.example`; ejecutó `git status`, `git rev-parse`, `git diff`, `sw_vers` y el intérprete del `venv`. Creó únicamente este archivo; no modificó código. |
| Cambios locales previos a conservar | `docker-compose.yml` (modificado, sin commit): el servicio `mlflow` usa `--serve-artifacts --artifacts-destination /mlruns` en lugar de `--default-artifact-root ./mlruns`, para que `train_model.py` pueda subir el modelo desde el anfitrión (evidencia: `evidencias/04c_train_error_mlruns.txt` y `04d_fix_compose.txt`). Archivos ignorados que no se deben borrar: `.env`, `venv/`, `batch/mlflow.db`, `batch/mlruns/`, `data/datalake/` (días 2026-11-05 a 2026-11-14, 1.2 GB), `data/postgres/`. El `venv` también tiene versiones fijadas a mano: `pandas 2.3.3` y `mlflow 2.22.5` (`evidencias/04a…`, `04b…`). |

Comandos usados para registrar el estado:

```bash
git status --short --ignored   # M docker-compose.yml; !! .env, venv/, batch/mlflow.db, batch/mlruns/, data/datalake/, data/postgres/
git branch --show-current      # master
git rev-parse HEAD             # a2ca3352d23c54177fd803e36bf2fa8d7bb72abf
```

## 2. Arquitectura actual antes del cambio

Los diagramas describen el commit `a2ca335` más el cambio local de `docker-compose.yml`. La ejecución completa del flujo se observó el 2026-11-05 (carpeta `~/Documents/lambda/evidencias`); hoy (2026-11-21) el daemon de Docker/Colima estaba detenido, así que **no se volvió a ejecutar** la pila.

### Vista estática · módulos, responsabilidades e interfaces

```mermaid
flowchart LR
  L["main_launcher.py<br/>LambdaCommandCenter (Tkinter)"]
  TR["batch/train_model.py<br/>train()"]
  S["data_sources/sensor_simulador.py<br/>run_sensor()"]
  D["streaming/anomaly_detector.py<br/>run_anomaly_detector()"]
  DL["streaming/raw_to_datalake.py<br/>run_datalake_ingestion()"]
  SC["batch/scheduler.py<br/>iniciar_scheduler()"]
  BP["batch/batch_daily_processor.py<br/>run_batch_processor()"]
  API["serving/query_api.py<br/>FastAPI app"]
  RAW[("data/raw/100<br/>MIT-BIH")]
  K[["Kafka tópico ecg_raw"]]
  ML[["MLflow modelo model_ecg"]]
  LAKE[("data/datalake/AAAA-MM-DD/raw_ecg.jsonl")]
  PG[("PostgreSQL medical_iot")]

  L -.->|"subprocess.Popen (sys.executable -u ruta)"| TR & S & D & DL & SC & API
  TR -->|"wfdb.rdrecord"| RAW
  TR -->|"log_model registered_model_name=model_ecg"| ML
  S -->|"wfdb.rdrecord"| RAW
  S -->|"KafkaProducer JSON {patient_id, ecg_value, timestamp}"| K
  K -->|"KafkaConsumer offset latest"| D
  D -->|"mlflow.sklearn.load_model"| ML
  D -->|"INSERT cardiac_anomalies"| PG
  K -->|"KafkaConsumer group datalake-group, earliest"| DL
  DL -->|"append JSONL"| LAKE
  SC -->|"subprocess.run cada 60 s"| BP
  BP -->|"lee JSONL del día"| LAKE
  BP -->|"UPSERT vitals_daily_batch"| PG
  API -->|"SELECT ambas tablas"| PG
```

**Evidencia en archivos/funciones:**

| Elemento | Responsabilidad observada | Evidencia |
|---|---|---|
| `main_launcher.py` · `LambdaCommandCenter` | GUI que arranca cada módulo como subproceso, muestra su salida y sondea puertos 9092/5432/5001/8000 | `self.modules` (líneas 179‑222), `start_proc` (341‑379), `monitor_infrastructure` (75‑85) |
| `sensor_simulador.py` | Fuente: lee el registro 100 y publica una muestra cada 0.01 s | `RECORD_PATH='data/raw/100'`, `producer.send(TOPIC_NAME, payload)` |
| `anomaly_detector.py` | Speed layer: ventana deslizante de 100 por paciente, `IsolationForest.predict`, guarda cada inferencia | `WINDOW_SIZE=100`, `DatabaseManager.save_anomaly`, tabla `cardiac_anomalies` |
| `raw_to_datalake.py` | Master dataset inmutable, particionado por día | `DATALAKE_BASE='data/datalake'`, escritura con `open(..., 'a')` |
| `scheduler.py` → `batch_daily_processor.py` | Batch: cada 60 s agrega por paciente el día actual y hace UPSERT | `INTERVALO_SEGUNDOS=60`, `ON CONFLICT (fecha, patient_id)` |
| `train_model.py` | Entrena IsolationForest con ventanas de 100 y lo registra en MLflow | `registered_model_name="model_ecg"` |
| `query_api.py` | Serving: `/`, `/realtime`, `/batch`, `/summary`, `/unified/{patient_id}` | decoradores `@app.get` |
| Configuración | Todos los módulos leen `.env` con `python-dotenv` (`KAFKA_BROKER`, `KAFKA_TOPIC_RAW`, `DB_*`, `MLFLOW_URI`) | `.env.example`, `os.getenv(...)` en cada módulo |

Relación comprobada en código (además de leída en la documentación): el contrato entre speed layer y serving es la tabla `cardiac_anomalies`, creada en `anomaly_detector.py:97` y consultada en `query_api.py:60` y `:150`.

**Pendientes:** el tópico `vital_signs` que crea `init-kafka` no lo usa ningún módulo del flujo; solo `clean_project.py` lo purga y recrea (búsqueda en el código); Grafana aparece en `docker-compose.yml` pero su datasource/dashboard no está versionado en el repo (se configuró a mano, `evidencias/png/30_grafana_datasource.png`).

### Vista física · entornos y despliegue

```mermaid
flowchart TB
  subgraph HOST["Mac anfitrión · macOS 13.7.8 x86_64 · Python 3.12.7 (venv)"]
    L["main_launcher.py (Tkinter)"]
    P["Procesos Python:<br/>train_model · sensor_simulador · anomaly_detector<br/>raw_to_datalake · scheduler → batch_daily_processor<br/>query_api (uvicorn 0.0.0.0:8000)"]
    FS[("Disco del anfitrión:<br/>data/raw · data/datalake")]
  end
  subgraph VM["VM Colima 0.10.3 (Virtualization.framework) · Docker 29.5.2"]
    ZK["zookeeper<br/>cp-zookeeper:7.4.0 :2181"]
    KF["kafka<br/>cp-kafka:7.4.0 :29092 interno / :9092 publicado"]
    INIT["init-kafka (crea ecg_raw y vital_signs, termina)"]
    PG[("postgres:15 :5432")]
    MF["mlflow (ghcr.io/mlflow/mlflow:latest) :5000 → 5001"]
    GF["grafana:10.0.0 :3000"]
  end
  VOL[("Volúmenes enlazados al anfitrión:<br/>./data/postgres · ./batch/mlruns · ./batch/mlflow.db")]

  L -.->|"lanza"| P
  P -->|"TCP localhost:9092"| KF
  P -->|"TCP localhost:5432"| PG
  P -->|"HTTP localhost:5001"| MF
  P -->|"lee/escribe rutas relativas al cwd"| FS
  KF --- ZK
  INIT -->|"kafka:29092"| KF
  GF -->|"red compose postgres:5432 (configurado a mano)"| PG
  PG --- VOL
  MF --- VOL
```

**Dónde se ejecuta cada elemento y evidencia:**

- **Contenedores** (definidos en `docker-compose.yml`): zookeeper, kafka, init-kafka, postgres, mlflow, grafana. Se vieron en ejecución el 2026-11-05 (`evidencias/03_compose_ps.txt`). Kafka se anuncia como `localhost:9092` hacia el anfitrión (`KAFKA_ADVERTISED_LISTENERS`).
- **Procesos Python**: corren en el anfitrión, no en contenedores (no hay `Dockerfile` ni servicio Python en el compose). Se conectan a `localhost` según `.env`.
- **Docker Desktop no funciona en esta Mac**: el binario es arm64 y la CPU es x86_64 (`evidencias/00b_docker_error.txt`); por eso se usa Colima (`00c_colima.txt`).
- **Rutas de datos**: `data/raw/100`, `data/datalake` y los scripts del launcher son rutas relativas: dependen de lanzar desde la raíz del repositorio (inferencia por código).

**Pendientes:** hoy `docker ps` respondió «Cannot connect to the Docker daemon»; hay que ejecutar `colima start` para volver a confirmar los contenedores. La versión exacta de la imagen `mlflow:latest` no se registró.

### Vista dinámica · recorrido de un escenario existente

**Escenario:** una muestra ECG del paciente `PACIENTE-100` va del sensor hasta la consulta `GET /unified/PACIENTE-100` (procesos lanzados por terminales separadas, que es como se ejecutó el 2026-11-05).
**Resultado esperado:** la API devuelve la tendencia batch del día y las anomalías de hoy detectadas por la speed layer.

```mermaid
sequenceDiagram
  participant S as sensor_simulador
  participant K as Kafka (ecg_raw)
  participant D as anomaly_detector
  participant M as MLflow
  participant DL as raw_to_datalake
  participant SC as scheduler / batch_daily_processor
  participant PG as PostgreSQL
  participant C as Cliente (curl)
  participant A as query_api

  D->>M: load_model("models:/model_ecg/N") al arrancar
  S->>K: send({patient_id, ecg_value, timestamp}) cada 0.01 s
  par Speed layer
    K-->>D: mensaje (offset latest)
    D->>D: ventana de 100 por paciente → model.predict
    D->>PG: INSERT cardiac_anomalies (is_anomaly)
  and Batch layer
    K-->>DL: mensaje (group datalake-group)
    DL->>DL: append data/datalake/AAAA-MM-DD/raw_ecg.jsonl
    loop cada 60 s
      SC->>SC: lee JSONL del día y agrega por paciente
      SC->>PG: UPSERT vitals_daily_batch
    end
  end
  C->>A: GET /unified/PACIENTE-100
  A->>PG: SELECT vitals_daily_batch (7 días) + cardiac_anomalies de hoy (20)
  A-->>C: JSON historical_trend_batch + critical_alerts_today_speed
```

**Evidencia y resultado observado (2026-11-05):** sensor transmitiendo (`06_sensor.txt`); speed layer con modelo v1 y 46 anomalías impresas (`08_speed.txt`); scheduler procesando 23 968 y luego 29 437 registros (`09_scheduler.txt`); en Postgres 17 492 lecturas en `cardiac_anomalies`, 46 con `is_anomaly` y una fila en `vitals_daily_batch` (`10_postgres.txt`); lag del consumidor `datalake-group` de 101 mensajes (`10_postgres.txt`); respuesta de `/unified/PACIENTE-100` con ambas secciones (`24_api_unified.txt`).

**Pendientes:** no se volvió a ejecutar hoy (Docker apagado). El mismo escenario **lanzado desde `main_launcher.py`** nunca se ha observado en esta Mac: ver sección 3.

## 3. Problema o oportunidad

- **Necesidad concreta:** el centro de comando `main_launcher.py` (documentado como «Método A» en `docs/07_guia_operacion_y_solucion_fallos.md` y en el `README.md`) no puede lanzar ningún módulo en macOS ni en Linux.
- **Evidencia observada:**
  - `main_launcher.py:364` ejecuta `startupinfo = subprocess.STARTUPINFO()` y la línea 365 usa `subprocess.STARTF_USESHOWWINDOW`. Ambos existen solo en Windows.
  - Reproducción mínima en esta Mac con el intérprete del proyecto:
    ```text
    $ venv/bin/python -c "import subprocess; subprocess.STARTUPINFO()"
    AttributeError: module 'subprocess' has no attribute 'STARTUPINFO'
    $ venv/bin/python -c "import subprocess,sys; print(sys.platform, hasattr(subprocess,'STARTUPINFO'))"
    darwin False
    ```
  - Como la llamada está dentro del `try` de `start_proc`, el `except` de la línea 378 la atrapa. *Inferencia:* al pulsar «▶ INICIAR» en cualquier tarjeta, la consola mostraría `❌ Error al iniciar subproceso: module 'subprocess' has no attribute 'STARTUPINFO'` y no arrancaría el proceso.
  - Obstáculo previo del entorno, no del código: el Python 3.12.7 de Homebrew de esta Mac no trae Tk (`import tkinter` → `ModuleNotFoundError: No module named '_tkinter'`), así que la GUI todavía no abre. Se documentará como ajuste de entorno (p. ej. `brew install python-tk@3.12`), sin tocar el repo.
- **A quién o qué beneficia:** a quien usa el laboratorio en macOS/Linux y quiere operar la arquitectura desde la GUI, como indica la documentación. Atributo de calidad: portabilidad.
- **Por qué importa para este proyecto:** el launcher es el punto de entrada didáctico del repositorio; hoy solo funciona en Windows y en esta Mac obliga a abrir seis terminales a mano.
- **Tipo:** portabilidad.

## 4. Propuesta de mejora pequeña

- **Qué sí se cambiará:** en `start_proc`, crear `STARTUPINFO` y pasarlo a `Popen` solo cuando `os.name == "nt"`; en los demás sistemas llamar a `Popen` sin ese argumento. El comando lanzado (`[sys.executable, "-u", path]`), las tuberías, la codificación y el entorno quedan iguales.
- **Qué queda fuera:** las rutas relativas de los módulos y del launcher (dependencia del directorio actual), las fuentes `Consolas`/`Segoe UI` que no existen en macOS, la instalación de Tk (se documenta, no se programa), los módulos de las capas, `docker-compose.yml`, el modelo, las tablas y la API.
- **Archivos o componentes que podrían cambiar:** `main_launcher.py` (solo `start_proc`). Documentación: `docs/laboratorio_llm/` (pruebas y portabilidad).
- **Interfaces, formatos o responsabilidades que se deben conservar:** cada módulo sigue siendo un proceso independiente lanzado con el mismo intérprete y `-u`; el launcher solo orquesta y muestra salida (no procesa datos); tópico `ecg_raw` y formato JSON del mensaje; tablas `cardiac_anomalies` y `vitals_daily_batch`; rutas de la API; puertos 9092/5432/5001/8000; configuración por `.env`; el cambio local de `docker-compose.yml`.
- **Efecto previsto en la vista estática:** no cambia: mismos módulos y mismas relaciones; solo cambia cómo el launcher llama a `Popen` según el SO.
- **Efecto previsto en la vista física:** se añade la posibilidad comprobada de ejecutar el launcher en el anfitrión macOS (con Tk instalado). Nodos, contenedores y puertos no cambian.
- **Efecto previsto en la vista dinámica:** el escenario podrá iniciarse desde la GUI (launcher → `Popen` → módulo) en macOS; el recorrido de datos a partir del módulo es el mismo.
- **Riesgo principal y cómo reducirlo:** romper el comportamiento en Windows (ventanas de consola emergentes). Se reduce manteniendo exactamente la misma llamada cuando `os.name == "nt"` y pidiendo a un compañero con Windows que lo pruebe; si nadie puede, se declarará `NO PROBADO` en Windows.

### Criterios de aceptación y comprobación

| Criterio observable | Cómo se comprobará | Entorno requerido | Resultado esperado |
|---|---|---|---|
| Antes del cambio el fallo se reproduce desde la GUI | Instalar Tk, `python main_launcher.py` desde la raíz, pulsar «▶ INICIAR» en «1. Pre‑Entrenamiento»; captura | macOS 13.7.8, venv Python 3.12.7 + Tk | Consola: `❌ Error al iniciar subproceso: module 'subprocess' has no attribute 'STARTUPINFO'` |
| Después del cambio los módulos arrancan desde la GUI | Mismos pasos; luego iniciar Sensor, Data Lake, Detector, Batch y API con la pila Docker arriba | macOS + Colima con los 6 contenedores | Cada tarjeta muestra `▶ INICIANDO` y la salida del script; LED encendido; contador de latidos sube; `curl localhost:8000/summary` responde |
| El cambio no altera la llamada en Windows | Revisión del diff; si hay compañero con Windows, iniciar un módulo desde la GUI | Windows (versión a registrar) | Misma llamada con `startupinfo` en `nt`; sin ventanas extra. Si no se prueba: `NO PROBADO` |
| No se tocan otros componentes | `git diff --stat` | cualquiera | Solo `main_launcher.py` y archivos de `docs/laboratorio_llm/` |
| Comprobación sin GUI de la rama no‑Windows | Script pequeño que llama a la lógica de arranque con un script de prueba que imprime «ok» (forma exacta a decidir antes de editar) | macOS, sin Tk | El subproceso termina con código 0 e imprime «ok» |

## 5. Decisión y pendientes

- **Propuesta que acuerda implementar el equipo/estudiante:** `PENDIENTE` de confirmar. Candidata: hacer portable el arranque de subprocesos de `main_launcher.py` (sección 4).
- **Motivo de la elección frente a alternativas:** es un fallo reproducible en mi propio sistema, el cambio es de pocas líneas en un solo método y se puede comprobar antes y después. Alternativas consideradas: (B) resolver las rutas desde la raíz del proyecto en vez del directorio actual: también es real (`RECORD_PATH='data/raw/100'`, `DATALAKE_BASE='data/datalake'`, rutas de `self.modules`), pero toca varios archivos; (C) endpoint de salud en `query_api.py`: útil, pero no responde a un problema que haya observado.
- **Preguntas que se resolverán antes de editar código:**
  1. ¿La comprobación sin GUI se hace extrayendo una función auxiliar pequeña en `main_launcher.py`, o solo con prueba manual en la GUI?
  2. ¿Alguien del equipo usa Windows para la prueba de regresión?
  3. ¿El cambio local de `docker-compose.yml` se guarda en su propio commit antes de empezar?
- **Siguiente acción concreta para la semana 2:** `colima start`; instalar Tk para Python 3.12; reproducir el error desde la GUI con captura; crear la rama `laboratorio-llm`; pedir al agente el plan de cambio y revisarlo antes de autorizar la edición.
- **Estimación personal de tiempo disponible:** `PENDIENTE`

## 6. Revisión de este avance

- [x] Confirmé rama, commit y cambios que no debo sobrescribir.
- [x] Las vistas describen el sistema actual y tienen evidencia, o señalan claramente lo pendiente.
- [x] El problema está sustentado y no es solamente una idea del agente.
- [x] La propuesta cabe en el tiempo disponible y tiene exclusiones explícitas.
- [x] Sé qué pruebas o comprobaciones usaré.
- [x] Sé qué responsabilidades, interfaces o flujos deben preservarse.
