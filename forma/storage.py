import json
from pathlib import Path
from typing import Any, Dict, Optional


DEFAULT_STORE_PATH = Path(__file__).resolve().parent.parent / "data" / "user_profiles.json"


def _empty_store() -> Dict[str, Any]:
    return {
        "active_profile_name": None,
        "last_profile": None,
        "last_swaps": {},
        "saved_profiles": {},
    }


def load_store(store_path: Optional[Path] = None) -> Dict[str, Any]:
    path = store_path or DEFAULT_STORE_PATH
    if not path.exists():
        return _empty_store()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return _empty_store()
        return {
            "active_profile_name": data.get("active_profile_name"),
            "last_profile": data.get("last_profile"),
            "last_swaps": data.get("last_swaps") if isinstance(data.get("last_swaps"), dict) else {},
            "saved_profiles": data.get("saved_profiles") if isinstance(data.get("saved_profiles"), dict) else {},
        }
    except Exception:
        return _empty_store()


def _write_store(data: Dict[str, Any], store_path: Optional[Path] = None) -> None:
    path = store_path or DEFAULT_STORE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def save_active_state(
    profile_cfg: Dict[str, Any],
    swaps: Dict[str, str],
    active_name: Optional[str] = None,
    store_path: Optional[Path] = None,
) -> None:
    """Persist current profile config and exercise swaps; also syncs into named profile if active."""
    store = load_store(store_path)
    clean_cfg = {k: v for k, v in profile_cfg.items() if k != "_swaps"}
    store["last_profile"] = clean_cfg
    store["last_swaps"] = dict(swaps)
    store["active_profile_name"] = active_name

    # If the user is currently editing one of their own saved profiles, keep it synced automatically
    if active_name and active_name in store["saved_profiles"]:
        payload = dict(clean_cfg)
        payload["_swaps"] = dict(swaps)
        store["saved_profiles"][active_name] = payload

    _write_store(store, store_path)


def save_named_profile(
    name: str,
    profile_cfg: Dict[str, Any],
    swaps: Optional[Dict[str, str]] = None,
    store_path: Optional[Path] = None,
) -> None:
    """Create or overwrite a named user profile (with its swaps) and make it active."""
    clean_name = name.strip()
    if not clean_name:
        return
    store = load_store(store_path)
    clean_cfg = {k: v for k, v in profile_cfg.items() if k != "_swaps"}
    final_swaps = dict(swaps) if swaps is not None else dict(store.get("last_swaps", {}))

    payload = dict(clean_cfg)
    payload["_swaps"] = final_swaps
    store["saved_profiles"][clean_name] = payload
    store["active_profile_name"] = clean_name
    store["last_profile"] = clean_cfg
    store["last_swaps"] = final_swaps
    _write_store(store, store_path)


def delete_named_profile(name: str, store_path: Optional[Path] = None) -> None:
    store = load_store(store_path)
    if name in store["saved_profiles"]:
        del store["saved_profiles"][name]
        if store.get("active_profile_name") == name:
            store["active_profile_name"] = None
        _write_store(store, store_path)


def reset_last_profile(store_path: Optional[Path] = None) -> None:
    store = load_store(store_path)
    store["active_profile_name"] = None
    store["last_profile"] = None
    store["last_swaps"] = {}
    _write_store(store, store_path)
