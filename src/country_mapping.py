"""Conservative record-context country mapping; fuzzy suggestions are never approvals."""
from difflib import SequenceMatcher
import re
import unicodedata
from collections import defaultdict

ALIASES = {
    'USA':'USA', 'Russia':'RUS', 'the Netherlands':'NLD', 'Scotland':'GBR',
    'Northern Ireland':'GBR', 'Egypt':'EGY', 'Czech Republic':'CZE', 'Turkey':'TUR',
    'South Korea':'KOR', 'Iran':'IRN', 'Venezuela':'VEN', 'East Timor':'TLS',
    'Saint Lucia':'LCA', 'Democratic Republic of the Congo':'COD', 'Vietnam':'VNM',
    'Faroe Islands (Denmark)':'FRO', 'Slovakia':'SVK', 'Yemen':'YEM',
    'England':'GBR', 'Wales':'GBR', 'United States of America':'USA',
}
HISTORICAL = {'prussia','british india','austria-hungary','russian empire','ottoman empire',
              'soviet union','ussr','yugoslavia','czechoslovakia','german empire', 'austrian empire'}
NO_WB = {'taiwan', 'guadeloupe, france', 'guadeloupe'}


def norm(s):
    return ' '.join(unicodedata.normalize('NFKC', str(s or '')).casefold().split())


def en(x):
    return x.get('en', '') if isinstance(x, dict) else (x or '')


def hints_index(hints):
    index = defaultdict(list)
    for row in hints.fillna('').to_dict('records'):
        index[norm(row['laureate'])].append(row)
    return index


class CountryMapper:
    def __init__(self, population, hints, threshold=0.90):
        if not 0 <= threshold <= 1:
            raise ValueError('fuzzy_threshold must be between 0 and 1')
        self.threshold = threshold
        self.codes = dict(zip(population['Country Code'], population['Country Name']))
        self.names = {norm(name): code for code, name in self.codes.items()}
        self.aliases = {norm(name): code for name, code in ALIASES.items() if code in self.codes}
        self.hints = hints_index(hints)

    def exact(self, value):
        n = norm(value)
        if n in self.names:
            return self.names[n], 'exact'
        if n in self.aliases:
            return self.aliases[n], 'alias'
        return '', ''

    def map(self, laureate):
        place = laureate.get('birth', {}).get('place', {})
        old, now, city = (en(place.get(k)) for k in ('country','countryNow','city'))
        name = en(laureate.get('knownName') or laureate.get('fullName'))
        hints = self.hints.get(norm(name), [])
        hint_text = ' | '.join(f"{h['hint_type']}: {h['value']} ({h['review_reason'] or 'no flag'})" for h in hints)
        out = dict(laureate_id=laureate.get('id',''), laureate=name, original_country=old,
                   birth_city=city, api_current_country=now, current_country=now,
                   world_bank_country='', world_bank_country_code='', matching_method='',
                   similarity_score='', evidence='', review_status='unresolved', review_reason='',
                   m3_hints=hint_text, suggested_country='', suggested_code='')
        # Only use an unflagged, unambiguous current-country hint when the API lacks countryNow.
        candidate, source = now, 'Nobel API birth.place.countryNow.en'
        if not candidate:
            clean_hints = {h['value'] for h in hints if h['hint_type']=='now_note' and not h['review_reason'] and self.exact(h['value'])[0]}
            if len(clean_hints)==1:
                candidate = next(iter(clean_hints)); source = 'M3 unflagged now_note, exact laureate name'
            elif old and norm(old) not in HISTORICAL and self.exact(old)[0]:
                candidate, source = old, 'Nobel API original country; current-country field missing'
        out['evidence'] = source if candidate else 'No usable current country or unambiguous M3 hint'
        if not candidate:
            out.update(matching_method='missing', review_reason='No defensible current country')
            return out
        out['current_country'] = candidate
        code, method = self.exact(candidate)
        if code:
            out.update(world_bank_country=self.codes[code], world_bank_country_code=code,
                       matching_method=method, similarity_score=1.0 if method=='exact' else '',
                       review_status='rule_verified', review_reason='')
            return out
        if norm(candidate) in NO_WB:
            out.update(matching_method='no_wb_equivalent', review_reason='No corresponding economy in supplied World Bank snapshot; no proxy used')
            return out
        scores = sorted(((SequenceMatcher(None,norm(candidate),n).ratio(), c) for n,c in self.names.items()), key=lambda t:(-t[0],t[1]))
        if scores:
            score, suggestion = scores[0]
            out.update(matching_method='fuzzy_candidate' if score>=self.threshold else 'below_threshold',
                       similarity_score=round(score,4), suggested_country=self.codes[suggestion], suggested_code=suggestion,
                       review_reason=f'Fuzzy score {score:.3f}; threshold {self.threshold:.2f}; human approval required, no code assigned')
        return out
