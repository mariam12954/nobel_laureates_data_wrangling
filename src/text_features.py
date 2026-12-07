"""M3 - Text and pattern features (Tasks 3 and 4).

Part A  strip_footnotes / parse_count_text : clean the scraped Wikipedia country table.
Part B  extract_hints                      : historical country names and "now ..." notes (hand-over to M4).
Part C  extract_keywords / add_keyword_columns : field keywords from the prize motivation text.

Only pure functions here (no network, no files), so they are easy to unit-test.
"""
import re
import pandas as pd

# ============================================================== Part A: footnotes and counts
# Footnote markers look like [1]  [Note 3]  [a]  [citation needed]  [failed verification]
FOOTNOTE_RE = re.compile(r"\[[^\]]*\]")
# The Note number inside a marker, e.g. "[Note 3]" -> 3
NOTE_ID_RE = re.compile(r"\[Note\s*(\d+)\]", re.IGNORECASE)


def strip_footnotes(text):
    """Remove every [...] marker and tidy the spaces. None/NaN -> empty string."""
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return ""
    return re.sub(r"\s+", " ", FOOTNOTE_RE.sub("", str(text))).strip()


def get_note_ids(text):
    """List of Note numbers found in the raw text, e.g. '426 (429)[Note 1]' -> [1]."""
    return [int(n) for n in NOTE_ID_RE.findall(str(text))]


# "426 (429)"  -> laureates 426, prizes 429      "116" -> laureates 116, no separate prize number
# "1–6"        -> a RANGE (Taiwan: depends on who is counted), kept as min/max, not forced to one number
COUNT_RE = re.compile(r"^\s*(?P<a>\d[\d,]*)\s*(?:[–\-]\s*(?P<b>\d[\d,]*))?\s*(?:\(\s*(?P<p>\d[\d,]*)\s*\))?\s*$")


def _to_int(s):
    return int(s.replace(",", ""))


def parse_count_text(text):
    """Turn the count cell into numbers.

    Returns a dict: laureates_min, laureates_max, prizes, prizes_stated (bool), is_range (bool).
    Raises ValueError if the text is not a count (so bad rows are never silently turned into 0).
    """
    clean = strip_footnotes(text)
    m = COUNT_RE.match(clean)
    if not m:
        raise ValueError(f"Cannot read count from {text!r}")
    low = _to_int(m.group("a"))
    high = _to_int(m.group("b")) if m.group("b") else low
    prizes_stated = m.group("p") is not None
    if prizes_stated:
        prizes = _to_int(m.group("p"))
    elif low == high:
        prizes = low          # no separate prize number shown -> same as laureates
    else:
        prizes = None         # a range with no prize number: do not invent one
    return {"laureates_min": low, "laureates_max": high, "prizes": prizes,
            "prizes_stated": prizes_stated, "is_range": high != low}


# ============================================================== Part B: historical names and "now ..." hints
# Names that no longer exist as countries (used to flag a text for M4's mapping table).
HISTORICAL_NAMES = [
    "Kingdom of Prussia", "Prussia", "British India", "British Mandate", "British Protectorate of Palestine",
    "Austria-Hungary", "Austrian Empire", "Russian Empire", "Russian Republic", "Soviet Union", "USSR",
    "Ottoman Empire", "German Empire", "West Germany", "East Germany", "Czechoslovakia", "Yugoslavia",
    "Free City of Danzig", "Protectorate of Bohemia and Moravia", "Kingdom of Hungary",
    "Second Polish Republic", "Rhodesia", "Persia", "Ceylon", "Burma", "Zaire", "Tibet",
    "Dutch East Indies", "French Algeria", "French Indochina", "Northern Rhodesia", "Southern Rhodesia",
]
# longest name first, so "Kingdom of Prussia" wins over "Prussia"
HISTORICAL_RE = re.compile(
    r"\b(" + "|".join(re.escape(n) for n in sorted(HISTORICAL_NAMES, key=len, reverse=True)) + r")\b",
    re.IGNORECASE)

# Every laureate line ends with ", <Category>, <Year>". Cut that tail first, so a category word
# (Physics, Economics ...) can never end up inside a place value.
TAIL_RE = re.compile(
    r",?\s*(?:Physics|Chemistry|Literature|Peace|Economics|Economic Sciences|Physiology or Medicine)\b.*$")

