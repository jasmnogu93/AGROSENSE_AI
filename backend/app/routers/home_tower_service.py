# ==============================================================================
# AGROSENSE AI — SERVICIO DE CELDA HIDROPÓNICA MODULAR (CELDA 01)
# ==============================================================================
# Propósito: Monitoreo y Automatización Hidropónica Modular en Tiempo Real
# ==============================================================================

import asyncio
import json
import re
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import db
from app.config import settings
from app.mqtt_bridge import mqtt_bridge

router = APIRouter()

# Comparte el identificador de hardware físico con main.py y el ESP32 ('celda-01')
MODULE_ID = "celda-01"

HOME_TOWER_PROFILE = {
    "especie": "Frutilla Hidropónica (Fragaria x ananassa)",
    "variedad": "Albion / San Andreas",
    "sistema": "Mini Torre Vertical NFT / Ambiente Cerrado",
    "temp_optima_min": 18.0,
    "temp_optima_max": 24.0,
    "humedad_optima_min": 55.0,
    "humedad_optima_max": 75.0,
    "dpv_optimo_min_kpa": 0.8,
    "dpv_optimo_max_kpa": 1.2,
    "ph_rango": "5.5 - 6.2",
    "ec_rango": "1.2 - 1.8 mS/cm",
    "nivel_estanque_min_seguro": 20.0,
}

