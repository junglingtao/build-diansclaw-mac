"""
macOS runtime hook for PyInstaller-bundled DiansClaw.

This hook runs before the main application and:
- Resolves the bundle root directory, handling macOS App Translocation
- Copies default configs from inside the .app to ~/.diansclaw/ on first launch
- Ensures the workspace directory is always writable
- Writes crash logs to ~/DiansClaw-crash.log for debugging

App Translocation (macOS 10.12+): when a user double-clicks an unsigned .app
from Downloads/Desktop, macOS may transparently move the .app to a random
read-only path under /private/var/.../AppTranslocation/. Sidecar files
(config.json etc.) are NOT moved with the .app. This hook detects that
scenario and falls back to configs bundled inside the .app's Resources folder.
"""
import os
import shutil
import sys
import traceback
from pathlib import Path


def _crash_log_path() -> Path:
    """Return the crash log path. Always in the user's home directory."""
    return Path.home() / "DiansClaw-crash.log"


def _setup_bundle_environment() -> None:
    """Resolve bundle paths and set up the runtime environment."""
    exe = Path(sys.executable).resolve()

    # Detect whether we're inside a macOS .app bundle
    # PyInstaller .app layout: DiansClaw.app/Contents/MacOS/DiansClaw
    in_app_bundle = (
        len(exe.parents) >= 3
        and exe.parents[1].name == "Contents"
        and exe.parents[2].suffix == ".app"
    )

    if not in_app_bundle:
        # Dev mode / non-.app bundle: just use the executable's parent
        os.environ.setdefault("DIANSCLAW_BUNDLE_DIR", str(exe.parent))
        os.environ.setdefault("PYTHONUTF8", "1")
        os.environ.setdefault("PYTHONIOENCODING", "utf-8")
        return

    # --- Inside .app bundle ---
    app_dir = exe.parents[2]                    # DiansClaw.app
    app_parent = exe.parents[3]                 # folder containing DiansClaw.app
    resources_dir = exe.parents[1] / "Resources"  # Contents/Resources/

    # User-level config directory (always writable, survives translocation)
    home_config = Path.home() / ".diansclaw"
    home_config.mkdir(parents=True, exist_ok=True)

    # Detect App Translocation
    is_translocated = "/AppTranslocation/" in str(app_dir.resolve())

    # ---- Resolve config location ----
    # Priority:
    #   1. Next to .app (non-translocated, user-editable sidecar files)
    #   2. ~/.diansclaw/ (previously deployed by this hook)
    #   3. Inside .app Resources (bundled defaults) → deploy to ~/.diansclaw/
    config_files = ["config.json", "providers.json", "channels.json", "tools.json"]

    if (app_parent / "config.json").exists():
        # Non-translocated: config files are next to the .app
        bundle_root = app_parent
    elif (home_config / "config.json").exists():
        # Previously deployed to ~/.diansclaw/
        bundle_root = home_config
    elif (resources_dir / "config.json").exists():
        # First launch from bundle Resources → deploy to ~/.diansclaw/
        _deploy_bundled_configs(resources_dir, home_config, config_files)
        bundle_root = home_config
    else:
        # Nothing found — fall back to app parent (will use defaults)
        bundle_root = app_parent

    os.environ.setdefault("DIANSCLAW_BUNDLE_DIR", str(bundle_root))

    # ---- Ensure writable workspace ----
    # The workspace MUST be writable. Inside .app bundle is read-only.
    workspace_dir = home_config / "workspace"
    workspace_dir.mkdir(parents=True, exist_ok=True)

    # If we're using sidecar workspace and it exists, we can use it;
    # otherwise always fall back to ~/.diansclaw/workspace
    sidecar_workspace = app_parent / "workspace"
    bundled_workspace = resources_dir / "workspace"

    if sidecar_workspace.is_dir():
        os.environ.setdefault("DIANSCLAW_WORKSPACE", str(sidecar_workspace))
    elif bundled_workspace.is_dir() and not any(workspace_dir.iterdir()):
        # First launch: copy bundled workspace templates
        _copy_workspace_templates(bundled_workspace, workspace_dir)
        os.environ.setdefault("DIANSCLAW_WORKSPACE", str(workspace_dir))
    else:
        os.environ.setdefault("DIANSCLAW_WORKSPACE", str(workspace_dir))

    # ---- Copy .profile if needed ----
    for src_dir in (resources_dir, app_parent):
        profile_src = src_dir / ".profile"
        profile_dst = home_config / ".profile"
        if profile_src.exists() and not profile_dst.exists():
            shutil.copy2(profile_src, profile_dst)
            break

    # ---- Encoding ----
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")


def _deploy_bundled_configs(
    src: Path, dst: Path, filenames: list[str]
) -> None:
    """Copy config files from bundled Resources to ~/.diansclaw/."""
    for filename in filenames:
        src_file = src / filename
        dst_file = dst / filename
        if src_file.exists() and not dst_file.exists():
            shutil.copy2(src_file, dst_file)

    # Also copy .profile
    profile_src = src / ".profile"
    profile_dst = dst / ".profile"
    if profile_src.exists() and not profile_dst.exists():
        shutil.copy2(profile_src, profile_dst)


def _copy_workspace_templates(src: Path, dst: Path) -> None:
    """Copy workspace template files without overwriting existing content."""
    if not src.is_dir():
        return
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.rglob("*"):
        if item.is_file():
            rel = item.relative_to(src)
            target = dst / rel
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, target)


# ==== Main hook execution ====

if getattr(sys, "frozen", False):
    try:
        _setup_bundle_environment()
    except Exception:
        # Don't let hook failures prevent app startup,
        # but DO write a crash log for diagnostics
        try:
            log = _crash_log_path()
            log.write_text(
                "DiansClaw macOS runtime hook failed:\n\n"
                + traceback.format_exc(),
                encoding="utf-8",
            )
        except Exception:
            pass
        # Re-raise so PyInstaller's own error handling kicks in
        raise
