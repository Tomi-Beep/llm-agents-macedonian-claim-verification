import itertools, json, random, sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

sys.stdout.reconfigure(encoding='utf-8')
raw=Path(sys.argv[1])
rng=random.Random(4100)
names={'MK':'Северна Македонија','AL':'Албанија','BA':'Босна и Херцеговина','ME':'Црна Гора','RS':'Србија','TR':'Турција','XK':'Косово','BG':'Бугарија','GR':'Грција','HR':'Хрватска','SI':'Словенија','RO':'Романија','EU27_2020':'Европската Унија (ЕУ-27)'}
population={
'JAN':('населението на 1 јануари','жители','n'),'LBIRTH':('бројот на живородени деца','','m'),'DEATH':('бројот на починати лица','','m'),'NATGROW':('природниот прираст','лица','m'),'GROW':('вкупната промена на населението','лица','f'),'CNMIGRAT':('нето-миграцијата со статистичко прилагодување','лица','f'),'GROWRT':('стапката на промена на населението','на илјада жители','f')}
age_structure={
'MEDAGEPOP':('медијалната возраст на населението','години','f'),'OLDDEP1':('односот на лицата од 65 години нагоре спрема лицата од 15 до 64 години','%','m'),'PC_Y0_14':('уделот на децата до 14 години во населението','%','m'),'PC_Y65_MAX':('уделот на лицата од 65 години нагоре во населението','%','m'),'PC_Y80_MAX':('уделот на лицата од 80 години нагоре во населението','%','m')}
gdp={'B1GQ':('БДП','m'),'P3':('крајната потрошувачка','f'),'P51G':('бруто-инвестициите во основни средства','p'),'P6':('извозот на стоки и услуги','m'),'P7':('увозот на стоки и услуги','m')}
hicp={'CP00':'сите производи и услуги','CP01':'храна и безалкохолни пијалаци','CP04':'домување, вода, струја, гас и други горива','CP07':'превоз','CP11':'ресторани и хотели'}
renewables={'REN':'во бруто-финалната потрошувачка на енергија','REN_TRA':'во транспортот','REN_ELC':'во бруто-потрошувачката на електрична енергија','REN_HEAT_CL':'за греење и ладење'}
topic_by_code={'demo_gind':'Население','demo_mlexpec':'Население','demo_find':'Население','demo_pjanind':'Население','edat_lfse_14':'Образование','edat_lfse_20':'Образование','env_wasmun':'Животна средина','gov_10dd_edpt1':'Јавни финансии','isoc_ci_ifp_iu':'Интернет','lfsa_ergan':'Пазар на труд','lfsa_urgan':'Пазар на труд','nama_10_gdp':'Економија','nama_10_pc':'Економија','nrg_ind_ep':'Енергија','nrg_ind_ren':'Енергија','prc_hicp_aind':'Цени','road_eqs_carhab':'Транспорт','tour_occ_arnat':'Туризам','tour_occ_ninat':'Туризам'}
def define(code,x):
 if code=='demo_gind':return population[x['indic_de']]
 if code=='demo_pjanind':return age_structure[x['indic_de']]
 if code=='demo_find':
  if x['indic_de']=='TOTFERRT':
   return 'вкупната стапка на фертилитет','деца по жена','f'
  return 'просечната возраст на мајките при раѓање','години','f'
 if code=='demo_mlexpec':
  sex={'T':'','M':' кај мажите','F':' кај жените'}[x['sex']]
  return 'очекуваниот животен век '+('при раѓање' if x['age']=='Y_LT1' else 'на возраст од 65 години')+sex,'години','m'
 if code=='nama_10_pc':
  if x['unit']=='CP_EUR_HAB':return 'БДП по жител по тековни цени','евра','m'
  return 'реалната годишна промена на БДП по жител','%','f'
 if code=='nama_10_gdp':
  subject,gender=gdp[x['na_item']]
  if x['unit']=='CP_MEUR':return subject+' по тековни цени','милиони евра',gender
  return 'реалната годишна промена на '+subject,'%','f'
 if code=='prc_hicp_aind':
  return 'промената на годишниот просек на хармонизираниот индекс на цените за '+hicp[x['coicop']],'%','f'
 if code in ('lfsa_urgan','lfsa_ergan','edat_lfse_14','edat_lfse_20'):
  sex={'T':'лицата','M':'мажите','F':'жените'}[x['sex']]
  p=x['age'].removeprefix('Y').replace('-',' до ')
  who=f' кај {sex} од {p} години'
  if code=='lfsa_urgan':return 'стапката на невработеност'+who,'%','f'
  if code=='lfsa_ergan':return 'стапката на вработеност'+who,'%','f'
  if code=='edat_lfse_14':
   if x['wstatus']!='POP':return None
   return 'уделот на млади што предвреме го напуштиле образованието'+who,'%','m'
  return 'уделот на млади кои ниту работеле ниту биле во образование или обука'+who,'%','m'
 if code=='isoc_ci_ifp_iu':
  return 'уделот на лицата што користеле интернет во последните три месеци','%','m'
 if code=='nrg_ind_ren':
  return 'уделот на обновливата енергија '+renewables[x['nrg_bal']],'%','m'
 if code=='nrg_ind_ep':
  if x['unit']!='EUR_KGOE':return None
  return 'енергетската продуктивност','евра по килограм нафтен еквивалент','f'
 if code in ('tour_occ_arnat','tour_occ_ninat'):
  residence={'TOTAL':'','DOM':' на гости што живеат во земјата','FOR':' на гости што живеат во странство'}[x['c_resid']]
  where='во хотели и слични објекти' if x['nace_r2']=='I551' else 'во туристички сместувачки објекти'
  metric='бројот на пристигнувања' if code=='tour_occ_arnat' else 'бројот на ноќевања'
  return f'{metric}{residence} {where}','','m'
 if code=='road_eqs_carhab':
  return 'бројот на патнички автомобили на 1.000 жители','','m'
 if code=='env_wasmun':
  return 'количината на создаден комунален отпад','килограми по жител','f'
 if code=='gov_10dd_edpt1':
  return ('долгот на општата влада' if x['na_item']=='GD' else 'салдото на општата влада'),'% од БДП',('m' if x['na_item']=='GD' else 'n')
 raise ValueError(code)

