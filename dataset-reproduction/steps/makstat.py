from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib, json, random, re, sys

sys.stdout.reconfigure(encoding='utf-8')
root = Path(sys.argv[1])
rng = random.Random(4084)
source_names = {
    'Naselenie': 'Население',
    'Gradeznistvo': 'Градежништво',
    'Energija': 'Енергија',
    'ZivotnaSredina': 'Животна средина',
    'Zemjodelstvo': 'Земјоделство',
    'InfOpstestvo': 'Информатичко општество',
    'Kultura': 'Култура',
    'PoloviStat': 'Полови статистики',
    'ObrazovanieNauka': 'Образование и наука',
    'PazarNaTrud': 'Пазар на труд',
    'BDP': 'Бруто-домашен производ',
    'Sudstvo': 'Судство',
    'TirizamUgostitel': 'Туризам',
    'Transport': 'Транспорт',
}
short_names = {
    '280_VitStat_Brak_voz_ml.px': 'Број на склучени бракови',
    '275_VitStat_Op_RazTrBrak_ml.px': 'Број на разведени бракови',
    '125_Grad_Reg_OdobrGradbaBrojInvestitor_ml.px': 'Број на одобренија за градење',
    '175_GradMkOdobrGradbaBrojInvestitor_ml.px': 'Издадени одобренија за градење во Северна Македонија',
    '225_Ene_Mk_PrKap_mk.px': 'Капацитет за производство на електрична енергија (MW)',
    '275_Ene_Reg_PotrVoInd_mk.px': 'Потрошувачка на електрична енергија во индустријата (GWh)',
    '200_ZivSr_MK_KomOtp_ml.px': 'Количество собран отпад',
    '674_ZivSr_MK_OTPSek_ml.px': 'Количество отпад според секторот',
    '175_DobPro_Reg_DobZivPc_ml.px': 'Број на добиток, живина и пчелни семејства',
    '350_DobPro_Reg_Jajca_ml.px': 'Производство на јајца',
    '325_InfOpst_Mk_050_Int3mLica_ml.px': 'Корисници на интернет во последните 3 месеци',
    '475_InfOpst_Mk_053_IntNamenaLica_ml.px': 'Користење интернет за приватни намени кај лицата на возраст 15–74 години',
    '125_Kultura_T1Museum_ml.px': 'Посетители според основачот во музеи',
    '175_Kultura_T2Museum_ml.px': 'Посетители според предметот на работа во музеи',
    '225_Kultura_T3Museum_ml.px': 'Музејски предмети според основачот',
    '325_Kultura_T5Museum_ml.px': 'Музејски простории и површина според основачот',
    '125_PoloviStatistiki_ml.px': 'Показатели од половите статистики',
    '100_SK1_Mk_T1b_ml.px': 'Број на пријавени полнолетни лица – познати сторители',
    '101_SK1_Mk_T2a_ml.px': 'Пријавени полнолетни лица според кривично дело, одлука и пол',
    '125_Trans_gasov_transp_ml.px': 'Цевководен транспорт',
}
units = {
    '200_ZivSr_MK_KomOtp_ml.px':'тони',
    '674_ZivSr_MK_OTPSek_ml.px':'тони',
    '325_InfOpst_Mk_050_Int3mLica_ml.px':'%',
    '475_InfOpst_Mk_053_IntNamenaLica_ml.px':'%',
}
# Only retain tables that can be described and audited consistently.
tables={}
for file in sorted(root.glob('*.px.json'), key=lambda p: p.name.lower()):
    snapshot = json.loads(file.read_text(encoding='utf-8'))
    path = snapshot['path']
    topic = path.split('/')[0]
    name = path.split('/')[-1]
    variables = snapshot['metadata']['variables']
    times = [i for i,v in enumerate(variables) if v.get('time') or v['text'].strip().casefold() in {'година','учебна година'}]
    if len(times)!=1 or topic not in source_names:
        continue
    year_dimension = times[0]
    dimensions = [i for i in range(len(variables)) if i != year_dimension]
    mappings = [dict(zip(v['values'], v['valueTexts'])) for v in variables]
    period_codes = {}
    period_labels = {}
    is_school_year = any(re.fullmatch(r'\d{4}/\d{4}', label.strip()) for label in mappings[year_dimension].values())
    for code, label in mappings[year_dimension].items():
        label=label.strip()
        if re.fullmatch(r'(199[0-9]|20[0-2][0-9])(?:/20[0-2][0-9])?',label) and int(label[:4])<=2025:
            period_codes[code] = int(label[:4])
            period_labels[int(label[:4])] = label
    if len(period_codes)<4:
        continue
    series=defaultdict(dict)
    for row in snapshot['response']['data']:
        key=row['key']
        if key[year_dimension] not in period_codes or len(row['values'])!=1:
            continue
        value=row['values'][0]
        if not re.fullmatch(r'-?\d+(?:\.\d+)?',value or ''):
            continue
        # Skip numeric cells carrying status attributes, if the response provides them.
        if row.get('attributes'):
            continue
        series[tuple(key[i] for i in dimensions)][period_codes[key[year_dimension]]] = (value, key)
    metric=short_names.get(name,re.sub(r',?\s*\(?(?:по )?години\)?$', '', snapshot['metadata']['title']).strip())
    per_table=[]
    seen_scopes=set()
    # Use disjoint windows in each series, so raw observations are never reused.
    years=sorted(period_codes.values())
    for key,values in series.items():
        labels=[' '.join(mappings[i][code].lstrip('. ').split()) for i,code in zip(dimensions,key)]
        if name=='101_SK1_Mk_T2a_ml.px' and any('непознати сторители' in label.casefold() for label in labels):
            continue
        if name=='275_VitStat_Op_RazTrBrak_ml.px':
            if labels[0] in {'Кичево','Зајас','Осломеј','Другово','Вранештица'}:
                continue
            if re.fullmatch(r'\d+(?:\s*-\s*\d+| и повеќе)?',labels[1]):
                labels[1]+=' година' if labels[1]=='1' else ' години'
        scope='; '.join(f"{variables[i]['text'].strip()}: {label}" for i,label in zip(dimensions,labels))
        if name=='101_SK1_Mk_T2a_ml.px' and labels[1].casefold() in {'жени','мажи'}:
            scope=f'Кривично дело: {labels[0]}; Пол: {labels[1]}'
        if scope in seen_scopes or len(scope)>160 or not scope:
            continue
        seen_scopes.add(scope)
        windows=[]
        for offset in range(len(years)%4,len(years)-3,4):
            window=years[offset:offset+4]
            if not all(y in values for y in window) or window[-1]-window[0]>9:
                continue
            nums=[Decimal(values[y][0]) for y in window]
            if len(set(nums))<3 or sum(n!=0 for n in nums)<3:
                continue
            withheld=window[-2]
            visible=[y for y in window if y!=withheld]
            per_table_item={'path':path,'title':metric,'scope':scope,'hidden':withheld,'visible':visible,'values':{y:values[y] for y in window},'scope_key':key}
            windows.append(per_table_item)
        if windows:
            rng.shuffle(windows)
            # A second, disjoint window can add time coverage in tables with few series.
            for rank, entry in enumerate(windows[:3]):
                entry['window_rank']=rank
                per_table.append(entry)
    rng.shuffle(per_table)
    per_table.sort(key=lambda v:v['window_rank'])
    if not per_table:
        continue
    tables[path]={'snapshot':snapshot,'entries':per_table,'topic':topic,'unit':units.get(name),'period_labels':period_labels,'school':is_school_year}

