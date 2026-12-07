"""M4 offline cleaning. Run from project root: python src/clean.py."""
import json
import logging
from collections import Counter
from pathlib import Path
import pandas as pd
from provenance import cfg, verify_raw, verify_all
from load_raw import load_wb
from changelog import ChangeLog, write_rows, write_jsonl
from country_mapping import CountryMapper, en
from make_figure5 import provisional_age, plot_age

LOG = logging.getLogger(__name__)


def load_nobel_auditable(config):
    """Reuse M1 verification; bypass only its silent ID deduplication."""
    files=sorted(Path(config['paths']['raw']).glob('nobel_laureates_p*.json'))
    if not files:
        raise FileNotFoundError('No Nobel API pages')
    for p in files:
        verify_raw(str(p),config)
        with p.open(encoding='utf-8') as f:
            for i, record in enumerate(json.load(f)['laureates'],1):
                yield p.name,i,record


def classify(record):
    if record.get('orgName') and (record.get('knownName') or record.get('givenName') or record.get('gender') or record.get('birth')):
        return 'ambiguous'
    if record.get('orgName'):
        return 'organization'
    if any(record.get(k) for k in ('knownName','fullName','givenName','gender','birth')):
        return 'person'
    return 'ambiguous'


def deduplicate(records):
    """First identity wins, keep each unique prize; archive duplicate/conflicting raw rows in full.
    A duplicate identity can contribute a legitimate new prize; counts at both levels remain separate.
    """
    canonical={}; prizes={}; rejected=[]; raw_prizes=[]; rejected_prizes=[]
    for file,row,rec in records:
        lid=str(rec.get('id') or '')
        kind=classify(rec)
        for j,p in enumerate(rec.get('nobelPrizes',[]),1):
            raw_prizes.append((file,row,j,rec,p))
        reason=''
        if not lid or kind=='ambiguous':
            reason='missing_laureate_id' if not lid else 'ambiguous_entity_type'
        elif lid in canonical:
            first=canonical[lid][2]
            same_identity={k:v for k,v in first.items() if k!='nobelPrizes'}=={k:v for k,v in rec.items() if k!='nobelPrizes'}
            reason='duplicate_laureate_id' if same_identity else 'conflicting_laureate_id_review'
        else:
            canonical[lid]=(file,row,rec)
        if reason:
            rejected.append(dict(laureate_id=lid,source_file=file,source_row=row,reject_reason=reason,raw_record_json=json.dumps(rec,ensure_ascii=False,sort_keys=True)))
        for j,p in enumerate(rec.get('nobelPrizes',[]),1):
            key=(lid,str(p.get('awardYear') or ''),en(p.get('category')))
            item=(file,row,j,rec,p)
            preason=''
            if reason in ('missing_laureate_id','ambiguous_entity_type'):
                preason=reason
            elif not all(key):
                preason='missing_prize_key'
            elif classify(canonical[lid][2])!=kind:
                preason='conflicting_entity_type_review'
            elif key in prizes:
                preason='duplicate_prize_key' if prizes[key][4]==p else 'conflicting_prize_key_review'
            if preason:
                rejected_prizes.append(dict(laureate_id=lid,award_year=key[1],category=key[2],source_file=file,source_row=row,source_prize_index=j,reject_reason=preason,raw_prize_json=json.dumps(p,ensure_ascii=False,sort_keys=True)))
            else:
                prizes[key]=item
    return canonical,prizes,rejected,raw_prizes,rejected_prizes


def clean_population(pop,meta):
    """Use WB Region metadata; INX is explicitly the non-economy 'Not classified'."""
    if pop['Country Code'].duplicated().any() or meta['Country Code'].duplicated().any():
        raise ValueError('Duplicate country codes: review source before merging')
    regions=meta.set_index('Country Code')['Region'].to_dict()
    reasons=[]
    for code in pop['Country Code']:
        if code=='INX': reason='non_economy_not_classified'
        elif code not in regions: reason='missing_country_metadata_review'
        elif pd.isna(regions[code]) or not str(regions[code]).strip(): reason='regional_or_income_aggregate'
        else: reason=''
        reasons.append(reason)
    frame=pop.copy(); frame['reject_reason']=reasons
    rejected=frame[frame.reject_reason!=''].copy()
    rejected['source_row']=rejected.index+1
    return frame[frame.reject_reason==''].drop(columns='reject_reason').copy(),rejected