CROP_CATALOG: List[Dict[str, Any]] = [
    {
        "especie": "Frutilla Hidropónica (Fragaria x ananassa)",
        "wiki_query": "Fragaria",
        "variedad": "Albion / San Andreas",
        "temp_min": 18.0,
        "temp_max": 24.0,
        "humidity_min": 55.0,
        "humidity_max": 75.0,
        "dpv_min": 0.8,
        "dpv_max": 1.2,
        "ph_range": "5.5 - 6.2",
        "ec_range": "1.2 - 1.8 mS/cm",
        "interval_hours": 2,
        "duration_minutes": 15,
        "summary": "Cultivo de fruto compacto ideal para torres verticales en interior; requiere buena oxigenación radicular y evitar exceso de humedad en floración.",
        "care_tips": [
            "Mantener la solución nutritiva entre 18 °C y 22 °C para evitar hongos en raíz.",
            "No superar 75% de humedad relativa durante floración para prevenir botrytis.",
            "Revisar el nivel del estanque (> 20%) antes de cada ciclo automático de bomba.",
        ],
    },
    {
        "especie": "Lechuga Hidropónica",
        "wiki_query": "Lactuca sativa",
        "variedad": "Mantecosa / Romana",
        "temp_min": 15.0,
        "temp_max": 22.0,
        "humidity_min": 60.0,
        "humidity_max": 75.0,
        "dpv_min": 0.6,
        "dpv_max": 1.0,
        "ph_range": "5.8 - 6.2",
        "ec_range": "0.8 - 1.4 mS/cm",
        "interval_hours": 2,
        "duration_minutes": 10,
        "summary": "Hortaliza de hoja de ciclo rápido muy tolerante a ambiente cerrado. Temperaturas superiores a 24 °C pueden amargar las hojas o inducir floración.",
        "care_tips": [
            "Controlar el DPV cerca de 0.8 kPa para evitar necrosis marginal (tip-burn).",
            "Asegurar ciclos cortos y frecuentes de bomba para oxigenar las raíces.",
            "Evitar calor excesivo (> 24 °C) manteniendo circulación de aire en el recinto.",
        ],
    },
    {
        "especie": "Albahaca",
        "wiki_query": "Ocimum basilicum",
        "variedad": "Genovesa",
        "temp_min": 20.0,
        "temp_max": 27.0,
        "humidity_min": 60.0,
        "humidity_max": 80.0,
        "dpv_min": 0.7,
        "dpv_max": 1.1,
        "ph_range": "5.5 - 6.5",
        "ec_range": "1.0 - 1.6 mS/cm",
        "interval_hours": 2,
        "duration_minutes": 12,
        "summary": "Aromática de crecimiento vigoroso en torres domésticas; prefiere temperaturas cálidas y buena luz para concentrar aceites esenciales.",
        "care_tips": [
            "Evitar temperaturas menores a 15 °C porque detienen su crecimiento y oscurecen las hojas.",
            "Podar puntas florales apenas aparezcan para estimular ramificación lateral.",
            "Mantener el estanque limpio y oxigenado con recirculación cada 2 horas.",
        ],
    },
    {
        "especie": "Menta",
        "wiki_query": "Mentha",
        "variedad": "Menta Piperita / Hierbabuena",
        "temp_min": 16.0,
        "temp_max": 24.0,
        "humidity_min": 60.0,
        "humidity_max": 80.0,
        "dpv_min": 0.6,
        "dpv_max": 1.0,
        "ph_range": "6.0 - 6.8",
        "ec_range": "1.2 - 1.8 mS/cm",
        "interval_hours": 2,
        "duration_minutes": 12,
        "summary": "Planta resistente y adaptable a hidroponía cerrada con humedad moderada-alta y demanda continua de hidratación radicular.",
        "care_tips": [
            "Controlar estolones y raíces para que no obstruyan el retorno del tubo vertical.",
            "Mantener humedad ambiental estable entre 60% y 80% para hojas tiernas.",
            "Renovar parcialmente la solución cada 10 a 14 días.",
        ],
    },
    {
        "especie": "Espinaca",
        "wiki_query": "Spinacia oleracea",
        "variedad": "Baby Leaf",
        "temp_min": 12.0,
        "temp_max": 20.0,
        "humidity_min": 60.0,
        "humidity_max": 75.0,
        "dpv_min": 0.6,
        "dpv_max": 0.9,
        "ph_range": "6.0 - 6.5",
        "ec_range": "1.5 - 2.0 mS/cm",
        "interval_hours": 3,
        "duration_minutes": 10,
        "summary": "Cultivo de clima fresco ideal para interior templado; requiere solución rica en nitrógeno y evitar alzas térmicas sostenidas.",
        "care_tips": [
            "Mantener temperatura por debajo de 22 °C para evitar espigado prematuro.",
            "Priorizar agua bien oxigenada porque sus raíces son sensibles al encharcamiento cálido.",
            "Vigilar que el nivel de estanque se mantenga sobre el 25% para estabilidad térmica.",
        ],
    },
    {
        "especie": "Tomate Cherry",
        "wiki_query": "Solanum lycopersicum",
        "variedad": "Cherry Determinado",
        "temp_min": 20.0,
        "temp_max": 26.0,
        "humidity_min": 60.0,
        "humidity_max": 75.0,
        "dpv_min": 0.8,
        "dpv_max": 1.2,
        "ph_range": "5.8 - 6.3",
        "ec_range": "2.0 - 3.0 mS/cm",
        "interval_hours": 1,
        "duration_minutes": 15,
        "summary": "Cultivo exigente en nutrientes y luz; en ambiente cerrado necesita control fino de DPV para asegurar cuaje de flores y evitar hongos.",
        "care_tips": [
            "Aumentar frecuencia de bomba en etapa de fructificación por mayor consumo hídrico.",
            "No dejar que la humedad nocturna supere 80% para prevenir hongos foliares.",
            "Usar tutores livianos si se cultiva variedad de porte medio en la torre.",
        ],
    },
    {
        "especie": "Cilantro",
        "wiki_query": "Coriandrum sativum",
        "variedad": "Común",
        "temp_min": 15.0,
        "temp_max": 22.0,
        "humidity_min": 55.0,
        "humidity_max": 70.0,
        "dpv_min": 0.7,
        "dpv_max": 1.1,
        "ph_range": "6.0 - 6.5",
        "ec_range": "1.2 - 1.6 mS/cm",
        "interval_hours": 2,
        "duration_minutes": 10,
        "summary": "Hierba aromática sensible al calor excesivo; en ambiente controlado rinde cosechas escalonadas si se mantiene bajo 23 °C.",
        "care_tips": [
            "Evitar picos de calor sobre 24 °C que aceleran la floración y detienen hojas nuevas.",
            "Mantener humedad moderada (55% - 70%) con buena ventilación pasiva.",
            "Evitar mojar en exceso el follaje durante riegos.",
        ],
    },
    {
        "especie": "Orquídea Phalaenopsis",
        "wiki_query": "Phalaenopsis",
        "variedad": "Invernadero Cerrado",
        "temp_min": 18.0,
        "temp_max": 24.0,
        "humidity_min": 75.0,
        "humidity_max": 85.0,
        "dpv_min": 0.5,
        "dpv_max": 0.9,
        "ph_range": "5.5 - 6.0",
        "ec_range": "0.5 - 0.8 mS/cm",
        "interval_hours": 12,
        "duration_minutes": 10,
        "summary": "Especie epífita tropical que demanda alta humedad ambiental (cercana al 80%), riegos espaciados y baja concentración de sales.",
        "care_tips": [
            "Espaciar riegos (cada 12 a 24 h) para permitir aireación entre ciclos.",
            "Mantener humedad relativa alta (75% - 85%) y temperatura estable 18 - 24 °C.",
            "Usar conductividad eléctrica baja para no quemar raíces aéreas.",
        ],
    },
]


class RecirculationUpdate(BaseModel):
    interval_hours: int = Field(..., ge=1, le=24, description="Frecuencia en horas entre riegos")
    duration_minutes: int = Field(..., ge=1, le=120, description="Duración de bombeo en minutos")


class ActuatorCommandInput(BaseModel):
    target: str = Field(..., description="bomba_agua | servo_ventilacion | motor_nutrientes")
    action: str = Field(..., description="ON | OFF | SET_ANGLE | DISPENSE_STEPS")
    parameter_value: Optional[float] = Field(default=0.0)
    triggered_by: str = Field(default="ANDROID_APP")


