import importlib


def load_scraper(class_path: str, config: dict):
    module_name, class_name = class_path.rsplit(".", 1)
    module = importlib.import_module(module_name)
    cls = getattr(module, class_name)
    return cls(config=config)