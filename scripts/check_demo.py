"""Diagnóstico pre-vuelo para AgroSense AI (red local, DeepSeek, MQTT, BD, Firewall y APK)."""

import os
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
APK_PATH = ROOT_DIR / "ASAIapp" / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"


def detect_local_ip() -> str:
    """Detecta la IPv4 local activa (Wi-Fi / hotspot) con fallback seguro."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(1.5)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    return "localhost"


def check_mqtt(host: str, port: int) -> bool:
    """Verifica conectividad TCP al broker MQTT."""
    try:
        with socket.create_connection((host, port), timeout=3.0):
            return True
    except OSError:
        return False


def check_firewall_rule() -> bool:
    """Comprueba si existe la regla de Firewall de Windows para el puerto 8000."""
    try:
        res = subprocess.run(
            ["netsh", "advfirewall", "firewall", "show", "rule", "name=AgroSense AI Port 8000"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return res.returncode == 0
    except Exception:
        return False


def main() -> int:
    if "--ip-only" in sys.argv:
        print(detect_local_ip())
        return 0

    os.chdir(BACKEND_DIR)
    sys.path.insert(0, str(BACKEND_DIR))
    from app import db
    from app.config import settings

    local_ip = detect_local_ip()
    api_key = (settings.LLM_API_KEY or "").strip()
    has_llm = bool(api_key and api_key != "tu_api_key_aqui" and not api_key.startswith("dev_local_key"))

    mqtt_host = settings.MQTT_BROKER_HOST or "broker.emqx.io"
    mqtt_port = int(settings.MQTT_BROKER_PORT or 1883)
    mqtt_ok = check_mqtt(mqtt_host, mqtt_port)

    db_info = db.get_storage_backend_info()
    fw_ok = check_firewall_rule()

    print("----------------------------------------------------------------------------")
    print("  DIAGNOSTICO RAPIDO AGROSENSE AI")
    print("----------------------------------------------------------------------------")
    print(f"  [OK]    IP Wi-Fi/Hotspot PC : {local_ip} (Android: http://{local_ip}:8000)")

    if has_llm:
        print("  [OK]    DeepSeek IA         : Clave configurada en backend/.env")
    else:
        print("  [AVISO] DeepSeek IA         : Sin LLM_API_KEY valida (usara modo local)")

    if mqtt_ok:
        print(f"  [OK]    Broker MQTT         : Alcanzable ({mqtt_host}:{mqtt_port})")
    else:
        print(f"  [ERROR] Broker MQTT         : Sin acceso a {mqtt_host}:{mqtt_port} (revisa internet/hotspot)")

    db_tag = "[OK]" if db_info.get("connected") else "[AVISO]"
    print(f"  {db_tag:7} Base de Datos       : {db_info.get('label')} - {db_info.get('engine')}")

    if fw_ok:
        print("  [OK]    Firewall Puerto 8000: Regla 'AgroSense AI Port 8000' activa")
    else:
        print("  [AVISO] Firewall Puerto 8000: Falta abrir puerto 8000 (usa opcion [2] para celulares fisicos)")

    if APK_PATH.exists():
        mtime = datetime.fromtimestamp(APK_PATH.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        size_mb = APK_PATH.stat().st_size / (1024 * 1024)
        print(f"  [OK]    APK Android Lista   : {size_mb:.2f} MB (compilada {mtime})")
    else:
        print("  [AVISO] APK Android         : No encontrada en ASAIapp\\app\\build\\outputs\\apk\\debug")
    print("----------------------------------------------------------------------------")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