def fmt(x):
 whole,dot,decimal=format(x,'f').partition('.')
 lead='-' if whole=='-0' else ''
 return lead+f'{int(whole):,}'.replace(',','.')+(','+decimal if dot else '')

def numeral(value):
 return format(value,'f')

master={'sources':[],'evidence':[],'cases':[]}
provenance={'retrieved_on':'2026-12-06','source_attribution':'Eurostat, European Commission','tables':{},'records':{},'batches':{}}
groups=defaultdict(list)
raw_values={}
source_by_id={}
for f in sorted(raw.glob('*.json')):
 packet=json.loads(f.read_bytes(),parse_float=Decimal)
 data=packet['data']
 code=f.stem
 dim=data['id']
 axis=[list(sorted(data['dimension'][name]['category']['index'],key=data['dimension'][name]['category']['index'].get)) for name in dim]
 src='eurostat-'+code.replace('_','-')
 source={'id':src,'title':'Eurostat — '+data['label'],'url':f'https://ec.europa.eu/eurostat/databrowser/view/{code}/default/table?lang=en'}
 coords={}
 series=defaultdict(dict)
 time_index=dim.index('time')
 for index,tuple_row in enumerate(itertools.product(*axis)):
  key=str(index)
  if key not in data['value'] or data.get('status',{}).get(key,''):
   continue
  year=int(tuple_row[time_index])
  dims=tuple_row[:time_index]+tuple_row[time_index+1:]
  value=Decimal(data['value'][key])
  series[dims][year]=(value,tuple_row)
  coords[tuple_row]=value
 windows=[]
 for dimensions,observations in series.items():
  dims=dict(zip((k for k in dim if k!='time'),dimensions))
  geo=dims['geo']
  defined=define(code,dims)
  if not defined:continue
  metric,unit,gender=defined
  # One time window per four-year interval and series.
  for first in (2012,2016,2020,2022):
   years=list(range(first,first+4))
   if first==2020 and all(y in observations for y in range(2022,2026)):
    continue
   if first==2022 and not all(y in observations for y in years):
    continue
   if not all(y in observations for y in years):
    continue
   nums={y:observations[y][0] for y in years}
   shown=(years[0],years[1],years[3]); omitted=years[2]
   if len({nums[y] for y in shown})<3:continue
   windows.append((geo,dims,metric,unit,gender,shown,omitted,nums,{y:observations[y][1] for y in years}))
 if not windows:continue
 # Keep MK observations and balance the representation of other geographies.
 by_country=defaultdict(list)
 for row in windows:by_country[row[0]].append(row)
 for items in by_country.values():rng.shuffle(items)
 selected=by_country.pop('MK',[])[:60]
 while any(by_country.values()) and len(selected)<120:
  for items in by_country.values():
   if items and len(selected)<120:selected.append(items.pop())
 source_by_id[src]=source
 master['sources'].append(source)
 raw_values[src]=coords
 provenance['tables'][src]={'query':packet['query'],'coordinates':dim,'topic':topic_by_code[code]}
 for n,(geo,dims,metric,unit,gender,shown,omitted,nums,cells) in enumerate(selected,1):
  place=names[geo]
  tail=f' во {place}'
  rid=f"eu-{code.replace('_','-')}-{n:03d}"
  passage=f'{place}. '+('' if not unit else f'Единица: {unit}. ')+('; '.join(f'{y}: {fmt(nums[y])}' for y in shown))+'.'
  record={'id':rid,'title':metric[:1].upper()+metric[1:],'text':passage,'language':'mk','location':', '.join(f'{k}={v}' for k,v in dims.items())+'; '+', '.join(map(str,shown)),'source_id':src}
  a,b,c=shown
  x,y=rng.choice([(a,b),(b,c),(a,c)])
  true_comparison=nums[y]>nums[x]
  correct_value=nums[x]
  ending={'m':'изнесувал','f':'изнесувала','n':'изнесувало','p':'изнесувале'}[gender]
  def exact(year,val):
   end=(' '+unit if unit else '')
   return f'Во {year} година {metric}{tail} {ending} {fmt(val)}{end}.',{'type':'exact','year':year,'value':numeral(val)}
  def greater(first,second,up):
   verb={'m':'бил','f':'била','n':'било','p':'биле'}[gender]
   word={'m':'поголем','f':'поголема','n':'поголемо','p':'поголеми'}[gender] if up else {'m':'помал','f':'помала','n':'помало','p':'помали'}[gender]
   return f'Во {first} година {metric}{tail} {verb} {word} отколку во {second} година.',{'type':'comparison','years':[first,second],'larger':up}
  if n%2:
   pos=exact(x,correct_value)
   neg=greater(y,x,not true_comparison)
  else:
   pos=greater(y,x,true_comparison)
   neg=exact(y,correct_value)
  nei=exact(omitted,rng.choice([nums[omitted],nums[b]])) if n%3 else greater(omitted,c,rng.choice([True,False]))
  tagged=[(pos,'поткрепено'),(neg,'противречи на доказите'),(nei,'недоволно докази')]
  rng.shuffle(tagged)
  cases=[]
  rules={}
  for i,((claim,rule),verdict) in enumerate(tagged,1):
   cid=f'{rid}-{i}'
   cases.append({'id':cid,'claim':claim,'verdict':verdict,'evidence_ids':[rid]})
   rules[cid]=rule
  provenance['records'][rid]={'source_id':src,'topic':topic_by_code[code],'geo':geo,'visible_years':shown,'withheld_year':omitted,'cells':{str(y):{'key':list(cells[y]),'value':numeral(nums[y])} for y in nums},'rules':rules}
  master['evidence'].append(record)
  master['cases'].extend(cases)
  groups[omitted].append((record,cases,src,topic_by_code[code]))