# A place is 1-2 capitalised parts ("Poland", "Vilnius, Lithuania") and ends at ) , ; the end of the text,
# or the word "now" (so "then Russian Empire now Ukraine" gives two separate hints).
_PLACE = r"[A-Z][\w'’.\-]*(?:\s+(?:of|and|the|protectorate|colony|mandate|[A-Z][\w'’.\-]*))*"
_PLACE2 = _PLACE + r"(?:\s*,\s*" + _PLACE + r")?"
_END = r"(?=\s+now\b|\s*[),;]|\s*$)"
# "... now Czech Republic"  "(modern-day Bosnia and Herzegovina)"  "(now in Ukraine)"  "now the Czech Republic"
NOW_RE = re.compile(r"\b(?:now|modern-day)\s+(?:in\s+)?(?:the\s+)?(?P<place>" + _PLACE2 + r")" + _END)
# "then a part of Soviet Union"   "then under French protectorate"   "then Poland"
THEN_RE = re.compile(r"\bthen\s+(?:a\s+part\s+of\s+|under\s+|in\s+)?(?:the\s+)?(?P<place>" + _PLACE + r")" + _END)
CITIZEN_RE = re.compile(r"citizen of (?:the )?$", re.IGNORECASE)


def _clean_place(value):
    """'Ljubljana , Slovenia' -> 'Ljubljana, Slovenia' (spacing only, the words are not changed)."""
    return re.sub(r"\s*,\s*", ", ", value.strip())


def extract_hints(text):
    """Find hints in ONE piece of text. Returns a list of dicts (empty list if nothing is found):
        {"hint_type": "historical_name" | "now_note" | "then_note", "value": ..., "review": "reason;reason"}
    - historical_name : a known vanished country (Prussia, British India ...)
    - now_note        : the text after 'now ...' EXACTLY as written (may be a city, or 'City, Country')
    - then_note       : the text after 'then ...' as written
    M3 does NOT map anything to a current country. Unclear cases get a `review` reason so M4 decides:
      city_and_country        now_note holds two parts, e.g. 'Vilnius, Lithuania'
      several_now_notes       the line has more than one different now_note
      no_now_note             historical name but no 'now ...' in the line
      several_historical_names the line names more than one historical country
      citizenship_not_birth   historical name comes after 'citizen of' (not a birthplace)
      value_not_in_historical_list  then_note value is not one of the known historical names
    """
    text = TAIL_RE.sub("", strip_footnotes(text))
    hist = [(m.group(1), text[:m.start()]) for m in HISTORICAL_RE.finditer(text)]
    nows = [_clean_place(m.group("place")) for m in NOW_RE.finditer(text)]
    thens = [_clean_place(m.group("place")) for m in THEN_RE.finditer(text)]
    known = {n.lower() for n in HISTORICAL_NAMES}

    hints = []
    for value, before in hist:
        why = []
        if not nows:
            why.append("no_now_note")
        if len({v.lower() for v, _ in hist}) > 1:
            why.append("several_historical_names")
        if CITIZEN_RE.search(before):
            why.append("citizenship_not_birth")
        hints.append({"hint_type": "historical_name", "value": value, "review": ";".join(why)})
    for value in nows:
        why = []
        if "," in value:
            why.append("city_and_country")
        if len(set(nows)) > 1:
            why.append("several_now_notes")
        hints.append({"hint_type": "now_note", "value": value, "review": ";".join(why)})
    for value in thens:
        why = [] if value.lower() in known else ["value_not_in_historical_list"]
        hints.append({"hint_type": "then_note", "value": value, "review": ";".join(why)})
    return hints


def hints_table(entries):
    """entries = list of (laureate_name, text). Returns one row per hint, with the source text kept."""
    rows = []
    for name, text in entries:
        for h in extract_hints(text):
            rows.append({"laureate": name, "hint_type": h["hint_type"], "value": h["value"],
                         "review_reason": h["review"], "source_text": strip_footnotes(text)})
    return pd.DataFrame(rows, columns=["laureate", "hint_type", "value", "review_reason", "source_text"])