class CropReportRequest(BaseModel):
    crop_name: str = Field(..., min_length=2, max_length=100, description="Nombre del cultivo a evaluar")


class ApplyCropProfileRequest(BaseModel):
    especie: str = Field(..., min_length=2, max_length=100)
    variedad: str = Field(default="Adaptada a ambiente cerrado", max_length=100)
    temp_min: float = Field(..., ge=5.0, le=45.0)
    temp_max: float = Field(..., ge=5.0, le=45.0)
    humidity_min: float = Field(..., ge=20.0, le=99.0)
    humidity_max: float = Field(..., ge=20.0, le=99.0)
    dpv_min: float = Field(default=0.6, ge=0.1, le=3.5)
    dpv_max: float = Field(default=1.2, ge=0.1, le=3.5)
    ph_range: str = Field(default="5.5 - 6.5", max_length=40)
    ec_range: str = Field(default="1.2 - 1.8 mS/cm", max_length=40)
    interval_hours: int = Field(default=2, ge=1, le=24)
    duration_minutes: int = Field(default=15, ge=1, le=120)


class HomeCycleTimerConfig(BaseModel):
    enabled: bool = Field(..., description="Activa o detiene el ciclo automático en segundos")
    interval_seconds: int = Field(default=20, ge=5, le=86400, description="Cada cuántos segundos encender la bomba")
    duration_seconds: int = Field(default=10, ge=2, le=3600, description="Cuántos segundos permanece encendida")


_home_cycle_runtime: Dict[str, Any] = {
    "enabled": False,
    "interval_seconds": 20,
    "duration_seconds": 10,
    "auto_off_at": None,
    "next_cycle_at": None,
    "last_event": "Ciclo automático en espera.",
}
_home_scheduler_task: Optional[asyncio.Task] = None


def _get_home_cycle_status() -> Dict[str, Any]:
    now_m = time.monotonic()
    auto_off = _home_cycle_runtime.get("auto_off_at")
    next_at = _home_cycle_runtime.get("next_cycle_at")
    rem_on = max(0, int(round(auto_off - now_m))) if auto_off is not None and auto_off > now_m else 0
    next_in = max(0, int(round(next_at - now_m))) if _home_cycle_runtime["enabled"] and next_at is not None and next_at > now_m else 0
    return {
        "enabled": bool(_home_cycle_runtime["enabled"]),
        "interval_seconds": int(_home_cycle_runtime["interval_seconds"]),
        "duration_seconds": int(_home_cycle_runtime["duration_seconds"]),
        "remaining_on_seconds": rem_on,
        "next_cycle_in_seconds": next_in,
        "last_event": _home_cycle_runtime["last_event"],
    }


async def _home_tower_scheduler_loop() -> None:
    """Evalúa cada 0.5 s el temporizador de recirculación en segundos de la Celda 01."""
    while True:
        try:
            await asyncio.sleep(0.5)
            if not _home_cycle_runtime["enabled"] and _home_cycle_runtime.get("auto_off_at") is None:
                continue

            now_m = time.monotonic()
            state = await asyncio.to_thread(db.load_module_state, MODULE_ID)
            level = float(state["reservoir_level_percent"])

            if level < float(HOME_TOWER_PROFILE["nivel_estanque_min_seguro"]) and (
                state["pump_active"] or _home_cycle_runtime.get("auto_off_at") is not None
            ):
                _home_cycle_runtime["auto_off_at"] = None
                await asyncio.to_thread(
                    apply_actuator_command_persistent,
                    MODULE_ID, "bomba_agua", "OFF", 0, "SEGURIDAD_CAVITACION", enforce_cavitation_lock=False,
                )
                mqtt_bridge.publish_actuator_command("bomba_agua", "OFF", 0)
                _home_cycle_runtime["last_event"] = f"Corte automático por nivel crítico ({level:.1f}% < 20%)."
                continue

            auto_off = _home_cycle_runtime.get("auto_off_at")
            if auto_off is not None and now_m >= auto_off:
                _home_cycle_runtime["auto_off_at"] = None
                await asyncio.to_thread(
                    apply_actuator_command_persistent,
                    MODULE_ID, "bomba_agua", "OFF", 0, "CICLO_FIN_PULSO", enforce_cavitation_lock=False,
                )
                mqtt_bridge.publish_actuator_command("bomba_agua", "OFF", 0)
                _home_cycle_runtime["last_event"] = "Pulso completado: bomba apagada en espera del próximo ciclo."

            if _home_cycle_runtime["enabled"]:
                next_at = _home_cycle_runtime.get("next_cycle_at")
                if next_at is None or now_m >= next_at:
                    dur = int(_home_cycle_runtime["duration_seconds"])
                    itv = int(_home_cycle_runtime["interval_seconds"])
                    if level >= float(HOME_TOWER_PROFILE["nivel_estanque_min_seguro"]):
                        await asyncio.to_thread(
                            apply_actuator_command_persistent,
                            MODULE_ID, "bomba_agua", "ON", dur, "CICLO_AUTOMATICO", enforce_cavitation_lock=True,
                        )
                        mqtt_bridge.publish_actuator_command("bomba_agua", "ON", dur)
                        _home_cycle_runtime["auto_off_at"] = now_m + dur
                        _home_cycle_runtime["last_event"] = f"Bombeando {dur}s (intervalo cada {itv}s)."
                    else:
                        _home_cycle_runtime["last_event"] = f"Ciclo pausado por nivel bajo ({level:.1f}% < 20%)."
                    _home_cycle_runtime["next_cycle_at"] = now_m + itv
        except asyncio.CancelledError:
            break
        except Exception:
            pass


