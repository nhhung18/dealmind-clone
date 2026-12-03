try:
    from src.config import Settings, get_settings
except ModuleNotFoundError:
    from config import Settings, get_settings

__all__ = ["Settings", "get_settings"]