def size(e):
 return len(f"ID: {e['id']}\nНаслов: {e['title']}\nТекст: {e['text']}\n\n".encode('utf-8'))
bins=[]
for hidden,items in sorted(groups.items(),reverse=True):
 per_topic=defaultdict(list)
 rng.shuffle(items)
 for entry in items:per_topic[entry[3]].append(entry)
 sequence=[]
 while any(per_topic.values()):
  for queue in per_topic.values():
   if queue:sequence.append(queue.pop())
 bucket=[]; used=0
 for entry in sequence:
  cost=size(entry[0])
  if bucket and (used+cost>3900 or len(bucket)>=14):
   bins.append(bucket); bucket=[]; used=0
  bucket.append(entry); used+=cost
 if bucket:bins.append(bucket)
bins.sort(key=lambda b:(len({x[3] for x in b})+sum(provenance['records'][x[0]['id']]['geo']=='MK' for x in b),len({x[3] for x in b}),len(b)),reverse=True)
batches=[]
for tile in bins:
 cases=[c for _,cs,_,_ in tile for c in cs]
 rng.shuffle(cases)
 e=[e for e,_,_,_ in tile]
 s=[source_by_id[k] for k in sorted({r['source_id'] for r in e})]
 batches.append({'sources':s,'evidence':e,'cases':cases})

