# Source Evaluation

Scores are 1 (poor) to 5 (excellent), given by the team after inspecting a real snapshot of each source.

| Criterion | Nobel Prize API v2.1 | Wikipedia: Nobel laureates by country | World Bank SP.POP.TOTL (bulk CSV) |
|---|:---:|:---:|:---:|
| Reliability | 5 | 3 | 5 |
| Readability | 4 | 3 | 3 |
| Cleanliness | 3 | 2 | 3 |
| Longevity | 4 | 3 | 5 |
| **Total (/20)** | **16** | **11** | **16** |

## Nobel Prize API v2.1 (JSON, paged, no key)
- **Reliability (5):** published by the Nobel Foundation itself; the authoritative record of prizes.
- **Readability (4):** documented, versioned JSON, but deeply nested (names, places and categories are `{"en": ...}` objects).
- **Cleanliness (3):** several prizes per laureate, organizations mixed with people, countries given as historical (`country`) and current (`countryNow`) names, some birth dates known only by year.
- **Longevity (4):** versioned endpoint (2.1) and a stable owner; the version may be retired in future.
- **Why chosen:** primary source for laureates, prizes, gender, birth data and motivation text.

## Wikipedia: List of Nobel laureates by country (scraped HTML)
- **Reliability (3):** crowd-edited; good for cross-checking, not authoritative. It is a different counting rule from the API (a laureate can count under several countries).
- **Readability (3):** HTML tables readable with `pandas.read_html`, but layout can change between revisions.
- **Cleanliness (2):** footnote markers such as `[a]`, laureates counted under more than one country, historical names (Prussia, British India).
- **Longevity (3):** page stays, structure may change; we cache the HTML once (dated, hashed) so reruns do not depend on the live page.
- **Why chosen:** independent country counts to compare against ours (integration report by M2).

## World Bank population (bulk CSV download)
- **Reliability (5):** official statistical source, documented methodology.
- **Readability (3):** the CSV has 4 metadata lines above the header and one column per year (wide format).
- **Cleanliness (3):** regional/income aggregates ("World", "Euro area") mixed with countries; missing values for some country-years; a trailing empty column.
- **Longevity (5):** long-running indicator with yearly releases; the download file name carries a version, so we match it with a glob pattern.
- **Why chosen:** denominator for laureates per 10 million people.

## Ethics and provenance
Raw files are saved untouched with UTC timestamp and SHA-256 in `data/raw/MANIFEST.csv`. The scraper respects robots.txt, sends a User-Agent with a contact email, waits at least 1 second between requests and downloads the page once into the cache.
