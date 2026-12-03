# AGENTS.md — Guía Operativa SDD del Proyecto AgroSense AI (ASAI)

> **Plataforma:** AgroSense AI (ASAI) — Sistema Ciberfísico Hidropónico Modular e IA Agronómica  
> **Versión:** 4.0 (Arquitectura Híbrida SOA + Broker MQTT + Eficiencia de Tokens en 3 Niveles)  
> **Ámbito:** Feria de Innovación, Arquitectura de Sistemas, IoT (`IEI-059`), Android (`IEI-058`) e Integración II (`IEI-094`).

---

## 1. Propósito y Límites de Servicios (Arquitectura Híbrida SOA + Broker + Edge)

AgroSense AI combina **tres patrones complementarios** sobre un monolito modular en `backend/` y clientes desacoplados:

1. **Patrón Broker (Pub/Sub asíncrono vía MQTT `broker.emqx.io:1883`):** Desacopla el hardware (`ESP32`) de los clientes (`ASAIapp` Android y `mqtt_bridge.py` en FastAPI). Si el servidor web se apaga, el celular sigue recibiendo telemetría y controlando la bomba por MQTT.
2. **Arquitectura Orientada a Servicios (SOA — 3 dominios aislados, nunca mezclar reglas):**
   * **`AgroFieldService` (`backend/app/routers/field_service.py`, `OrquideasApp/`):** Invernaderos tradicionales / Caso Orquídeas (`IEI-094`, RF1–RF7, `80% HR`, `18–24 °C`, calendario L–D).
   * **`HomeTowerService` (`backend/app/routers/home_tower_service.py`, `firmware/`, `ASAIapp/`):** Mini Torre Hidropónica Modular (`Celda 01`), control de bomba 5V, ciclos en segundos (`/cycle-timer`), informes agronómicos con IA (`/ai-report`, `/profile`) y chat botánico en vivo (`/api/v1/chat/farm`).
   * **`VerticalFarmService` (`backend/app/routers/vertical_farm_service.py`):** Invernadero vertical industrial multi-rack para analítica comercial.
3. **Persistencia Híbrida + Procesamiento Edge:**
   * **Edge (`ESP32`):** Cálculo local DPV (Tetens) y corte determinista de bomba (`< 20%`) sin internet ni LLM.
   * **Persistencia (`backend/app/db.py`):** **Supabase Cloud (PostgreSQL vía PostgREST HTTPS)** con fallback automático a **SQLite local** (`backend/agrosense.db`).

---

## 2. Comandos Oficiales de Ejecución, Compilación, Pruebas y CLI

Usar exactamente estos comandos desde la raíz `C:\Users\Jonathan\Desktop\AGROSENSE_AI` (PowerShell):

* **Pruebas automatizadas Backend (`pytest` sobre BD temporal aislada):**
  ```powershell
  Push-Location backend; .\.venv\Scripts\python.exe -m pytest tests/test_api.py -v; Pop-Location
  ```
* **Levantar Servidor Backend (`FastAPI` + `Uvicorn` en LAN/Hotspot):**
  ```powershell
  Push-Location backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000; Pop-Location
  ```
* **Compilar App Android Mini Torre (`ASAIapp/` -> Debug APK):**
  ```powershell
  $env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"; Push-Location ASAIapp; .\gradlew.bat assembleDebug --no-daemon; Pop-Location
  ```
* **Compilar App Android Orquídeas (`OrquideasApp/` -> Debug APK):**
  ```powershell
  $env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"; $env:ANDROID_HOME = "C:\Users\Jonathan\AppData\Local\Android\Sdk"; Push-Location OrquideasApp; .\gradlew.bat assembleDebug --no-daemon; Pop-Location
  ```
* **Firmware ESP32 (`firmware/esp32_asai_mqtt/esp32_asai_mqtt.ino`):** Placa `ESP32 Dev Module` (`115200` baudios). Librerías: `PubSubClient`, `DHT sensor library`, `Adafruit BME280/BMP280`, `ESP32Servo`, `Stepper` (`firmware/esp32_asai_mqtt/libraries.txt`).

### Herramientas CLI del Proyecto (0 Tokens de Exploración)
```powershell
# Snapshot compacto de rutas, endpoints, tests, Android, firmware y specs (~30 ms):
.\backend\.venv\Scripts\python.exe scripts\project_context_snapshot.py --format md

# Diagnóstico pre-vuelo (IP Wi-Fi, DeepSeek .env, MQTT, Supabase, Firewall y APK):
.\backend\.venv\Scripts\python.exe scripts\check_demo.py

# Menú todo-en-uno de puesta en marcha, apertura de Firewall puerto 8000 e instalación USB:
.\PREPARAR_Y_ENCENDER_FERIA.bat
```

---

## 3. Restricciones Técnicas y Estándares Intocables

