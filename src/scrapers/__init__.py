"""
Scraper registry for dynamic loading.
"""

from .ubisoft import UbisoftScraper
from .ea import EAScraper


AVAILABLE_SCRAPERS = {
    "ubisoft": UbisoftScraper,
    "ea": EAScraper,
}


def get_scrapers(enabled_names: list[str], scraper_configs: dict) -> list:
    """Instantiate enabled scrapers with their specific config."""
    scrapers = []
    for name in enabled_names:
        cls = AVAILABLE_SCRAPERS.get(name)
        if cls is None:
            raise ValueError(f"Unknown scraper: {name}")
        scfg = scraper_configs.get(name, {})
        scrapers.append(cls(config=scfg))
    return scrapers