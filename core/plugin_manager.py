"""Plugin manager for extensible cleanup modules."""

import importlib
import importlib.util
import os
from pathlib import Path
from typing import Dict, List, Callable, Any, Optional


class PluginManager:
    """Loads and manages cleanup plugins from the plugins directory."""

    def __init__(self, plugins_dir: Optional[str] = None):
        self.plugins_dir = Path(plugins_dir or Path(__file__).parent.parent / "plugins")
        self.plugins_dir.mkdir(parents=True, exist_ok=True)
        self._plugins: Dict[str, dict] = {}
        self._handlers: Dict[str, Callable] = {}

    def discover_plugins(self) -> List[str]:
        discovered = []
        for item in self.plugins_dir.iterdir():
            if item.suffix == ".py" and not item.name.startswith("_"):
                discovered.append(item.stem)
            elif item.is_dir() and (item / "__init__.py").exists():
                discovered.append(item.name)
        return discovered

    def load_plugin(self, name: str) -> bool:
        try:
            plugin_path = self.plugins_dir / f"{name}.py"
            if plugin_path.exists():
                spec = importlib.util.spec_from_file_location(name, plugin_path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
            else:
                module = importlib.import_module(f"plugins.{name}")

            info = {
                "name": getattr(module, "PLUGIN_NAME", name),
                "version": getattr(module, "PLUGIN_VERSION", "1.0.0"),
                "description": getattr(module, "PLUGIN_DESCRIPTION", ""),
                "module": module,
            }
            self._plugins[name] = info

            if hasattr(module, "register_handlers"):
                handlers = module.register_handlers()
                for action, handler in handlers.items():
                    self._handlers[f"{name}.{action}"] = handler

            return True
        except Exception:
            return False

    def load_all(self) -> int:
        count = 0
        for name in self.discover_plugins():
            if self.load_plugin(name):
                count += 1
        return count

    def get_plugin(self, name: str) -> Optional[dict]:
        return self._plugins.get(name)

    def list_plugins(self) -> List[dict]:
        return [
            {"name": p["name"], "version": p["version"], "description": p["description"]}
            for p in self._plugins.values()
        ]

    def execute_handler(self, handler_key: str, *args, **kwargs) -> Any:
        handler = self._handlers.get(handler_key)
        if handler:
            return handler(*args, **kwargs)
        return None

    def get_handlers(self) -> Dict[str, Callable]:
        return dict(self._handlers)
