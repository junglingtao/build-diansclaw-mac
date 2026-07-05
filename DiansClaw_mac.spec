# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

PROJECT_ROOT = Path.cwd() / "source"
FRONTEND_DIST = PROJECT_ROOT / "DiansClawWeb" / "diansclaw_frontend" / "dist"

hiddenimports = [
    "DiansClaw.channels.telegram", "DiansClaw.channels.qq", "DiansClaw.channels.onebot", "DiansClaw.channels.diansclaw", "DiansClaw.channels.manager",
    "DiansClaw.providers.openai_provider", "DiansClaw.providers.base", "DiansClaw.providers.delta_buffer",
    "DiansClaw.agent.loop", "DiansClaw.agent.dispatcher", "DiansClaw.agent.context", "DiansClaw.agent.memory", "DiansClaw.agent.skills", "DiansClaw.agent.subagent",
    "DiansClaw.agent.tools.base", "DiansClaw.agent.tools.shell", "DiansClaw.agent.tools.web", "DiansClaw.agent.tools.filesystem", "DiansClaw.agent.tools.mcp", "DiansClaw.agent.tools.message", "DiansClaw.agent.tools.cron", "DiansClaw.agent.tools.registry", "DiansClaw.agent.tools.report", "DiansClaw.agent.tools.spawn",
    "DiansClaw.config.loader", "DiansClaw.config.manager", "DiansClaw.config.paths", "DiansClaw.config.schema",
    "DiansClaw.bus.queue", "DiansClaw.bus.events", "DiansClaw.startup.banner", "DiansClaw.startup.browser", "DiansClaw.startup.config", "DiansClaw.startup.logs", "DiansClaw.startup.python_env", "DiansClaw.startup.skills",
    "DiansClaw.manager.sessions", "DiansClaw.manager.skill_env", "DiansClaw.manager.skills",
    "DiansClaw.projects.api", "DiansClaw.projects.fs", "DiansClaw.projects.resolver", "DiansClaw.projects.store",
    "DiansClaw.utils.helpers", "DiansClaw.security.exec_checker", "DiansClaw.session.manager", "DiansClaw.heartbeat.service", "DiansClaw.cron.service", "DiansClaw.cron.types", "DiansClaw.tools.terminal", "DiansClaw.tools.web",
    "lightsear", "lightsear._encoding", "lightsear._ua", "lightsear._xpath", "lightsear.engines", "lightsear.engines.baidu", "lightsear.engines.bing", "lightsear.engines.duckduckgo", "lightsear.engines.google", "lightsear.exceptions", "lightsear.models", "lightsear.playwright_client", "lightsear.pool", "lightsear.utils",
]

def add_tree(src: Path, dest: str):
    out = []
    if not src.exists():
        return out
    for f in src.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            rel = f.relative_to(src)
            out.append((str(f), str(Path(dest) / rel.parent)))
    return out

datas = []
datas += add_tree(FRONTEND_DIST, "DiansClawWeb/diansclaw_frontend/dist")
datas += add_tree(PROJECT_ROOT / "DiansClaw" / "templates", "DiansClaw/templates")
datas += add_tree(PROJECT_ROOT / "DiansClaw" / "skills", "DiansClaw/skills")

# ── Collect playwright fully (equivalent to --collect-all playwright) ──
try:
    from PyInstaller.utils.hooks import collect_all as _collect_all
    p_datas, p_bins, p_hidden = _collect_all('playwright')
    datas += p_datas
    hiddenimports += p_hidden
    playwright_binaries = list(p_bins)
except Exception:
    playwright_binaries = []

a = Analysis(
    [str(PROJECT_ROOT / "DiansClaw" / "__main__.py")],
    pathex=[str(PROJECT_ROOT)],
    binaries=playwright_binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(Path.cwd() / "mac_runtime_hook.py")],
    excludes=["matplotlib", "pandas", "scipy", "numpy", "PIL", "pytest", "tests", "unittest"],
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DiansClaw",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    # console=False: no terminal window; browser opens automatically.
    # Startup errors are logged to ~/DiansClaw-crash.log by mac_runtime_hook.py
    console=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="DiansClaw",
)
app = BUNDLE(
    coll,
    name="DiansClaw.app",
    icon=None,
    bundle_identifier="com.diansclaw.app",
    info_plist={
        "CFBundleName": "DiansClaw",
        "CFBundleDisplayName": "DiansClaw",
        "CFBundleShortVersionString": "0.1.4",
        "CFBundleVersion": "0.1.4",
        "LSMinimumSystemVersion": "11.0",
    },
)