def start_home_tower_scheduler() -> None:
    global _home_scheduler_task
    if not settings.MQTT_ENABLED:
        return
    if _home_scheduler_task is None or _home_scheduler_task.done():
        _home_scheduler_task = asyncio.create_task(_home_tower_scheduler_loop())


async def stop_home_tower_scheduler() -> None:
    global _home_scheduler_task
    if _home_scheduler_task is not None and not _home_scheduler_task.done():
        _home_scheduler_task.cancel()
        try:
            await _home_scheduler_task
        except asyncio.CancelledError:
            pass
    _home_scheduler_task = None


def get_active_home_tower_profile() -> Dict[str, Any]:
    """Obtiene el perfil activo del cultivo guardado en BD (o Frutilla por defecto)."""
    return db.load_crop_profile(MODULE_ID, HOME_TOWER_PROFILE)


def get_home_tower_dashboard_data() -> Dict[str, Any]:
    """Lee el estado persistido de la Celda 01 para el dashboard."""
    state = db.load_module_state(MODULE_ID)
    sched = db.load_schedule(MODULE_ID)
    prof = get_active_home_tower_profile()
    ext_temp = state.get("ext_temperature")
    ext_hum = state.get("ext_humidity")
    return {
        "profile": prof,
        "crop_catalog": CROP_CATALOG,
        "cycle_timer": _get_home_cycle_status(),
        "state": {
            "module_id": MODULE_ID,
            "name": "AgroSense AI — Celda 01",
            "location": "Torre Hidropónica Modular — Celda 01",
            "air_temperature": state["air_temperature"],
            "air_humidity": state["air_humidity"],
            "barometric_pressure_hpa": state["barometric_pressure_hpa"],
            "reservoir_level_percent": state["reservoir_level_percent"],
            "dpv_kpa": state["vpd_kpa"],
            "pump_active": state["pump_active"],
            "vent_servo_angle": state["vent_servo_angle"],
            "nutrient_dosing_steps": state["stepper_dosing_steps"],
            "recirculation_interval_hours": sched["interval_hours"],
            "recirculation_duration_minutes": sched["duration_minutes"],
            "last_cycle_timestamp": state["timestamp"],
            "exterior_temperature_c": ext_temp,
            "exterior_humidity_pct": ext_hum,
        },
        "telemetry": {
            "temperature_c": state["air_temperature"],
            "humidity_pct": state["air_humidity"],
            "pressure_hpa": state["barometric_pressure_hpa"],
            "reservoir_level_pct": state["reservoir_level_percent"],
            "dpv_kpa": state["vpd_kpa"],
            "exterior_temperature_c": ext_temp,
            "exterior_humidity_pct": ext_hum,
        },
        "mqtt": mqtt_bridge.get_status(),
    }


def apply_actuator_command_persistent(
    module_id: str,
    target: str,
    action: str,
    parameter_value: Optional[float],
    triggered_by: str,
    enforce_cavitation_lock: bool = True,
) -> Dict[str, Any]:
    """Ejecuta un comando de actuador aplicando seguridad anti-cavitación y persistencia SQLite."""
    state = db.load_module_state(module_id)
    updates: Dict[str, Any] = {}
    act_upper = action.upper()

    if target == "bomba_agua":
        if act_upper == "ON":
            if enforce_cavitation_lock and state["reservoir_level_percent"] < HOME_TOWER_PROFILE["nivel_estanque_min_seguro"]:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"COMANDO RECHAZADO: Estanque en nivel crítico "
                        f"({state['reservoir_level_percent']:.1f}% < 20.0%). "
                        f"Bomba bloqueada por seguridad para evitar quemar el motor."
                    ),
                )
            updates["pump_active"] = True
        elif act_upper == "OFF":
            updates["pump_active"] = False
    elif target == "servo_ventilacion":
        angle = max(0, min(180, int(parameter_value or 0)))
        updates["vent_servo_angle"] = angle
    elif target == "motor_nutrientes":
        steps = max(0, int(parameter_value or 0))
        updates["stepper_dosing_steps"] = state["stepper_dosing_steps"] + steps
    else:
        raise HTTPException(status_code=400, detail=f"Actuador '{target}' no reconocido.")

    new_state = db.save_module_state(module_id, **updates)
    db.insert_command_audit(module_id, target, action, parameter_value, triggered_by)
    db.insert_telemetry(
        module_id=module_id,
        temp=new_state["air_temperature"],
        humidity=new_state["air_humidity"],
        pressure=new_state["barometric_pressure_hpa"],
        vpd=new_state["vpd_kpa"],
        level=new_state["reservoir_level_percent"],
        pump_active=new_state["pump_active"],
        servo_angle=new_state["vent_servo_angle"],
        steps=new_state["stepper_dosing_steps"],
        origen=triggered_by,
    )
    return new_state


