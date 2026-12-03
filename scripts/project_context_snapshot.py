"""Generador compacto de contexto (~30 ms, stdlib) para agentes SDD en AgroSense AI."""

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent


def _run_git(args: List[str]) -> str:
    try:
        res = subprocess.run(
            ["git", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=3,
        )
        return res.stdout.strip() if res.returncode == 0 else "N/A"
    except Exception:
        return "N/A"


def _extract_routes(path: Path, decorator: str) -> List[str]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8", errors="ignore")
    pattern = rf"@{decorator}\.(get|post|put|delete|patch)\(\s*[\"']([^\"']+)[\"']"
    return [f"{m.upper()} {route}" for m, route in re.findall(pattern, text)]


def _extract_target_sdk(app_dir: Path) -> str:
    for rel in ("app/build.gradle.kts", "app/build.gradle"):
        cfg = app_dir / rel
        if cfg.exists():
            text = cfg.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"targetSdk\s*=?\s*(\d+)", text)
            if m:
                return m.group(1)
    return "unknown"


def collect_snapshot() -> Dict[str, Any]:
    branch = _run_git(["rev-parse", "--abbrev-ref", "HEAD"])
    head_commit = _run_git(["log", "-1", "--oneline"])

    routers: Dict[str, List[str]] = {}
    routers_dir = ROOT / "backend" / "app" / "routers"
    if routers_dir.exists():
        for py_file in sorted(routers_dir.glob("*.py")):
            if py_file.name == "__init__.py":
                continue
            routers[py_file.name] = _extract_routes(py_file, "router")

    main_routes = _extract_routes(ROOT / "backend" / "app" / "main.py", "app")

    test_file = ROOT / "backend" / "tests" / "test_api.py"
    tests_found: List[str] = []
    if test_file.exists():
        tests_found = re.findall(r"^def\s+(test_[a-zA-Z0-9_]+)\(", test_file.read_text(encoding="utf-8"), re.M)

    android_apps = []
    for name in ("ASAIapp", "OrquideasApp"):
        app_dir = ROOT / name
        if app_dir.exists():
            apk_exists = (app_dir / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk").exists()
            android_apps.append({
                "name": name,
                "target_sdk": _extract_target_sdk(app_dir),
                "debug_apk_present": apk_exists,
            })

    firmware_sketches = sorted(
        str(p.relative_to(ROOT)).replace("\\", "/")
        for p in (ROOT / "firmware").rglob("*.ino")
    ) if (ROOT / "firmware").exists() else []

    bat_files = sorted(p.name for p in ROOT.glob("*.bat"))
    script_files = sorted(
        str(p.relative_to(ROOT)).replace("\\", "/")
        for p in (ROOT / "scripts").glob("*.py")
    ) if (ROOT / "scripts").exists() else []

    spec_files = sorted(
        p.name for p in (ROOT / "specs").glob("spec-*.md")
    ) if (ROOT / "specs").exists() else []

    logs_path = ROOT / "specs" / "PROGRESS_LOGS.md"
    logs_lines = len(logs_path.read_text(encoding="utf-8").splitlines()) if logs_path.exists() else 0

    return {
        "repo": ROOT.name,
        "git_branch": branch,
        "head_commit": head_commit,
        "main_routes": main_routes,
        "routers": routers,
        "pytest_count": len(tests_found),
        "pytest_names": tests_found,
        "android_apps": android_apps,
        "firmware_sketches": firmware_sketches,
        "launchers_bat": bat_files,
        "scripts": script_files,
        "specs": spec_files,
        "progress_logs_lines": logs_lines,
    }


def render_markdown(data: Dict[str, Any]) -> str:
    lines = [
        f"# Context Snapshot — {data['repo']}",
        f"- **Git:** `{data['git_branch']}` | `{data['head_commit']}`",
        f"- **Tests (`backend/tests/test_api.py`):** `{data['pytest_count']}` casos",
        f"- **PROGRESS_LOGS.md:** `{data['progress_logs_lines']}` líneas",
        "",
        "## Backend (`backend/app/`)",
        f"- **main.py:** {', '.join(f'`{r}`' for r in data['main_routes']) or 'sin rutas'}",
    ]
    for rname, routes in data["routers"].items():
        lines.append(f"- **routers/{rname}:** {', '.join(f'`{r}`' for r in routes)}")

    lines.append("")
    lines.append("## Android & Firmware")
    for app in data["android_apps"]:
        apk_txt = "APK debug listo" if app["debug_apk_present"] else "sin APK compilada"
        lines.append(f"- **{app['name']}:** `targetSdk={app['target_sdk']}` ({apk_txt})")
    for sk in data["firmware_sketches"]:
        lines.append(f"- **Firmware:** `{sk}`")

    lines.append("")
    lines.append("## Scripts & SDD")
    lines.append(f"- **Launchers (.bat):** {', '.join(f'`{b}`' for b in data['launchers_bat'])}")
    lines.append(f"- **Scripts CLI:** {', '.join(f'`{s}`' for s in data['scripts'])}")
    lines.append(f"- **Specs:** {', '.join(f'`{sp}`' for sp in data['specs'])}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Snapshot compacto del repositorio AgroSense AI.")
    parser.add_argument("--format", choices=["md", "json"], default="md", help="Formato de salida")
    args = parser.parse_args()
    snapshot = collect_snapshot()
    if args.format == "json":
        print(json.dumps(snapshot, indent=2, ensure_ascii=False))
    else:
        print(render_markdown(snapshot))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