def raw_view(file,row,j,rec,p):
    place=rec.get('birth',{}).get('place',{})
    return dict(laureate_id=str(rec.get('id') or ''),laureate=en(rec.get('knownName') or rec.get('fullName') or rec.get('orgName')),
        entity_type=classify(rec),gender=rec.get('gender') or '',birth_date=rec.get('birth',{}).get('date',''),
        death_date=rec.get('death',{}).get('date',''),founded_date=rec.get('founded',{}).get('date',''),
        birth_city=en(place.get('city')),birth_country=en(place.get('country')),birth_country_now=en(place.get('countryNow')),
        award_year=p.get('awardYear',''),award_date=p.get('dateAwarded',''),category=en(p.get('category')),
        prize_share=p.get('portion',''),motivation=en(p.get('motivation')),source_file=file,source_row=row,source_prize_index=j)


def run(config=None):
    config=config or cfg(); paths={k:Path(v) for k,v in config['paths'].items()}
    for k in ('interim','rejected','final','reports','figures'): paths[k].mkdir(parents=True,exist_ok=True)
    hashes=verify_all(config)
    if hashes.empty or not hashes['match'].all(): raise ValueError('Raw manifest verification failed')
    records=list(load_nobel_auditable(config)); pop,meta=load_wb(config)
    pop_clean,pop_rejected=clean_population(pop,meta)
    wb_source=sorted(paths['raw'].glob('wb_population_2*.csv'))[-1].name
    pop_clean.to_csv(paths['interim']/'population_clean_m4.csv',index=False)
    pop_rejected['source_file']=wb_source
    pop_rejected.to_csv(paths['rejected']/'m4_population_rejected.csv',index=False)
    hints=pd.read_csv(paths['interim']/'wiki_historical_hints.csv',dtype=str,keep_default_na=False)
    threshold=float(config.get('cleaning',{}).get('fuzzy_threshold',0.90))
    mapper=CountryMapper(pop_clean,hints,threshold)
    canonical,prizes,rej,raw_prizes,rej_prizes=deduplicate(records)
    mappings=[mapper.map(rec) for _,_,rec in canonical.values() if classify(rec)=='person']
    byid={str(m['laureate_id']):m for m in mappings}
    fields=list(mappings[0]) if mappings else ['laureate_id','review_status']
    write_rows(paths['final']/'country_mapping.csv',mappings,fields)
    reviews=[m for m in mappings if m['review_status']=='unresolved']
    write_rows(paths['interim']/'m4_country_review.csv',reviews,fields)
    # Keep M3 flagged hints separately, not falsely labelled as human-reviewed.
    hints[hints.review_reason!=''].to_csv(paths['interim']/'m4_m3_flagged_hints.csv',index=False)
    log=ChangeLog()
    log.add('classification','entity_type','Separate organizations without deleting prizes',[(lid,f,r,'mixed','organization') for lid,(f,r,rec) in canonical.items() if classify(rec)=='organization'],'laureate')
    log.add('deduplication','id','Archive repeated/invalid laureate identity',[(r['laureate_id'],r['source_file'],r['source_row'],r['reject_reason'],'archived') for r in rej],'laureate')
    log.add('deduplication','laureate_id+award_year+category','Archive duplicate or invalid prize key',[(r['laureate_id'],r['source_file'],r['source_row'],r['reject_reason'],'archived') for r in rej_prizes],'prize')
    log.add('population','Country Code','Exclude aggregates/non-economies or review missing metadata',[(r['Country Code'],wb_source,r['source_row'],r['Country Name'],r['reject_reason']) for _,r in pop_rejected.iterrows()],'population wide row')
    for method in sorted({m['matching_method'] for m in mappings}):
        log.add('country_mapping','birth_country_now',method,[(m['laureate_id'],canonical[str(m['laureate_id'])][0],canonical[str(m['laureate_id'])][1],m['original_country'],m['world_bank_country'] or 'unresolved') for m in mappings if m['matching_method']==method],'laureate')
    people=[]; org=[]; prize_by_id={lid:[] for lid in canonical}
    for (lid,year,category),(f,r,j,rec,p) in prizes.items():
        cf,cr,identity=canonical[lid]
        view=raw_view(f,r,j,identity,p)
        view.update(identity_source_file=cf,identity_source_row=cr)
        m=byid.get(lid,{})
        view.update(current_country=m.get('current_country',''),world_bank_country=m.get('world_bank_country',''),world_bank_country_code=m.get('world_bank_country_code',''),country_review_status=m.get('review_status','not_applicable'))
        (people if classify(identity)=='person' else org).append(view)
        prize_by_id[lid].append(dict(prize=p,source_file=f,source_row=r,source_prize_index=j))
    # Nested JSONL is the canonical M5 input; CSV is a convenience audit view, not M5's final transform.
    for kind,filename in [('person','laureates_clean_m4.jsonl'),('organization','organizations_m4.jsonl')]:
        write_jsonl(paths['interim']/filename,({'laureate':{**rec,'nobelPrizes':[x['prize'] for x in prize_by_id[lid]]},'source_file':f,'source_row':r,'prize_sources':[{k:v for k,v in x.items() if k!='prize'} for x in prize_by_id[lid]],'country_mapping':byid.get(lid,{})} for lid,(f,r,rec) in canonical.items() if classify(rec)==kind))
    view_fields=list((people or org)[0])
    write_rows(paths['interim']/'laureate_prizes_clean_m4.csv',people,view_fields)
    write_rows(paths['interim']/'organizations.csv',org,view_fields)
    write_rows(paths['rejected']/'m4_laureates_rejected.csv',rej,['laureate_id','source_file','source_row','reject_reason','raw_record_json'])
    write_rows(paths['rejected']/'m4_prizes_rejected.csv',rej_prizes,['laureate_id','award_year','category','source_file','source_row','source_prize_index','reject_reason','raw_prize_json'])
    for col in ['gender','birth_date','death_date','birth_country','birth_country_now','world_bank_country_code']:
        log.add('missing_policy',col,'Keep unknown as null/empty; no fabricated value',[(x['laureate_id'],x['source_file'],x['source_row'],'missing','retained missing') for x in people if not x[col]],'individual prize')
    years=[c for c in pop_clean.columns if c.isdigit()]
    missing_population=int(pop_clean[years].isna().sum().sum())
    log.add('missing_policy','population','Retain missing year cells; never fill zero',[(f'{r["Country Code"]}:{y}',wb_source,i+1,'missing','retained missing') for i,r in pop_clean.iterrows() for y in years if pd.isna(r[y])],'population country-year cell')
    log.save(paths['reports'])
    kinds=Counter(classify(rec) for _,_,rec in canonical.values())
    counts=[dict(granularity='laureate',raw=len(records),retained_people=kinds['person'],preserved_organizations=kinds['organization'],retained_population=0,rejected=len(rej)),dict(granularity='prize',raw=len(raw_prizes),retained_people=len(people),preserved_organizations=len(org),retained_population=0,rejected=len(rej_prizes)),dict(granularity='population wide row',raw=len(pop),retained_people=0,preserved_organizations=0,retained_population=len(pop_clean),rejected=len(pop_rejected))]
    for c in counts:
        c['reconciled']=c['raw']==sum(c[k] for k in ('retained_people','preserved_organizations','retained_population','rejected'))
        if not c['reconciled']: raise AssertionError(c)
    write_rows(paths['reports']/'m4_row_counts.csv',counts,list(counts[0]))
    before=pd.DataFrame([{'age_at_award':provisional_age(rec.get('birth',{}).get('date',''),p.get('dateAwarded',''),p.get('awardYear',''))} for _,_,_,rec,p in raw_prizes if classify(rec)=='person'])
    after=pd.DataFrame([{'age_at_award':provisional_age(x['birth_date'],x['award_date'],x['award_year'])} for x in people])
    n_before,n_after=plot_age(before,after,paths['figures']/'fig5_age_before_after_PROVISIONAL.png',provisional=True)
    note=f'### Figure 5 — Age at award before/after (PROVISIONAL; M5 pending)\nThe raw and cleaned individual-prize age distributions have {n_before} and {n_after} valid ages respectively; organization records are excluded from both because personal age is not applicable. The plot uses exact completed years where full dates are available and year difference otherwise; M5 must replace this with its final age policy.\n'
    (paths['reports']/'m4_visualization_note.md').write_text(note,encoding='utf-8')
    summary={'manifest_files':len(hashes),'raw_laureates':len(records),'individuals':kinds['person'],'organizations':kinds['organization'],'raw_prizes':len(raw_prizes),'individual_prizes':len(people),'organization_prizes':len(org),'rejected_laureates':len(rej),'rejected_prizes':len(rej_prizes),'population_raw':len(pop),'population_retained':len(pop_clean),'population_rejected':len(pop_rejected),'population_missing_cells':missing_population,'country_mapped':len(mappings)-len(reviews),'country_unresolved':len(reviews),'mapping_methods':dict(Counter(m['matching_method'] for m in mappings)),'m3_hints':len(hints),'m3_flagged_hints':int((hints.review_reason!='').sum()),'age_before':n_before,'age_after':n_after,'fuzzy_threshold':threshold,'figure5_status':'PROVISIONAL'}
    (paths['reports']/'m4_summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    assert verify_all(config)['match'].all()
    LOG.info('M4 completed: %s',summary)
    return summary


if __name__=='__main__':
    logging.basicConfig(level=logging.INFO,format='%(levelname)s %(message)s')
    print(json.dumps(run(),indent=2,ensure_ascii=False))