# ==============================================================================
# ENDPOINTS REST: HOMETOWER SERVICE
# ==============================================================================

@router.get("/status")
def get_home_tower_status():
    """Retorna el estado integral persistido de la mini torre domiciliaria."""
    data = get_home_tower_dashboard_data()
    st = data["state"]
    prof = data["profile"]
    next_cycle = datetime.now() + timedelta(hours=st["recirculation_interval_hours"])
    level = st["reservoir_level_percent"]
    min_safe = float(prof.get("nivel_estanque_min_seguro", 20.0))
    cavitacion_risk = level < min_safe

    return {
        "service": "AgroSense AI — Control Hidropónico Modular",
        "project": "Plataforma AgroSense AI • Celda 01",
        "profile": prof,
        "cycle_timer": _get_home_cycle_status(),
        "tower_info": {
            "module_id": st["module_id"],
            "name": st["name"],
            "crop": prof["especie"],
        },
        "telemetry": {
            "temperature_c": st["air_temperature"],
            "humidity_pct": st["air_humidity"],
            "pressure_hpa": st["barometric_pressure_hpa"],
            "reservoir_level_pct": level,
            "dpv_kpa": st["dpv_kpa"],
            "exterior_temperature_c": st.get("exterior_temperature_c"),
            "exterior_humidity_pct": st.get("exterior_humidity_pct"),
        },
        "actuators": {
            "pump_active": st["pump_active"],
            "vent_servo_angle": st["vent_servo_angle"],
            "nutrient_steps": st["nutrient_dosing_steps"],
        },
        "recirculation": {
            "interval_hours": st["recirculation_interval_hours"],
            "duration_minutes": st["recirculation_duration_minutes"],
            "next_cycle_time": next_cycle.strftime("%H:%M:%S"),
            "status": "BOMBEANDO" if st["pump_active"] else "EN_ESPERA",
        },
        "safety": {
            "status": "CRITICAL" if cavitacion_risk else "NORMAL",
            "pump_allowed": not cavitacion_risk,
            "message": "BLOQUEO ANTI-CAVITACIÓN: Nivel crítico (<20%). Bomba protegida." if cavitacion_risk else "Nivel de solución óptimo.",
        },
        "mqtt": mqtt_bridge.get_status(),
    }


@router.post("/recirculation")
def update_recirculation_params(data: RecirculationUpdate):
    """Configura y persiste los ciclos periódicos de recirculación en SQLite."""
    saved = db.save_schedule(
        MODULE_ID,
        duration_minutes=data.duration_minutes,
        interval_hours=data.interval_hours,
    )
    next_cycle = datetime.now() + timedelta(hours=saved["interval_hours"])
    return {
        "status": "success",
        "message": f"Ciclo de mini torre actualizado: cada {saved['interval_hours']}h durante {saved['duration_minutes']} min.",
        "interval_hours": saved["interval_hours"],
        "duration_minutes": saved["duration_minutes"],
        "next_cycle_time": next_cycle.strftime("%H:%M:%S"),
    }


@router.post("/actuators/command")
def execute_actuator_command(cmd: ActuatorCommandInput):
    """Envía comando a los actuadores físicos de la mini torre con protección anti-cavitación."""
    new_state = apply_actuator_command_persistent(
        module_id=MODULE_ID,
        target=cmd.target,
        action=cmd.action,
        parameter_value=cmd.parameter_value,
        triggered_by=cmd.triggered_by,
        enforce_cavitation_lock=True,
    )
    mqtt_published = mqtt_bridge.publish_actuator_command(
        target=cmd.target,
        action=cmd.action,
        parameter_value=cmd.parameter_value,
    )
    return {
        "status": "success",
        "actuator": cmd.target,
        "action": cmd.action,
        "parameter_value": cmd.parameter_value,
        "triggered_by": cmd.triggered_by,
        "pump_active": new_state["pump_active"],
        "vent_servo_angle": new_state["vent_servo_angle"],
        "stepper_dosing_steps": new_state["stepper_dosing_steps"],
        "mqtt_published": bool(mqtt_published),
        "message": f"Comando '{cmd.action}' ejecutado exitosamente en {cmd.target}.",
    }