case_map={c['id']:c for c in master['cases']}
assert len(case_map)==len(master['cases'])
duplicates=Counter(c['claim'] for c in master['cases'])
assert all(x==1 for x in duplicates.values()),[t for t,n in duplicates.items() if n>1][:4]
all_cases=[]
for batch in batches:
 assert sum(size(e) for e in batch['evidence'])<=3900
 ids={e['id'] for e in batch['evidence']}
 omitted={provenance['records'][i]['withheld_year'] for i in ids}
 assert len(omitted)==1
 assert all(not omitted.intersection(provenance['records'][i]['visible_years']) for i in ids)
 for c in batch['cases']:
  assert c['evidence_ids'][0] in ids
  all_cases.append(c['id'])
assert len(all_cases)==len(set(all_cases))==len(case_map)
for record in master['evidence']:
 audit=provenance['records'][record['id']]
 visible={y:Decimal(audit['cells'][str(y)]['value']) for y in audit['visible_years']}
 for cell in audit['cells'].values():
  assert Decimal(cell['value'])==raw_values[audit['source_id']][tuple(cell['key'])]
 for caseid,rule in audit['rules'].items():
  if rule['type']=='exact':
   y=rule['year']
   present=y in visible
   matches=present and Decimal(rule['value'])==visible[y]
  else:
   a,b=rule['years']
   present=a in visible and b in visible
   matches=present and (visible[a]>visible[b] if rule['larger'] else visible[a]<visible[b])
  verdict=('поткрепено' if matches else 'противречи на доказите') if present else 'недоволно докази'
  assert case_map[caseid]['verdict']==verdict
summary={'cases':len(master['cases']),'verdicts':dict(Counter(c['verdict'] for c in master['cases'])),'passages':len(master['evidence']),'source_tables':len(master['sources']),'topics':len(set(t['topic'] for t in provenance['tables'].values())),'geographies':dict(Counter(r['geo'] for r in provenance['records'].values())),'batches':len(batches),'starter_cases':len(batches[0]['cases']),'starter_topics':len({x[3] for x in bins[0]}),'starter_mk_cases':3*sum(provenance['records'][x[0]['id']]['geo']=='MK' for x in bins[0]),'byte_max':max(sum(size(e) for e in b['evidence']) for b in batches)}
print(json.dumps(summary,ensure_ascii=False,indent=2))
print(*(c['claim'] for c in batches[0]['cases'][:5]),sep='\n')
if sys.argv[-1]=='write':
 out=Path('data/eurostat')
 out.mkdir(exist_ok=True)
 def dump(value):return json.dumps(value,ensure_ascii=False,indent=2)+'\n'
 (out/'eurostat-v1.json').write_bytes(dump(master).encode())
 (out/'starter.json').write_bytes(dump(batches[0]).encode())
 provenance['summary']=summary
 with ZipFile(out/'batches.zip','w',ZIP_DEFLATED,compresslevel=7) as z:
  for i,b in enumerate(batches,1):
   name=f'batch-{i:03d}/data/pilot-v1.json'
   z.writestr(name,dump(b))
   provenance['batches'][name]={'cases':len(b['cases']),'passages':len(b['evidence'])}
  z.writestr('provenance.json',dump(provenance))