1. **Hardware IoT (`IEI-059` — [`spec-007`](specs/spec-007-esp32-firmware.md)):**
   * **Pinout ESP32 DevKit V1:** DHT11 (`GPIO 4`), I2C BME280/BMP280 (`SDA 21 / SCL 22`), Nivel agua (`GPIO 34` ADC1 + pulso anti-electrólisis `50 ms` en `GPIO 25`), Relé Bomba (`GPIO 26`), Servo (`GPIO 18`), Motor PaP ULN2003 (`GPIO 19, 23, 5, 13` — **prohibido usar `GPIO 12`**).
   * **Seguridad física local (Fail-Safe):** Corte inmediato de bomba en `GPIO 26` si el nivel cae `< 20%`, sin depender de internet ni IA.
   * **Ciclo no bloqueante:** Usar `millis()` en `loop()` (nunca `delay(3000)`); en `home_tower_service.py`, toda llamada síncrona a Supabase desde rutas/bucle `asyncio` debe ir en hilos (`asyncio.to_thread` o endpoints `def`) para no saturar `uvicorn`.
   * **Persistencia numérica segura:** En `db.py`, evitar `val or default` para métricas reales (`0.0%` de agua debe leerse como `0.0`, nunca caer a `85.0`).
2. **Aplicación Android (`IEI-058` — [`spec-008`](specs/spec-008-android-app.md) / [`spec-009`](specs/spec-009-academic-standards-and-tools.md)):**
   * **Alcance exclusivo:** `ASAIapp/` controla únicamente `HomeTowerService`.
   * **Stack docente obligatorio:** Java puro (`CardView`, `findViewById`, `SharedPreferences`), Eclipse Paho (`MqttAsyncClient`), `LocalBroadcastManager` + `BroadcastReceiver`, `broker.emqx.io:1883` (`ASAI/*`) + HTTP (`HttpURLConnection`) configurable por IP hacia FastAPI.
   * **Android 17+ (`SDK >= 37`):** Declarar y solicitar en tiempo de ejecución `android.permission.ACCESS_LOCAL_NETWORK` (junto a `android:usesCleartextTraffic="true"` y `INTERNET`) para evitar el bloqueo silencioso de red local (`10.0.2.2` / `192.168.x.x`).
3. **Integración de Competencias II (`IEI-094` — [`spec-002`](specs/spec-002-field-greenhouse-service.md)):**
   * Cumplir RF1–RF7 con persistencia real en Supabase Cloud + respaldo SQLite.
4. **Higiene Git y Seguridad:**
   * **Prohibido** subir `backend/.env`, `*.db`, `*.apk` o credenciales Wi-Fi reales dentro de `firmware/esp32_asai_mqtt/esp32_asai_mqtt.ino` (`secrets.h` está ignorado en `.gitignore`).

---

## 4. Protocolo SDD y Regla de Consulta Previa

```text
[1. Alinear y especificar en specs/] -> [2. Planificar] -> [3. Log EN PROCESO] -> [4. Implementar] -> [5. Verificar con tests/ y Log COMPLETADO]
```
* **Consultas y auditorías:** Responder analizando sin modificar ni crear archivos de código.
* **Nuevas features o cambios de diseño:** Revisar el `spec-00X` correspondiente, señalar brechas/riesgos y **confirmar con el usuario** antes de editar código.
* **Trazabilidad:** Actualizar [`specs/PROGRESS_LOGS.md`](specs/PROGRESS_LOGS.md) al cerrar hitos verificados.

---

## 5. Escala de Ejecución en 3 Niveles (Anti-Desperdicio) y Política Dinámica de Modelos

Para conservar cuota semanal/diaria y evitar el costo de arrancar múltiples agentes cuando no aportan paralelismo real, toda tarea se clasifica en **3 niveles**:

* **Nivel 1 — Flujo Directo `Plan / Execute` (SIN `swarm` — ~80% de las tareas):**
  * *Cuándo usarlo:* Bugs puntuales, ajustes de UI/UX, endpoints acotados, documentación, refactors en `1–2` archivos, pruebas y commits.
  * *Regla:* Planificar leyendo lo mínimo indispensable y dejar que el **modelo ejecutor rápido** implemente, ejecute `pytest`/`gradlew` y haga commit sin levantar subagentes ni enjambre.
* **Nivel 2 — Subagente Único (`invoke_subagent` — ~15% de las tareas):**
  * *Cuándo usarlo:* Investigaciones amplias de solo lectura (`research`), generación de activos visuales (`image-generator`) o tareas aisladas que ensuciarían el contexto principal.
* **Nivel 3 — Enjambre (`swarm`) Multitarea Real (~5% de las tareas):**
  * *Cuándo usarlo:* **Únicamente** cuando existan **2 o más frentes pesados e independientes** con propiedad disjunta de carpetas (p. ej. `firmware/` + `ASAIapp/` + `backend/` en paralelo) o cuando el usuario invoque `/swarm` explícitamente.
  * **Prohibición:** Nunca levantar `swarm` para fixes simples, QA rutinario, bitácoras o cambios en una sola carpeta.