@router.post("/cycle-timer")
def configure_home_cycle_timer(cfg: HomeCycleTimerConfig):
    """Configura ciclo automático en segundos para encender y apagar la bomba en Celda 01."""
    if cfg.enabled and cfg.interval_seconds <= cfg.duration_seconds:
        raise HTTPException(
            status_code=400,
            detail="El intervalo entre encendidos debe ser mayor que la duración encendida.",
        )

    _home_cycle_runtime["interval_seconds"] = cfg.interval_seconds
    _home_cycle_runtime["duration_seconds"] = cfg.duration_seconds
    now_m = time.monotonic()

    if cfg.enabled:
        apply_actuator_command_persistent(
            MODULE_ID,
            "bomba_agua",
            "ON",
            cfg.duration_seconds,
            "CICLO_AUTOMATICO",
            enforce_cavitation_lock=True,
        )
        mqtt_published = mqtt_bridge.publish_actuator_command("bomba_agua", "ON", cfg.duration_seconds)
        _home_cycle_runtime["enabled"] = True
        _home_cycle_runtime["auto_off_at"] = now_m + cfg.duration_seconds
        _home_cycle_runtime["next_cycle_at"] = now_m + cfg.interval_seconds
        _home_cycle_runtime["last_event"] = (
            f"Ciclo activo: enciende {cfg.duration_seconds}s cada {cfg.interval_seconds}s."
        )
        msg = f"Ciclo automático iniciado: bomba encendida {cfg.duration_seconds}s cada {cfg.interval_seconds}s."
    else:
        _home_cycle_runtime["enabled"] = False
        _home_cycle_runtime["auto_off_at"] = None
        _home_cycle_runtime["next_cycle_at"] = None
        apply_actuator_command_persistent(
            MODULE_ID,
            "bomba_agua",
            "OFF",
            0,
            "CICLO_AUTOMATICO",
            enforce_cavitation_lock=False,
        )
        mqtt_published = mqtt_bridge.publish_actuator_command("bomba_agua", "OFF", 0)
        _home_cycle_runtime["last_event"] = "Ciclo automático detenido."
        msg = "Ciclo automático detenido y bomba apagada."

    return {
        "status": "success",
        "message": msg,
        "mqtt_published": bool(mqtt_published),
        "cycle_timer": _get_home_cycle_status(),
    }


@router.get("/safety-check")
def evaluate_safety():
    """Evalúa reglas ciberfísicas deterministas sobre la mini torre."""
    state = db.load_module_state(MODULE_ID)
    prof = get_active_home_tower_profile()
    level = state["reservoir_level_percent"]
    temp = state["air_temperature"]
    dpv = state["vpd_kpa"]

    if level < float(prof.get("nivel_estanque_min_seguro", 20.0)):
        return {
            "risk_level": "CRITICAL",
            "action_required": True,
            "pump_state": False,
            "servo_angle": state["vent_servo_angle"],
            "reason": f"Alerta crítica: Nivel de estanque en {level:.1f}% (< 20%). Bomba bloqueada por seguridad.",
        }
    if temp > float(prof["temp_optima_max"]) or temp < float(prof["temp_optima_min"]) or dpv > float(prof["dpv_optimo_max_kpa"]):
        return {
            "risk_level": "WARNING",
            "action_required": True,
            "pump_state": state["pump_active"],
            "servo_angle": state["vent_servo_angle"],
            "reason": f"Aviso ambiental ({prof['especie']}): Temp {temp:.1f}°C / DPV {dpv:.2f} kPa fuera del rango óptimo ({prof['temp_optima_min']}-{prof['temp_optima_max']}°C).",
        }
    return {
        "risk_level": "NORMAL",
        "action_required": False,
        "pump_state": state["pump_active"],
        "servo_angle": state["vent_servo_angle"],
        "reason": f"Condiciones fisiológicas y de estanque óptimas para {prof['especie']}.",
    }


def _find_catalog_crop(crop_name: str) -> Dict[str, Any]:
    q = crop_name.strip().lower()
    for item in CROP_CATALOG:
        esp_l = item["especie"].lower()
        if q == esp_l or q in esp_l or esp_l.split("(")[0].strip() in q:
            return dict(item)
    return {
        "especie": crop_name.strip().title(),
        "wiki_query": crop_name.strip(),
        "variedad": "Adaptada a ambiente cerrado / hidropónico",
        "temp_min": 18.0,
        "temp_max": 24.0,
        "humidity_min": 60.0,
        "humidity_max": 75.0,
        "dpv_min": 0.7,
        "dpv_max": 1.1,
        "ph_range": "5.8 - 6.4",
        "ec_range": "1.2 - 1.8 mS/cm",
        "interval_hours": 2,
        "duration_minutes": 12,
        "summary": f"Perfil agronómico balanceado para cultivo de {crop_name.strip().title()} en ambiente cerrado con recirculación periódica y monitoreo climático.",
        "care_tips": [
            "Mantener temperatura estable entre 18 °C y 24 °C evitando corrientes frías o calor directo.",
            "Supervisar humedad relativa (60% - 75%) para equilibrar transpiración y evitar hongos.",
            "Verificar que el nivel de agua supere el 20% para garantizar recirculación segura de la bomba.",
        ],
    }