for path,data in tables.items():
    print(len(data['entries']), path, data['entries'][0]['scope'])
print('Candidate windows:',sum(len(d['entries']) for d in tables.values()))

groups=defaultdict(list)
master={'sources':[], 'evidence':[], 'cases':[]}
provenance={'retrieved_on':'2026-12-06','attribution':'Извор: Државен завод за статистика (МАКСТАТ)','tables':{},'records':{}}
scope_counts=Counter()
topic_counts=Counter()
for source_number,(path,table) in enumerate(tables.items(),1):
    source_id=f'makstat-{source_number:02d}'
    snapshot=table['snapshot']
    parent, filename=path.rsplit('/',1)
    source={'id':source_id,'title':'Државен завод за статистика (МАКСТАТ) — '+snapshot['metadata']['title'],
            'url':'https://makstat.stat.gov.mk/PXWeb/pxweb/mk/MakStat/MakStat__'+parent.replace('/','__')+'/'+filename+'/'}
    provenance['tables'][source_id]={'api':snapshot['api'],'query':snapshot['query'],'topic':source_names[table['topic']],'official_axis_notes':snapshot['response'].get('comments',[])}
    master['sources'].append(source)
    for number,item in enumerate(table['entries'][:144],1):
        year_label=table['period_labels']
        term='учебна година' if table['school'] else 'година'
        a,b,c=item['visible']
        missing=item['hidden']
        values=item['values']
        val={year:Decimal(pair[0]) for year,pair in values.items()}
        scope=item['scope']
        metric=item['title']
        section=f'„{metric}“ ({scope})'
        evidence_id=f'ms-{source_number:02d}-{number:03d}'
        def fmt(value):
            return format(value,'f').replace('.',',')
        unit=(' '+table['unit']) if table['unit'] else ''
        def exact(year,value,alt):
            if alt:
                return f'Табелата на МАКСТАТ за {section} покажува вредност од {fmt(value)}{unit} во {year_label[year]} {term}.'
            return f'Во {year_label[year]} {term}, вредноста во МАКСТАТ за {section} била {fmt(value)}{unit}.'
        def compare(year1,year2,larger):
            relation='повисока' if larger else 'пониска'
            return f'Во МАКСТАТ, вредноста за {section} во {year_label[year1]} {term} била {relation} отколку во {year_label[year2]} {term}.'
        visible_values='; '.join(f'{year_label[y]}: {fmt(val[y])}{unit}' for y in [a,b,c])
        record={'id':evidence_id,'title':metric,'text':f'{scope}. Вредности по години: {visible_values}.',
                'location':f'{scope}; години: {year_label[a]}, {year_label[b]}, {year_label[c]}', 'language':'mk','source_id':source_id}
        pairs=[(a,b),(b,c),(a,c)]
        candidates=[(i,j) for i,j in pairs if val[i]!=val[j]]
        i,j=rng.choice(candidates)
        positive_mode=rng.choice(['exact','compare'])
        if positive_mode=='compare':
            positive=compare(j,i,val[j]>val[i])
            positive_rule={'type':'comparison','years':[j,i],'larger':val[j]>val[i]}
        else:
            positive=exact(i,val[i],number%2==0)
            positive_rule={'type':'exact','year':i,'value':str(val[i])}
        if positive_mode=='exact' or rng.random()<0.33:
            if positive_mode=='exact':
                f,g=next(((f,g) for f,g in candidates if (f,g)!=(i,j)),(i,j))
            else:
                f,g=i,j
            negative=compare(g,f,val[g]<val[f])
            negative_rule={'type':'comparison','years':[g,f],'larger':val[g]<val[f]}
        else:
            negative=exact(j,val[i],number%2==0)
            negative_rule={'type':'exact','year':j,'value':str(val[i])}
        foil=rng.choice([val[missing],val[rng.choice([a,b,c])]])
        if rng.random()<0.50:
            base_year=rng.choice([a,b,c])
            larger=rng.choice([True,False])
            insufficient=compare(missing,base_year,larger)
            insufficient_rule={'type':'comparison','years':[missing,base_year],'larger':larger}
        else:
            insufficient=exact(missing,foil,number%2==0)
            insufficient_rule={'type':'exact','year':missing,'value':str(foil)}
        entries=[
            (positive,'поткрепено',positive_rule),
            (negative,'противречи на доказите',negative_rule),
            (insufficient,'недоволно докази',insufficient_rule),
        ]
        rng.shuffle(entries)
        cases=[]
        rules={}
        for suffix,(claim,verdict,rule) in enumerate(entries,1):
            case_id=f'{evidence_id}-{suffix}'
            cases.append({'id':case_id,'claim':claim,'track':'constructed','verdict':verdict,'evidence_ids':[evidence_id]})
            rules[case_id]=rule
        provenance['records'][evidence_id]={'source_id':source_id,'scope':scope,'topic':table['topic'],'visible_years':[a,b,c],'withheld_year':missing,'cells':{year:{'key':pair[1],'value':pair[0]} for year,pair in values.items()},'rules':rules}
        master['evidence'].append(record)
        master['cases'].extend(cases)
        groups[missing].append((record,cases,source_id,table['topic']))
        scope_counts[(source_id,scope)]+=1
        topic_counts[table['topic']]+=len(cases)

