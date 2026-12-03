# AgroSense AI (ASAI) — Plataforma Ciberfísica Hidropónica Modular e IA Agronómica

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![ESP32](https://img.shields.io/badge/ESP32-IoT%20%2B%20MQTT-E7352C?logo=espressif&logoColor=white)
![Android](https://img.shields.io/badge/Android-Java%20%2B%20Paho%20MQTT%20%2B%20IA-3DDC84?logo=android&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-PostgreSQL%20%2B%20SQLite-3ECF8E?logo=supabase&logoColor=white)
![DeepSeek](https://img.shields.io/badge/DeepSeek-IA%20Agron%C3%B3mica-0EA5E9)
![Pytest](https://img.shields.io/badge/Tests-15%20passed-10B981?logo=pytest&logoColor=white)
![SDD](https://img.shields.io/badge/Metodolog%C3%ADa-Spec--Driven%20Development-6366F1)
![License](https://img.shields.io/badge/License-MIT-blue)

**AgroSense AI (ASAI)** es una plataforma ciberfísica e inteligente para monitoreo y automatización de cultivos hidropónicos modulares. Combina **hardware IoT ESP32** (DHT11, BME280/BMP280, sensor resistivo de nivel y relé de bomba 5V), mensajería asíncrona **MQTT**, backend modular en **FastAPI**, persistencia híbrida **Supabase Cloud (PostgreSQL) + respaldo local SQLite**, asistente e informes agronómicos con **DeepSeek IA**, consola web SaaS Multi-Torre (`Chart.js`) y aplicación móvil nativa **Android** (`ASAIapp`).

---

## Arquitectura Híbrida del Sistema (Broker MQTT + SOA + Edge)

La solución combina tres patrones complementarios desacoplados según latencia, seguridad física y escalabilidad:

1. **Patrón Broker (MQTT QoS 0 vía `broker.emqx.io:1883`):** Desacopla los sensores/actuadores del `ESP32` de los clientes (`ASAIapp` y puente backend `mqtt_bridge.py`). La app móvil mantiene telemetría en vivo y control directo de la bomba incluso si el servidor web local se detiene.
2. **Arquitectura Orientada a Servicios (SOA Tri-Servicio en `FastAPI`):**
   * **`HomeTowerService`** ([`backend/app/routers/home_tower_service.py`](backend/app/routers/home_tower_service.py) · [`ASAIapp/`](ASAIapp) · [`firmware/`](firmware)): Consola principal para **Torre 01 / Celda 01**, control manual y cíclico en segundos (`/cycle-timer`), informes agronómicos generados con IA (`/ai-report`, `/profile`) y chat contextual con métricas de tokens (`/api/v1/chat/farm`).
   * **`AgroFieldService`** ([`backend/app/routers/field_service.py`](backend/app/routers/field_service.py) · [`OrquideasApp/`](OrquideasApp)): Invernadero de Orquídeas (`80% HR`, `18–24 °C`), calendario semanal `L–D`, notificaciones, diagnóstico Wi-Fi/BT y simulación Wokwi.
   * **`VerticalFarmService`** ([`backend/app/routers/vertical_farm_service.py`](backend/app/routers/vertical_farm_service.py)): Visión industrial multi-rack y analítica agregada.
3. **Procesamiento Edge Determinista (ESP32):** Cálculo fisiológico de DPV (fórmula de Tetens) y protección local anti-cavitación (`< 20%`) directamente en microcontrolador sin depender de internet ni de modelos LLM.

```mermaid
flowchart LR
    IOT["ESP32 DevKit V1 / Wokwi<br/>(DHT11 + BME280 + Nivel + Relé 5V)"] <-->|MQTT QoS 0| BROKER["Broker MQTT<br/>broker.emqx.io:1883"]
    BROKER <-->|paho-mqtt Bridge| API["Backend FastAPI<br/>(Servicios SOA + asyncio)"]
    BROKER <-->|MqttAsyncClient| APP1["App Android<br/>ASAIapp (Java)"]
    APP1 <-->|HTTP REST / LAN IP| API
    API -->|HTTPS PostgREST| SB["Supabase Cloud<br/>(PostgreSQL)"]
    API -.->|Fallback automático| SQLITE["SQLite Local<br/>(agrosense.db)"]
    API -->|HTTPS API| AI["DeepSeek IA / Wikipedia<br/>(Informes y Chat + Tokens)"]
    API <-->|REST JSON / Polling 5s| WEB["Dashboard Web Multi-Torre<br/>(Tailwind + Chart.js)"]
    API <-->|Retrofit HTTP| APP2["App Android<br/>OrquideasApp (Java)"]
```

---

## Decisiones Clave de Ingeniería

- **Seguridad física determinista antes que IA:** El firmware en [`firmware/esp32_asai_mqtt/esp32_asai_mqtt.ino`](firmware/esp32_asai_mqtt/esp32_asai_mqtt.ino) corta la bomba (`GPIO 26`) de forma inmediata si el estanque cae bajo `20%` y aplica pulso anti-electrólisis de `50 ms` en `GPIO 25` antes de leer `GPIO 34`.
- **Lectura segura y servidor no bloqueante:** [`backend/app/db.py`](backend/app/db.py) preserva valores numéricos reales (incluyendo `0.0%` de estanque sin caer falsamente en valores por defecto) y [`backend/app/routers/home_tower_service.py`](backend/app/routers/home_tower_service.py) descarga consultas síncronas a Supabase mediante `asyncio.to_thread` / endpoints síncronos en threadpool para mantener `uvicorn` libre de bloqueos.
- **Compatibilidad Android 17+ (`ACCESS_LOCAL_NETWORK`):** [`ASAIapp/`](ASAIapp) solicita en tiempo de ejecución el permiso de red local introducido en Android 17 junto a configuración dinámica de IP del servidor (`SharedPreferences`) y *debounce* de alertas críticas.
- **IA Agronómica conectada a telemetría real:** Al seleccionar o escribir cualquier cultivo, la IA evalúa los sensores actuales de `Celda 01`, propone parámetros óptimos (Temperatura, HR, DPV, pH, EC), reporta consumo exacto de tokens (`prompt` / `completion`) y permite aplicar el perfil de forma persistente en un clic.
- **Pruebas automatizadas aisladas (`15 passed`):** [`backend/tests/test_api.py`](backend/tests/test_api.py) valida reglas de seguridad, MQTT bridge, historial, ciclos en segundos, informes IA y adaptador Supabase mockeado sobre SQLite temporal.

---

## Metodología Spec-Driven Development (SDD) y Gobernanza Agéntica

Este repositorio documenta todo su ciclo de ingeniería bajo **SDD**, trazable para revisión técnica:

- **Contrato Operativo ([`AGENTS.md`](AGENTS.md)):** Define límites SOA, restricciones de hardware/Android inmutables, flujo de alineación previa, escala de ejecución agéntica en 3 niveles anti-desperdicio de tokens y política de contexto.
- **Especificaciones Técnicas ([`specs/`](specs)):** Contratos detallados `spec-001` a `spec-009` (esquema SQL/Pydantic, DPV Tetens, pinout ESP32, arquitectura Android y estándares).
- **Bitácora Verificada ([`specs/PROGRESS_LOGS.md`](specs/PROGRESS_LOGS.md)):** Registro cronológico auditable de cada hito, prueba ejecutada y estado de cumplimiento.
- **Herramientas CLI de Contexto y Operación ([`scripts/`](scripts)):** [`scripts/project_context_snapshot.py`](scripts/project_context_snapshot.py) genera un mapa compacto del repositorio en ~30 ms (`--format md`), y [`scripts/check_demo.py`](scripts/check_demo.py) verifica en un paso IP local, DeepSeek, MQTT, Supabase, Firewall y APK.

---

## Demostración Visual y Simulación IoT

* **Simulación Wokwi en vivo (Invernadero de Orquídeas):** [Abrir circuito ESP32 + DHT22 + Relé en Wokwi](https://wokwi.com/projects/481413419177388033)

<p align="center">
  <img src="docs/assets/dashboard-orquideas-alertas.png" alt="Dashboard AgroSense AI - Métricas y Alertas" width="49%" />
  <img src="docs/assets/dashboard-calendario-grafico.png" alt="Calendario Semanal, Histórico Supabase y Chart.js" width="49%" />
</p>
<p align="center">
  <img src="docs/assets/simulacion-wokwi-esp32.png" alt="Simulación Wokwi ESP32 enviando telemetría MQTT" width="75%" />
</p>

---

## Inicio Rápido

### 1. Configurar variables de entorno
Copia [`backend/.env.example`](backend/.env.example) como `backend/.env` (excluido en `.gitignore`):

```powershell
Copy-Item backend\.env.example backend\.env
```

> Si dejas `SUPABASE_URL`, `SUPABASE_KEY` o `LLM_API_KEY` vacíos, el backend opera igualmente con **SQLite local** y **motor agronómico local + consulta botánica web**.

### 2. Lanzador de un clic en Windows (Recomendado)
Ejecuta [`PREPARAR_Y_ENCENDER_FERIA.bat`](PREPARAR_Y_ENCENDER_FERIA.bat) para correr el diagnóstico previo ([`scripts/check_demo.py`](scripts/check_demo.py)), abrir el puerto `8000` en Firewall si hace falta, instalar el APK por USB o levantar el servidor FastAPI con la IP lista en el portapapeles.

### 3. Levantamiento manual y suite de pruebas (`pytest`)

```powershell
# Levantar servidor FastAPI (accesible por celulares en el mismo Wi-Fi)
Push-Location backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000; Pop-Location

# Ejecutar pruebas automatizadas (esperado: 15 passed)
Push-Location backend; .\.venv\Scripts\python.exe -m pytest tests/test_api.py -v; Pop-Location
```

- **Dashboard Web:** `http://localhost:8000`
- **Swagger API:** `http://localhost:8000/docs`

---

## Estructura del Proyecto

```text
AGROSENSE_AI/
├── AGENTS.md                              # Contrato operativo SDD (v4.0) y gobernanza agéntica
├── PREPARAR_Y_ENCENDER_FERIA.bat          # Menú de diagnóstico, Firewall 8000, APK USB y servidor
├── INICIAR_SERVIDOR_AGROSENSE.bat         # Lanzador rápido FastAPI (--host 0.0.0.0)
├── scripts/
│   ├── project_context_snapshot.py        # Snapshot compacto del repo para agentes (~30 ms)
│   └── check_demo.py                      # Verificación pre-vuelo de red, DeepSeek, MQTT y BD
├── backend/
│   ├── app/
│   │   ├── main.py                        # FastAPI, chat botánico con tokens y ciclo de vida MQTT
│   │   ├── config.py                      # Carga de variables de entorno (.env)
│   │   ├── db.py                          # Adaptador híbrido Supabase Cloud (PostgREST) + SQLite
│   │   ├── mqtt_bridge.py                 # Puente MQTT bidireccional (EMQX)
│   │   ├── database_schema_supabase.sql   # Esquema PostgreSQL para Supabase
│   │   ├── routers/                       # Servicios SOA: home_tower, field, vertical_farm
│   │   └── templates/index.html           # Consola Web Multi-Torre botánica (Chart.js + SVG)
│   ├── tests/test_api.py                  # Suite automatizada pytest (15 pruebas)
│   ├── .env.example                       # Plantilla segura sin credenciales
│   └── requirements.txt
├── firmware/
│   ├── esp32_asai_mqtt/                   # Firmware ESP32 DevKit V1 (Mini Torre Celda 01)
│   └── wokwi_orquideas_mqtt/              # Firmware ESP32 + DHT22 + Relé (Simulación Orquídeas)
├── ASAIapp/                               # App Android Java + Eclipse Paho MQTT + IA/Chat HTTP
├── OrquideasApp/                          # App Android Java + Retrofit HTTP (Orquídeas)
├── docs/assets/                           # Capturas del dashboard y simulación
├── specs/                                 # Especificaciones spec-001..009 y PROGRESS_LOGS.md
├── SECURITY.md                            # Política de secretos y roadmap de seguridad
└── LICENSE                                # Licencia MIT
```

---

## Seguridad y Hoja de Ruta a Producción

- **Estado actual (MVP demostrativo):**
  - Credenciales de Supabase y DeepSeek aisladas en `backend/.env` local (nunca versionadas en Git).
  - Broker MQTT público (`broker.emqx.io:1883`) para interoperabilidad en laboratorio y Wokwi.
- **Evolución planificada a producción:**
  1. Migrar enlace IoT a **MQTT sobre TLS (`8883`)** con credenciales por dispositivo y ACL por tópico.
  2. Activar **Row Level Security (RLS)** en Supabase PostgreSQL y rotación de llaves.
  3. Añadir autenticación **JWT / OAuth2**, *rate limiting* en FastAPI y pipeline **CI (`pytest` + Gradle)** en GitHub Actions.

Más detalles en [`SECURITY.md`](SECURITY.md).

---

## Equipo y Licencia

- **Jonathan Seguel** — Arquitectura Híbrida SOA/MQTT, Backend FastAPI, Integración Supabase Cloud, IA Agronómica (DeepSeek), Dashboard Web Multi-Torre y App Android (`ASAIapp`).
- **Miguel Torres** — Firmware ESP32, integración de sensores y actuadores IoT.
- **Marcos Bustos** — Cliente móvil Android (`OrquideasApp`).

Distribuido bajo licencia **[MIT](LICENSE)**.