# ============================================================== Part C: motivation keywords
# One dict per Nobel category: keyword label -> regex. Case-insensitive, word starts only (\b) so that
# "gene" does not fire inside "general". Lists are short and readable on purpose; extend them freely.
KEYWORDS = {
    "Physics": {
        "quantum": r"\bquantum", "laser": r"\blaser", "particle": r"\bparticle|\bquark|\bboson|\bneutrino",
        "nuclear": r"\bnucle(?:ar|us|i)", "radiation": r"\bradiat|\bx-?ray|\bradioactiv",
        "semiconductor": r"\bsemiconduct|\btransistor", "superconductivity": r"\bsuperconduct|\bsuperfluid",
        "magnetism": r"\bmagnet", "optics_light": r"\boptic|\blight\b|\bphoton",
        "electron": r"\belectron", "cosmology": r"\bcosmic|\buniverse|\bblack hole|\bgalax|\bexoplanet",
        "gravity": r"\bgravit",
        "matter_materials": r"\bgraphene|\btopolog|\bphase transition|\bmatter\b|\bmaterial|\bHall effect|\bcircuit",
        "particles_symmetry": r"\bmeson|\bsymmetr|\bstrong interaction|\bweak interaction|\bdecay",
        "spectra_atoms": r"\bspectr|\batom|\bquanta\b",
    },
    "Chemistry": {
        "synthesis": r"\bsynthes", "catalysis": r"\bcatalys|\bcatalyt", "protein": r"\bprotein",
        "enzyme": r"\benzyme", "dna_rna": r"\bDNA\b|\bRNA\b|\bnucleic", "crystal": r"\bcrystal",
        "polymer": r"\bpolymer", "electrochemistry": r"\belectrochem|\bbattery|\bbatteries",
        "reaction": r"\breaction", "molecule": r"\bmolecul|\bmacromolecul|\bfullerene",
        "organic_bio": r"\borganic|\bbiochem|\bribosom|\bvitamin|\bcarbohydrate|\balkaloid|\bchlorophyll",
        "radio_atmos": r"\bradioactiv|\batmospher|\bozone|\bsurface", "spectroscopy": r"\bspectroscop|\bmicroscop",
    },
    "Physiology or Medicine": {
        "cancer": r"\bcancer|\btumou?r", "virus": r"\bvir(?:us|al|uses)\b|\bhepatitis|\bHIV\b",
        "vaccine_immunity": r"\bvaccin|\bimmun|\bantibod", "genetics": r"\bgene\b|\bgenes\b|\bgenetic|\bgenom|\bchromosom",
        "hormone": r"\bhormon", "cell": r"\bcells?\b|\bcellular", "insulin_diabetes": r"\binsulin|\bdiabet",
        "nervous_system": r"\bbrain|\bneuro|\bnerve|\bnervous", "bacteria": r"\bbacteri|\bantibiotic|\bpenicillin|\bmalaria|\bparasit",
        "heart_blood": r"\bheart|\bcardi|\bblood|\bcirculat|\brespirat",
        "metabolism_drugs": r"\bmetabol|\bvitamin|\bdrug|\bprostaglandin|\bphosphorylation|\bautophagy|\bion channel",
        "senses": r"\bvisual|\beye\b|\bolfact|\bhearing|\bcochlea|\bvision",
        "disease": r"\btyphus|\bdisease|\btreatment|\btuberculosis|\bpoison",
    },
    "Literature": {
        "poetry": r"\bpoet", "novel": r"\bnovel", "drama": r"\bdrama|\bplays?\b|\btheatre|\btheater",
        "narrative": r"\bnarrat|\bstorytell|\bepic\b", "essay": r"\bessay",
        "history_memory": r"\bhistor|\bmemor", "language": r"\blanguage|\blinguis",
        "imagination": r"\bimaginat|\bvisionary", "human_condition": r"\bhuman condition|\bhuman life",
    },
    "Peace": {
        "peace": r"\bpeace", "human_rights": r"\bhuman rights|\brights\b", "disarmament": r"\bdisarm|\bnuclear weapon|\bland ?mines?",
        "refugees": r"\brefugee", "democracy": r"\bdemocra", "conflict": r"\bconflict|\bwar\b|\bviolence",
        "humanitarian": r"\bhumanitarian|\bRed Cross", "climate": r"\bclimate|\benvironment",
        "women_children": r"\bwomen|\bchildren|\bchild\b", "cooperation": r"\bcooperat|\bco-operat|\bfraternity",
    },
    "Economic Sciences": {
        "markets": r"\bmarket", "game_theory": r"\bgame theor|\bgame-theor|\bequilibri", "growth": r"\bgrowth",
        "monetary_inflation": r"\bmonetary|\binflation|\bmoney|\bcredit|\bfinancial|\bbank", "trade": r"\btrade",
        "welfare_poverty": r"\bwelfare|\bpovert", "auctions": r"\bauction", "labour": r"\blabou?r|\bunemploy",
        "institutions": r"\binstitution|\blaw\b|\bgovernance", "behavioural": r"\bbehaviou?r|\bpsycholog",
        "econometrics": r"\beconometr|\bstatistic|\bforecast",
    },
}
# Compile once. Words shared by many motivations (discovery, development) are NOT keywords: they say nothing about the field.
_COMPILED = {cat: {label: re.compile(rx, re.IGNORECASE) for label, rx in d.items()}
             for cat, d in KEYWORDS.items()}


def extract_keywords(motivation, category):
    """Return the list of keyword labels found in a motivation text for the given category.
    Unknown category, empty text or NaN -> [] (never an error).
    """
    if motivation is None or (isinstance(motivation, float) and pd.isna(motivation)):
        return []
    rules = _COMPILED.get(category)
    if not rules:
        return []
    text = str(motivation)
    return [label for label, rx in rules.items() if rx.search(text)]


def add_keyword_columns(df, text_col="motivation", cat_col="category"):
    """Add two columns to a prize table: field_keywords ('a;b;c', '' if none) and n_field_keywords."""
    out = df.copy()
    found = [extract_keywords(t, c) for t, c in zip(out[text_col], out[cat_col])]
    out["field_keywords"] = [";".join(k) for k in found]
    out["n_field_keywords"] = [len(k) for k in found]
    return out