source_lookup={s['id']:s for s in master['sources']}
def catalogue_bytes(record):
    return len(f"ID: {record['id']}\nНаслов: {record['title']}\nТекст: {record['text']}\n\n".encode('utf-8'))

def pack(items):
    records=[e for e,*_ in items]
    cases=[c for _,cs,*_ in items for c in cs]
    rng.shuffle(cases)
    sources=[source_lookup[source_id] for source_id in sorted({s for _,_,s,_ in items})]
    return {'sources':sources,'evidence':records,'cases':cases}

bins=[]
sizes=[]
ordered=[]
# Seed the first bins with different topics. Each topic within a bin has the
# same withheld period, but the withheld period can vary across topics.
for year,items in sorted(groups.items(),reverse=True):
    queues=defaultdict(list)
    shuffled=items[:]
    rng.shuffle(shuffled)
    for row in shuffled:
        queues[row[3]].append(row)
    while any(queues.values()):
        for queue in queues.values():
            if queue:
                ordered.append(queue.pop())
for item in ordered:
    record,_,source_id,topic=item
    detail=provenance['records'][record['id']]
    size=catalogue_bytes(record)
    for i,bucket in enumerate(bins):
        if sizes[i]+size>3900 or len(bucket)>=14:
            continue
        compatible=True
        for other,_,_,other_topic in bucket:
            other_detail=provenance['records'][other['id']]
            if topic==other_topic and detail['withheld_year']!=other_detail['withheld_year']:
                compatible=False
            if record['title']==other['title'] and detail['scope']==other_detail['scope']:
                compatible=False
        if compatible:
            bucket.append(item)
            sizes[i]+=size
            break
    else:
        bins.append([item])
        sizes.append(size)