async def _fetch_wikipedia_summary(query_text: str) -> Optional[str]:
    clean_q = query_text.strip().replace(" ", "_")
    url = f"https://es.wikipedia.org/api/rest_v1/page/summary/{quote(clean_q)}"
    try:
        async with httpx.AsyncClient(timeout=3.5, follow_redirects=True) as client:
            res = await client.get(url, headers={"User-Agent": "AgroSenseAI/1.0 (Educativo)"})
            if res.status_code == 200:
                data = res.json()
                extract = (data.get("extract") or "").strip()
                if extract and data.get("type") != "disambiguation":
                    return extract[:420] + ("..." if len(extract) > 420 else "")
    except Exception:
        return None
    return None


async def _try_deepseek_report(
    crop_name: str, state: Dict[str, Any], baseline: Dict[str, Any]
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, int]]]:
    api_key = settings.LLM_API_KEY.strip()
    if not api_key or api_key == "tu_api_key_aqui" or api_key.startswith("dev_local_key"):
        return None, None
    prompt = (
        f"Eres un agrónomo experto en cultivo indoor/hidropónico para la Celda 01 de una torre modular. "
        f"Genera un JSON válido (sin markdown ni texto extra) para el cultivo '{crop_name}' considerando "
        f"la lectura actual de la Celda 01: temp={state['air_temperature']}C, humedad={state['air_humidity']}%, "
        f"dpv={state['vpd_kpa']}kPa, nivel_agua={state['reservoir_level_percent']}%. "
        f"Claves exactas requeridas: summary (max 60 palabras), temp_min (float), temp_max (float), "
        f"humidity_min (float), humidity_max (float), dpv_min (float), dpv_max (float), "
        f"ph_range (str), ec_range (str), interval_hours (int 1-24), duration_minutes (int 1-60), "
        f"care_tips (lista de 3 consejos cortos en español)."
    )
    try:
        async with httpx.AsyncClient(timeout=9.0) as client:
            res = await client.post(
                f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": settings.LLM_MODEL_NAME,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                    "max_tokens": 380,
                },
            )
            if res.status_code != 200:
                return None, None
            body = res.json()
            raw_usage = body.get("usage") or {}
            token_usage = (
                {
                    "prompt_tokens": int(raw_usage.get("prompt_tokens", 0)),
                    "completion_tokens": int(raw_usage.get("completion_tokens", 0)),
                    "total_tokens": int(raw_usage.get("total_tokens", 0)),
                }
                if raw_usage
                else None
            )
            content = body["choices"][0]["message"]["content"].strip()
            match = re.search(r"\{.*\}", content, re.DOTALL)
            if not match:
                return None, token_usage
            parsed = json.loads(match.group(0))
            if "temp_min" in parsed and "temp_max" in parsed:
                return parsed, token_usage
    except Exception:
        return None, None
    return None, None


def _build_live_comparison(state: Dict[str, Any], params: Dict[str, Any]) -> Dict[str, Any]:
    temp = float(state["air_temperature"])
    hum = float(state["air_humidity"])
    dpv = float(state["vpd_kpa"])
    level = float(state["reservoir_level_percent"])

    findings: List[str] = []
    status = "OPTIMO"

    if level < 20.0:
        status = "CRITICO"
        findings.append(f"Nivel de estanque crítico ({level:.1f}% < 20%): bomba bloqueada por seguridad física.")
    else:
        findings.append(f"Nivel de agua seguro ({level:.1f}% >= 20%): bomba habilitada para operar.")

    if temp < params["temp_min"]:
        if status != "CRITICO":
            status = "ATENCION"
        findings.append(f"Temperatura actual ({temp:.1f}°C) bajo el mínimo recomendado ({params['temp_min']}°C).")
    elif temp > params["temp_max"]:
        if status != "CRITICO":
            status = "ATENCION"
        findings.append(f"Temperatura actual ({temp:.1f}°C) sobre el máximo recomendado ({params['temp_max']}°C).")
    else:
        findings.append(f"Temperatura actual ({temp:.1f}°C) dentro del rango óptimo ({params['temp_min']}-{params['temp_max']}°C).")

    if hum < params["humidity_min"] or hum > params["humidity_max"]:
        if status != "CRITICO":
            status = "ATENCION"
        findings.append(f"Humedad actual ({hum:.1f}%) fuera del rango ideal ({params['humidity_min']}-{params['humidity_max']}%).")
    else:
        findings.append(f"Humedad actual ({hum:.1f}%) en rango ideal ({params['humidity_min']}-{params['humidity_max']}%).")

    if dpv < params["dpv_min"] or dpv > params["dpv_max"]:
        findings.append(f"DPV en {dpv:.2f} kPa (meta sugerida: {params['dpv_min']}-{params['dpv_max']} kPa).")

    return {"status": status, "findings": findings}


@router.get("/history")
def get_home_tower_history(limit: int = 12):
    """Retorna lecturas históricas recientes de la Celda 01 para gráfica de tendencia."""
    records = db.get_telemetry_history(limit=limit, module_id=MODULE_ID)
    return {
        "modulo": MODULE_ID,
        "total_records": len(records),
        "history": records,
    }


