"""Offline loaders (M1): read ONLY from data/raw, verify sha256 vs MANIFEST first. No network."""
import glob, json
from io import StringIO
import pandas as pd
from provenance import verify_raw, cfg
from ingest_files import read_worldbank

def _latest(pattern, config):
    files = sorted(glob.glob(f"{config['paths']['raw']}/{pattern}"))
    if not files:
        raise FileNotFoundError(pattern)
    return files

def load_nobel(config=None):
    """All saved API pages -> list of laureate dicts (deduplicated by laureate id; later pages win)."""
    config = config or cfg()
    by_id = {}
    for p in _latest("nobel_laureates_p*.json", config):
        verify_raw(p, config)
        for l in json.load(open(p, encoding="utf-8")).get("laureates", []):
            by_id[l["id"]] = l
    return list(by_id.values())

def load_wiki_tables(config=None):
    config = config or cfg()
    p = _latest("wikipedia_laureates_by_country_*.html", config)[-1]
    verify_raw(p, config)
    return pd.read_html(StringIO(open(p, encoding="utf-8").read()))

def load_wb(config=None):
    """Returns (population wide table, country metadata)."""
    config = config or cfg()
    p = _latest("wb_population_2*.csv", config)[-1]
    verify_raw(p, config)
    m = _latest("wb_country_meta_*.csv", config)[-1]
    verify_raw(m, config)
    return read_worldbank(p), pd.read_csv(m, encoding="utf-8-sig")