batches=[pack(bucket) for bucket in bins]
batches.sort(key=lambda d:(len({provenance['records'][r['id']]['topic'] for r in d['evidence']}),len(d['cases'])),reverse=True)

# Validate the labels from the actual numeric cells and the exact supplied context.
records={r['id']:r for r in master['evidence']}
cases={c['id']:c for c in master['cases']}
assert len(records)==len(master['evidence'])
assert len(cases)==len(master['cases'])
assert len({c['claim'] for c in master['cases']})==len(cases)
assert set(c for b in batches for c in [r['id'] for r in b['cases']])==set(cases)
assert sum(len(b['cases']) for b in batches)==len(cases)
observations=set()
counts=Counter()
for batch in batches:
    assert sum(catalogue_bytes(e) for e in batch['evidence'])<=3900
    id_set={r['id'] for r in batch['evidence']}
    assert all(c['evidence_ids'][0] in id_set for c in batch['cases'])
    assert {r['source_id'] for r in batch['evidence']}=={s['id'] for s in batch['sources']}
    used_scopes=set()
    topic_periods=defaultdict(list)
    for r in batch['evidence']:
        detail=provenance['records'][r['id']]
        scope_key=(r['title'],detail['scope'])
        assert scope_key not in used_scopes
        used_scopes.add(scope_key)
        topic_periods[detail['topic']].append(detail)
    for items in topic_periods.values():
        withheld_years={d['withheld_year'] for d in items}
        assert len(withheld_years)==1
        assert all(withheld_years.isdisjoint(d['visible_years']) for d in items)
    assert all(len(set(provenance['records'][r['id']]['visible_years']))==3 for r in batch['evidence'])
for record_id,detail in provenance['records'].items():
    visible={year:Decimal(detail['cells'][year]['value']) for year in detail['visible_years']}
    for cell in detail['cells'].values():
        key=(detail['source_id'],tuple(cell['key']))
        assert key not in observations
        observations.add(key)
    for case_id,rule in detail['rules'].items():
        if rule['type']=='exact':
            if rule['year'] not in visible:
                expected='недоволно докази'
            else:
                expected='поткрепено' if visible[rule['year']]==Decimal(rule['value']) else 'противречи на доказите'
        else:
            first,second=rule['years']
            if first not in visible or second not in visible:
                expected='недоволно докази'
            else:
                test=visible[first]>visible[second] if rule['larger'] else visible[first]<visible[second]
                expected='поткрепено' if test else 'противречи на доказите'
        assert cases[case_id]['verdict']==expected
        counts[expected]+=1

summary={'cases':len(cases),'first_period':min(min(d['cells']) for d in provenance['records'].values()),'last_period_start':max(max(d['cells']) for d in provenance['records'].values()),'source_tables':len(source_lookup),'evidence_records':len(records),
         'statistical_series':len(scope_counts),
         'distinct_source_cells':len(observations),'batches':len(batches),'smallest_batch':min(len(b['cases']) for b in batches),'largest_batch':max(len(b['cases']) for b in batches),
         'largest_prompt_catalogue_utf8_bytes':max(sum(catalogue_bytes(e) for e in b['evidence']) for b in batches),
         'starter_cases':len(batches[0]['cases']),'starter_topics':sorted({provenance['tables'][s['id']]['topic'] for s in batches[0]['sources']}),
         'labels':dict(counts),'topics':{source_names[k]:v for k,v in topic_counts.items()}}
print(json.dumps(summary,ensure_ascii=False,indent=2))
print(json.dumps(batches[0]['cases'][:5],ensure_ascii=False,indent=2))
if sys.argv[-1]=='write':
    out=Path('data/makstat')
    out.mkdir(exist_ok=True)
    def dump(obj):
        return json.dumps(obj,ensure_ascii=False,indent=2)+'\n'
    assert not (out/'makstat-v1.json').exists()
    (out/'makstat-v1.json').write_text(dump(master),encoding='utf-8',newline='\n')
    (out/'starter.json').write_text(dump(batches[0]),encoding='utf-8',newline='\n')
    provenance['summary']=summary
    provenance['batches']={}
    with ZipFile(out/'batches.zip','w',compression=ZIP_DEFLATED,compresslevel=7) as z:
        for i,batch in enumerate(batches,1):
            name=f'batch-{i:03d}/data/pilot-v1.json'
            z.writestr(name,dump(batch))
            provenance['batches'][name]={'cases':len(batch['cases']),'evidence':len(batch['evidence'])}
        z.writestr('provenance.json',dump(provenance))
    print('Written', out.resolve())