* **Roles Especializados (bajo demanda en Niveles 2 y 3):**
  * `architect`, `iot_firmware_engineer`, `android_engineer`, `backend_service_dev`, `frontend_ui_engineer`, `academic_compliance`, `qa_verification` (usando `workspace: "share"` para autores y `"inherit"` para verificadores).
* **Política Dinámica y a Prueba de Futuro para Modelos y Esfuerzos:**
  * Consultar `swarm(action: "models")` antes de delegar en Nivel 3 y asignar según complejidad real (sin depender de nombres históricos):
    * *Complejidad Alta (`high`):* Modelo frontera disponible para arquitectura SDD, firmware ESP32, red Android o refactors críticos.
    * *Complejidad Media (`medium` / Flash `high`):* Endpoints REST estándar, UI web/Android y auditorías contra rúbricas.
    * *Complejidad Simple (Flash `low`/`medium`):* `pytest`, `gradlew`, verificación de endpoints, `PROGRESS_LOGS.md` y commits.

---

## 6. Política de Contexto y Eficiencia de Tokens

1. **Snapshot primero:** Al iniciar sesión o explorar el proyecto, ejecutar `.\backend\.venv\Scripts\python.exe scripts\project_context_snapshot.py --format md` (~30 ms, 0 tokens de búsqueda) antes de listar carpetas manualmente.
2. **Auditoría determinista antes que LLM:** Ejecutar `pytest`, `scripts\check_demo.py`, `gradlew` o validadores HTML con Python antes de pedir análisis al modelo.
3. **Lectura acotada:** Ubicar símbolos con `rg -n` / `Select-String` y leer rangos concretos con `read_file` (`StartLine`/`EndLine`).
4. **Control de bitácora:** Mantener [`specs/PROGRESS_LOGS.md`](specs/PROGRESS_LOGS.md) en ~150 líneas activas como máximo (archivar historial antiguo en `specs/archive/PROGRESS_LOGS_HISTORICO.md` cuando supere el límite).
5. **Higiene de sesión:** Al cerrar un hito y hacer `git commit`, usar `/compact` o abrir conversación nueva apoyándose en el snapshot y `PROGRESS_LOGS.md`.

---

## 7. Mapa de Carpetas y Especificaciones (`specs/`)

```text
AGROSENSE_AI/
├── AGENTS.md                              <- Este contrato operativo SDD (v4.0)
├── PREPARAR_Y_ENCENDER_FERIA.bat          <- Menú todo-en-uno: diagnóstico, Firewall 8000, APK USB y servidor
├── INICIAR_SERVIDOR_AGROSENSE.bat         <- Lanzador directo del servidor FastAPI (--host 0.0.0.0)
├── README.md                              <- Portafolio y guía de arquitectura para GitHub
├── scripts/
│   ├── project_context_snapshot.py        <- Snapshot compacto del repo para agentes (~30 ms)
│   └── check_demo.py                      <- Pre-vuelo de red, DeepSeek, MQTT, Supabase, Firewall y APK
├── specs/
│   ├── spec-001-architecture-overview.md  <- SOA, DDL SQLite, contratos Pydantic y DPV Tetens
│   ├── spec-002-field-greenhouse-service.md <- Servicio 1: Orquídeas (IEI-094 RF1-RF7)
│   ├── spec-003-home-tower-service.md     <- Servicio 2: Mini Torre, pines y bloqueo <20%
│   ├── spec-004-vertical-farm-service.md  <- Servicio 3: Invernadero Vertical Industrial
│   ├── spec-005-frontend-adaptive-hub.md  <- Frontend adaptativo (index.html + Chart.js)
│   ├── spec-006-ai-and-simulation.md      <- Motor JEV determinista, simulador y chat DeepSeek
│   ├── spec-007-esp32-firmware.md         <- Firmware ESP32 DevKit V1 + MQTT + Wokwi
│   ├── spec-008-android-app.md            <- App Android ASAIapp (Java + Paho + HTTP IA)
│   ├── spec-009-academic-standards-and-tools.md <- Pautas docentes IEI-058 / IEI-059 / IEI-094
│   └── PROGRESS_LOGS.md                   <- Matriz de cumplimiento y bitácora SDD verificada
├── backend/                               <- FastAPI + Supabase/SQLite + MQTT Bridge + pytest
├── ASAIapp/                               <- App Android Servicio 2 (Java + Paho MQTT + HTTP IA/Chat)
├── OrquideasApp/                          <- App Android Servicio 1 (Java + Retrofit HTTP)
└── firmware/                              <- Sketches ESP32 (hardware real y Wokwi)
```