@router.get("/crops")
def list_supported_crops():
    """Retorna catálogo de cultivos cerrados y el perfil activo actual."""
    return {
        "active_profile": get_active_home_tower_profile(),
        "catalog": CROP_CATALOG,
    }


@router.post("/ai-report")
async def generate_crop_ai_report(req: CropReportRequest):
    """Genera un informe agronómico estructurado para el cultivo seleccionado usando IA/Web y lecturas reales."""
    crop_name = req.crop_name.strip()
    baseline = _find_catalog_crop(crop_name)
    state = await asyncio.to_thread(db.load_module_state, MODULE_ID)

    llm_data, token_usage = await _try_deepseek_report(crop_name, state, baseline)
    source_label = "DeepSeek IA + Telemetría en Vivo"
    summary = baseline["summary"]
    care_tips = list(baseline["care_tips"])
    rec = {
        "especie": baseline["especie"],
        "variedad": baseline["variedad"],
        "temp_min": float(baseline["temp_min"]),
        "temp_max": float(baseline["temp_max"]),
        "humidity_min": float(baseline["humidity_min"]),
        "humidity_max": float(baseline["humidity_max"]),
        "dpv_min": float(baseline["dpv_min"]),
        "dpv_max": float(baseline["dpv_max"]),
        "ph_range": str(baseline["ph_range"]),
        "ec_range": str(baseline["ec_range"]),
        "interval_hours": int(baseline["interval_hours"]),
        "duration_minutes": int(baseline["duration_minutes"]),
    }

    if llm_data:
        summary = str(llm_data.get("summary") or summary)
        care_tips = [str(t) for t in (llm_data.get("care_tips") or care_tips)][:3]
        for key, cast in [
            ("temp_min", float),
            ("temp_max", float),
            ("humidity_min", float),
            ("humidity_max", float),
            ("dpv_min", float),
            ("dpv_max", float),
            ("ph_range", str),
            ("ec_range", str),
            ("interval_hours", int),
            ("duration_minutes", int),
        ]:
            if key in llm_data and llm_data[key] is not None:
                try:
                    rec[key] = cast(llm_data[key])
                except (ValueError, TypeError):
                    pass
    else:
        wiki_extract = await _fetch_wikipedia_summary(baseline.get("wiki_query", crop_name))
        if wiki_extract:
            source_label = "Consulta Web Botánica (Wikipedia) + Motor Agronómico ASAI"
            summary = f"{wiki_extract}\n\nRecomendación para Celda 01: {baseline['summary']}"
        else:
            source_label = "Motor Agronómico Local ASAI (Modo Offline Resiliente)"

    comparison = _build_live_comparison(state, rec)
    return {
        "crop_name": rec["especie"],
        "source_label": source_label,
        "token_usage": token_usage,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "summary": summary,
        "recommended_params": rec,
        "live_comparison": comparison,
        "care_tips": care_tips,
    }


@router.post("/profile")
def apply_crop_profile(req: ApplyCropProfileRequest):
    """Aplica y persiste en SQLite los parámetros óptimos sugeridos para el cultivo seleccionado."""
    if req.temp_min >= req.temp_max:
        raise HTTPException(status_code=400, detail="La temperatura mínima debe ser menor que la máxima.")
    if req.humidity_min >= req.humidity_max:
        raise HTTPException(status_code=400, detail="La humedad mínima debe ser menor que la máxima.")
    if req.dpv_min >= req.dpv_max:
        raise HTTPException(status_code=400, detail="El DPV mínimo debe ser menor que el máximo.")

    saved_profile = db.save_crop_profile(
        MODULE_ID,
        {
            "especie": req.especie.strip(),
            "variedad": req.variedad.strip(),
            "sistema": "Mini Torre Vertical NFT / Ambiente Cerrado",
            "temp_optima_min": req.temp_min,
            "temp_optima_max": req.temp_max,
            "humedad_optima_min": req.humidity_min,
            "humedad_optima_max": req.humidity_max,
            "dpv_optimo_min_kpa": req.dpv_min,
            "dpv_optimo_max_kpa": req.dpv_max,
            "ph_rango": req.ph_range,
            "ec_rango": req.ec_range,
            "nivel_estanque_min_seguro": 20.0,
        },
    )
    saved_sched = db.save_schedule(
        MODULE_ID,
        interval_hours=req.interval_hours,
        duration_minutes=req.duration_minutes,
    )
    db.insert_command_audit(
        MODULE_ID,
        "perfil_cultivo",
        f"APPLY_CROP:{req.especie.strip()[:30]}",
        req.temp_max,
        "IA_ADVISOR_WEB",
    )
    return {
        "status": "success",
        "message": f"Parámetros óptimos actualizados para '{saved_profile['especie']}' y guardados en base de datos.",
        "profile": saved_profile,
        "recirculation": saved_sched,
    }
