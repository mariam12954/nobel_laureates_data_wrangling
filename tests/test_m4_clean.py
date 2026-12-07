import json
from pathlib import Path
import pandas as pd
import pytest
from clean import classify, deduplicate, clean_population, run
from country_mapping import CountryMapper
from make_figure5 import provisional_age
from provenance import cfg, verify_all, sha256_file


def person(id='1', old='Prussia', now='Germany', prizes=None):
    return {'id':id,'knownName':{'en':'Example'},'birth':{'place':{'country':{'en':old},'countryNow':{'en':now}}},'nobelPrizes':prizes or []}


def prize(year='1903', category='Physics'):
    return {'awardYear':year,'category':{'en':category}}


@pytest.fixture
def mapper():
    pop=pd.DataFrame({'Country Code':['DEU','POL','USA','GBR','IND','PAK'], 'Country Name':['Germany','Poland','United States','United Kingdom','India','Pakistan']})
    hints=pd.DataFrame(columns=['laureate','hint_type','value','review_reason'])
    return CountryMapper(pop,hints,.85)


def test_classification_missing_gender():
    assert classify(person())=='person'
    assert classify({'orgName':{'en':'Group'}})=='organization'
    assert classify({'id':'x'})=='ambiguous'
    assert classify({'orgName':{'en':'Group'},'gender':'male'})=='ambiguous'


@pytest.mark.parametrize('old,now,code',[('Prussia','Germany','DEU'),('Prussia','Poland','POL'),('British India','India','IND'),('British India','Pakistan','PAK'),('USA','USA','USA'),('Scotland','Scotland','GBR')])
def test_context_mapping(mapper,old,now,code):
    assert mapper.map(person(old=old,now=now))['world_bank_country_code']==code


def test_unresolved_historical(mapper):
    assert mapper.map(person(now=''))['review_status']=='unresolved'


def test_fuzzy_never_auto_approved(mapper):
    m=mapper.map(person(now='Germani'))
    assert m['matching_method']=='fuzzy_candidate'
    assert m['suggested_code']=='DEU' and m['world_bank_country_code']==''
    mapper.threshold=.99
    assert mapper.map(person(now='Germani'))['matching_method']=='below_threshold'


def test_no_proxy(mapper):
    assert mapper.map(person(now='Taiwan'))['matching_method']=='no_wb_equivalent'


def test_hint_fallback():
    pop=pd.DataFrame({'Country Code':['POL'],'Country Name':['Poland']})
    h=pd.DataFrame([{'laureate':'Example','hint_type':'now_note','value':'Poland','review_reason':''}])
    assert CountryMapper(pop,h).map(person(now=''))['world_bank_country_code']=='POL'
    h.loc[0,'review_reason']='ambiguous'
    assert CountryMapper(pop,h).map(person(now=''))['world_bank_country_code']==''


def test_dedup_keep_distinct_prizes():
    a=person(prizes=[prize()]); b=person(prizes=[prize(),prize('1911','Chemistry')]);
    canonical,prizes,rejected,raw,rejp=deduplicate([('a',1,a),('b',1,b)])
    assert len(canonical)==1 and len(prizes)==2 and len(raw)==3 and len(rejp)==1 and len(rejected)==1
    assert rejp[0]['reject_reason']=='duplicate_prize_key'


def test_conflicting_prize_archived():
    p=prize(); q={**p,'portion':'1/2'}
    _,prizes,_,_,rejp=deduplicate([('a',1,person(prizes=[p])),('b',1,person(prizes=[q]))])
    assert len(prizes)==1 and rejp[0]['reject_reason']=='conflicting_prize_key_review'
    assert json.loads(rejp[0]['raw_prize_json'])==q


def test_population_metadata():
    p=pd.DataFrame({'Country Code':['DEU','WLD','INX','ZZZ'],'Country Name':['Germany','World','Not classified','Unknown'],'2000':[80,None,None,None]})
    m=pd.DataFrame({'Country Code':['DEU','WLD'],'Region':['Europe',None]})
    keep,reject=clean_population(p,m)
    assert keep['Country Code'].tolist()==['DEU']
    assert len(reject)==3 and reject.reject_reason.str.len().gt(0).all()


def test_age_precision():
    assert provisional_age('1900-00-00','1950-10-01','1950')==50
    assert provisional_age('1900-12-01','1950-10-01','1950')==49
    assert provisional_age('0000-00-00','','1950') is None


def test_real_offline_reproducibility(monkeypatch):
    import requests, socket
    def blocked(*a,**kw): raise AssertionError('Network access attempted')
    monkeypatch.setattr(requests.sessions.Session,'request',blocked)
    monkeypatch.setattr(socket.socket,'connect',blocked)
    config=cfg(); manifest=config['paths']['manifest']; before_hash=sha256_file(manifest)
    s=run(config); p=Path(config['paths']['interim']); r=Path(config['paths']['reports']); f=Path(config['paths']['final'])
    files=[p/'laureates_clean_m4.jsonl',p/'organizations.csv',p/'population_clean_m4.csv',f/'country_mapping.csv',r/'cleaning_changelog.csv',r/'m4_record_changes.csv',r/'m4_row_counts.csv']
    hashes=[sha256_file(x) for x in files]
    assert run(config)==s and [sha256_file(x) for x in files]==hashes
    assert sha256_file(manifest)==before_hash and verify_all(config)['match'].all()
    individuals=pd.read_csv(p/'laureate_prizes_clean_m4.csv',dtype={'laureate_id':str}); org=pd.read_csv(p/'organizations.csv'); mapping=pd.read_csv(f/'country_mapping.csv',dtype={'laureate_id':str}); counts=pd.read_csv(r/'m4_row_counts.csv')
    assert not individuals.duplicated(['laureate_id','award_year','category']).any()
    assert len(individuals[individuals.laureate_id=='6'])==2
    assert len(org)==s['organization_prizes'] and org.laureate_id.nunique()==s['organizations']
    assert counts.reconciled.all() and mapping.laureate_id.is_unique
    assert mapping.world_bank_country_code.isna().sum()==s['country_unresolved']
    raw=Path(config['paths']['raw']); sample=individuals.iloc[0]
    original=json.loads((raw/sample.source_file).read_text(encoding='utf-8'))['laureates'][sample.source_row-1]
    assert original['id']==sample.laureate_id
    assert int(original['nobelPrizes'][sample.source_prize_index-1]['awardYear'])==sample.award_year
    reject=pd.read_csv(Path(config['paths']['rejected'])/'m4_population_rejected.csv')
    assert reject.reject_reason.notna().all() and len(reject)==s['population_rejected']
