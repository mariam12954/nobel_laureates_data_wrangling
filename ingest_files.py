import io, time, zipfile, logging
import pandas as pd, requests
from provenance import cfg, save_raw

log = logging.getLogger("pipeline")

def get_with_retries(url, config=None, **kw):
    config = config or cfg()
    h = config["http"]
    headers = {"User-Agent": f"DataWranglingCourse/1.0 (student project; {config['contact_email']})"}
    last = None
    for attempt in range(1, h["retries"] + 1):
        try:
            r = requests.get(url, headers=headers, timeout=h["timeout_s"], **kw)
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            last = e
            log.warning("attempt %s/%s failed for %s: %s", attempt, h["retries"], url, e)
            time.sleep(h["backoff_s"] * attempt)
    raise RuntimeError(f"giving up on {url}: {last}")

def download_worldbank(config=None):
    """Download the bulk zip once; save the zip, the data CSV and the country-metadata CSV as raw."""
    config = config or cfg()
    url = config["sources"]["worldbank"]
    z = get_with_retries(url, config).content
    paths = [save_raw(z, "wb_population_bulk", url, ext="zip", notes="original zip as downloaded", config=config)]
    zf = zipfile.ZipFile(io.BytesIO(z))
    for member in zf.namelist():
        data = zf.read(member)
        if member.startswith("API_SP.POP.TOTL"):
            n = max(len(data.decode("utf-8-sig").splitlines()) - 5, 0)   # 4 metadata lines + header
            paths.append(save_raw(data, "wb_population", url, ext="csv", rows=n,
                                  notes=f"extracted from zip: {member}", config=config))
        elif member.startswith("Metadata_Country"):
            n = max(len(data.decode("utf-8-sig").splitlines()) - 1, 0)
            paths.append(save_raw(data, "wb_country_meta", url, ext="csv", rows=n,
                                  notes=f"extracted from zip: {member} (Region empty = aggregate)", config=config))
    return paths

def read_worldbank(path):
    """The file starts with 4 metadata lines, the real header is line 5 -> skiprows=4."""
    df = pd.read_csv(path, skiprows=4, encoding="utf-8-sig")
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]       # trailing empty column
    return df

def year_columns(df):
    return [c for c in df.columns if str(c).isdigit()]

def check_year_types(df):
    """Year columns must be numeric (float because of NaN)."""
    yc = year_columns(df)
    bad = [c for c in yc if not pd.api.types.is_numeric_dtype(df[c])]
    return {"n_year_columns": len(yc), "first": yc[0], "last": yc[-1], "non_numeric_year_columns": bad}
