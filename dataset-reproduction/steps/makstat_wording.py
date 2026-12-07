import hashlib, io, json, re, sys
from collections import Counter
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

sys.stdout.reconfigure(encoding='utf-8')
root=Path('data/makstat')
master=json.loads((root/'makstat-v1.json').read_bytes())
with ZipFile(root/'batches.zip') as archive:
    documents={name:json.loads(archive.read(name)) for name in archive.namelist()}
meta=documents['provenance.json']
records={e['id']:e for e in master['evidence']}
sources={s['id']:s for s in master['sources']}

museum_places={'Вкупно':'во музеите во Северна Македонија','Јавен локален':'во јавните локални музеи','Јавен национален':'во јавните национални музеи','Општ':'во музеите од општ тип','Специјализиран':'во специјализираните музеи'}
museum_objects={'Археолошки':'археолошки предмети','Ботанички':'ботанички предмети','Геолошки':'геолошки предмети','Други':'предмети во категоријата „други“','Етнолошки':'етнолошки предмети','Зоолошки':'зоолошки предмети','Изложени предмети':'изложени предмети','Инвентарирани предмети - вкупно':'инвентарирани предмети','Историски':'историски предмети','Неинвентарирани предмети':'неинвентарирани предмети','Палеонтолошки':'палеонтолошки предмети','Технички':'технички предмети','Уметнички':'уметнички предмети'}
museum_rooms={'Вкупно':'музејски простории','Депоа':'музејски депоа','Други простории':'други музејски простории','Изложбени простории':'изложбени простории','Конзерваторско-препараторски лаборатории':'лаборатории за конзервација и препарација'}
communal={'Гума':'гумен отпад','Хартија':'хартиен отпад','Стакло':'стаклен отпад','Пластика':'пластичен отпад','Метал (железо, челик, алуминиум)':'метален отпад','Органски отпад (храна, лисја и сл.)':'органски отпад','Текстил':'текстилен отпад','Измешан комунален отпад':'мешан комунален отпад','Останато':'отпад во категоријата „останато“','Република Северна Македонија':'отпад во Северна Македонија'}
jobs={
 'Доселени':'доселени лица','Отселени':'отселени лица','Умрени':'починати лица','Население':'жители','Население - непозната возраст':'жители со непозната возраст',
 'Наставници во основното образование':'наставници во основното образование','Наставници во средното образование':'наставници во средното образование','Наставници во високото образование':'наставници во високото образование',
 'Деца во јавни установи за згрижување и воспитание на деца - детски градинки':'деца згрижени во јавни градинки',
 'Корисници на социјална парична помош (број на домаќинства)':'домаќинства што користеле социјална парична помош',
 'Вработени инвалиди во организации за професионална рехабилитација':'вработени лица со попреченост во организации за професионална рехабилитација',
 'Неактивно население (население на возраст од 15 години и повеќе)':'економски неактивни лица на возраст од 15 години нагоре',
 'Број на ученици кои запишале I година средно образование':'ученици запишани во прва година средно образование',
 'Број на студенти кои првпат се запишале I година високо образование, државјани на РМ':'студенти со македонско државјанство кои првпат се запишале во прва година на високо образование',
 'Вкупно запишани студенти,државјани на РМ':'запишани студенти со македонско државјанство',
}
online_groups={'Високо образование':'лицата со високо образование','Средно образование':'лицата со средно образование','Основно или пониско образование':'лицата со основно или пониско образование','Други неактивни':'другите економски неактивни лица','Тип на населено место_Градско':'жителите на градските населени места','Тип на населено место_Останато':'жителите на останатите населени места','Ученици/студенти':'учениците и студентите','Возрасна група 15-24':'лицата од 15 до 24 години','Возрасна група 25-54':'лицата од 25 до 54 години','Возрасна група 55-74':'лицата од 55 до 74 години','Вкупно лица (15-74) кои користеле интернет, последните 3 месеци':'лицата на возраст од 15 до 74 години'}
online_actions={'Интернет-банкарство':'користеле интернет-банкарство','Праќање/примање е-пошта':'праќале или примале е-пошта','Учество во социјални мрежи':'учествувале на социјални мрежи','Читање или симнување онлајн весници, списанија':'читале или преземале весници и списанија онлајн','Барање информации поврзани со здравјето':'барале здравствени информации','Барање работа/аплицирање':'барале работа или аплицирале','Ставање на лично креирана содржина на веб-страници':'објавувале своја содржина на веб-страници','Телефонирање преку интернет/видео-повици (преку вебкам)':'се јавувале преку интернет или имале видеоповици','Наоѓање информации за производи/услуги':'барале информации за производи или услуги','Користење услуги поврзани со патување и сместување':'користеле онлајн услуги за патување или сместување','Слушање веб-радио или гледање веб-телевизија':'слушале веб-радио или гледале веб-телевизија','Учење - следење онлајн курсеви':'следеле онлајн курсеви','Продажба на производи/услуги, на пр.: преку аукции (eBay)':'продавале производи или услуги онлајн','Симнување софтвер (се искл.софтер за игри)':'преземале софтвер, со исклучок на игри','Играње/симнување игри, слики, филмови или музика':'играле или преземале игри, или преземале слики, филмови или музика'}

def sector_name(value):
    value=re.sub(r'^(?:[А-ЯЃЌЉЊЏЅЈA-Z](?:, [А-ЯЃЌЉЊЏЅЈA-Z])*(?: и [А-ЯЃЌЉЊЏЅЈA-Z])?|\d{2})\s+', '', value)
    if value.startswith('ОДруги'):
        value=value[1:]
    return value.lower() if value.isupper() else value[:1].lower()+value[1:]

def sex_suffix(values):
    sex=values.get('Пол','вкупно').lower()
    return '' if sex=='вкупно' else f' кај {sex}те'

def vehicle_phrase(values):
    name=values['Вид на возило']
    return 'возила' if name=='Вкупно' else name.lower()

def age_phrase(label):
    if label.startswith('Вкупно'):
        return ''
    if label.lower().startswith('под'):
        return 'помлади од 20 години'
    if label=='55 и повеќе':
        return 'на возраст од 55 години нагоре'
    a,b=label.split('-')
    return f'на возраст од {a} до {b} години'

def rendering(e, values):
    source_number=int(e['source_id'].split('-')[-1])
    data=e['text']
    scope=''
    unit=''
    gender='m'
    action=None
    if source_number==1:
        crime=values['Кривично дело'].lower()
        decision=values.get('Вид на одлука')
        people='жени' if values.get('Пол')=='Жени' else 'полнолетни лица'
        if not decision or decision=='Вкупно':
            noun=f'пријавени {people} за „{crime}“'
        elif decision=='Вкупно познати сторители':
            noun=f'пријавени полнолетни лица со познат идентитет за „{crime}“'
        else:
            ending={'Запрена истрага':'била запрена истрагата','Отфрлена пријава':'била отфрлена пријавата','Поднесен обвинителен акт/предлог':'бил поднесен обвинителен акт или предлог'}[decision]
            noun=f'лица пријавени за „{crime}“ за кои {ending}'
        subject='бројот на '+noun
    elif source_number==2:
        sector=sector_name(values['Сектор'])
        measure=values['Мерки']
        scope='' if sector in ('вкупно','бруто-домашен производ') else f' за секторот „{sector}“'
        descriptions={'учество во БДП (%)':('уделот во БДП','%','m'),'имплицитни дефлатори (%)':('имплицитниот дефлатор','%','m'),'волуменски индекси (во однос на истиот период од претходната година %)':('индексот на обемот во однос на претходната година','%','m'),'по цени од претходната година (мил. денари)':('бруто-вредноста по цени од претходната година','милиони денари','f'),'референтна 2021 година (мил. денари)':('бруто-вредноста со 2021 како референтна година','милиони денари','f'),'тековни цени (мил. денари)':('бруто-вредноста по тековни цени','милиони денари','f')}
        subject,unit,gender=descriptions[measure]
        if unit=='милиони денари':
            base='бруто-додадената вредност'
            if sector=='бруто-домашен производ':
                base='БДП'
                gender='m'
            elif sector=='нето-даноци на производи':
                base='нето-даноците на производи'
                gender='p'
            if measure.startswith('по цени'):
                subject=base+' по цени од претходната година'
            elif measure.startswith('референтна'):
                subject=base+' со 2021 како референтна година'
            else:
                subject=base+' по тековни цени'
            if sector in {'додадена вредност','нето-даноци на производи','бруто-домашен производ','вкупно'}:
                scope=' во Северна Македонија'
        elif sector in {'додадена вредност','нето-даноци на производи','бруто-домашен производ','вкупно'}:
            scope=f' за {sector} во Северна Македонија'
        subject+=scope
    elif source_number in (3,11):
        where=museum_places[values['Вид на музејот']]
        subject=f'бројот на посетители {where}'
        action=lambda q: f'имало {q} посетители {where}'
    elif source_number==4:
        place=values['Општина']
        where='во Северна Македонија' if place.startswith('Република') else f'во општина {place}'
        group={'жени':'наставнички','мажи':'наставници мажи','вкупно':'наставници'}[values['Пол'].lower()]
        subject=f'бројот на {group} во основните училишта {where}'
        action=lambda q:f'во основните училишта {where} имало {q} {group}'
    elif source_number==5:
        label=values['Показател']
        suffix=sex_suffix(values)
        if label.startswith(('Стапка','Стапки','Очекувано','Просечна','Корисници на интернет','Корисници на компјутер')):
            if 'во (%)' in label:
                unit='%'
                activity='користеле интернет' if 'интернет' in label else 'користеле компјутер'
                group='лицата' if not suffix else suffix.removeprefix(' кај ')
                age_range=re.search(r'\((\d+)\s*-\s*(\d+)\)',label)
                subject=f'уделот на {group} од {age_range[1]} до {age_range[2]} години што {activity}'
            else:
                subject=label.lower()+suffix
                gender='f' if label.startswith(('Стапка','Стапки','Просечна')) else 'n'
                subject=subject.replace('стапка на морталитет','стапка на смртност').replace('стапки на морталитет','стапката на смртност').replace('просечна возраст','просечната возраст').replace('очекувано траење','очекуваното траење')
                if subject.startswith('стапка '):
                    subject=subject.replace('стапка ','стапката ',1)
                if label.startswith('Просечна') or label.startswith('Очекувано'):
                    unit='години'
        else:
            noun=jobs.get(label,label.lower()).replace('државјани на рм','со македонско државјанство').replace('население на возраст','лица на возраст').replace('население -','жители со').replace('население на','жители на')
            if label in {'Обвинети','Осудени','Живородени','Доселени','Отселени','Умрени','Невработени без образование'} and suffix:
                noun={'Обвинети':'обвинети','Осудени':'осудени','Живородени':'живородени','Доселени':'доселени','Отселени':'отселени','Умрени':'починати','Невработени без образование':'невработени'}[label]+' '+values['Пол'].lower()
                if label=='Невработени без образование':
                    noun+=' без образование'
                suffix=''
            subject=f'бројот на {noun}{suffix}'
        subject+=' во Северна Македонија'
    elif source_number==6:
        if 'Тонски' in values['Единица мерка']:
            subject='обемот на цевководниот превоз на гас во тонски километри'
            unit='илјади тонски километри'
        else:
            subject='количината на гас пренесена преку цевководи'
            gender='f'
            unit='илјади тони'
    elif source_number==7:
        category=values['Според видот на незгоди']
        kinds={'Други':'други железнички незгоди','Лизгање од шини':'излетувања од шини','Незгоди -вкупно':'железнички незгоди','Незгоди на лица предизвикани од возниот парк во движење':'незгоди со лица предизвикани од железнички возила во движење','Незгоди на патни премини, раскрсници':'железнички незгоди на патни премини и раскрсници','Пожар во возниот парк':'пожари во возниот парк на железницата'}
        noun=kinds[category]
        subject='бројот на '+noun
        action=lambda q:f'имало {q} {noun}'
    elif source_number in (8,13):
        noun=vehicle_phrase(values)
        location=values['Општини']
        where='во Северна Македонија' if location.startswith('Република') else f'во општина {location}'
        if source_number==13:
            subject=f'бројот на првпат регистрирани {noun} {where}'
            action=lambda q:f'{where} првпат биле регистрирани {q} {noun}'
        else:
            subject=f'бројот на регистрирани {noun} {where}'
            action=lambda q:f'{where} имало {q} регистрирани {noun}'
    elif source_number==9:
        noun=values['Добиток/живина/пчелни семејства'].lower()
        region=values['Регион']
        where='во Северна Македонија' if region.startswith('Република') else 'во '+region.replace(' регион','от регион')
        subject=f'бројот на {noun} {where}'
        action=lambda q:f'{where} имало {q} {noun}'
    elif source_number==10:
        label=values['Број на градежни објекти, видови и инвеститор']
        category=next((part for part in ['високоградба','нискоградба','реконструкција'] if part in label),'')
        noun='одобренија за '+(category or 'градење')
        who=' за деловни субјекти' if 'деловен субјект' in label.lower() else ' за физички лица' if 'физичко лице' in label.lower() else ''
        subject=f'бројот на издадени {noun}{who} во Северна Македонија'
        action=lambda q:f'во Северна Македонија биле издадени {q} {noun}{who}'
    elif source_number==12:
        place=values['Општина']
        where='во Северна Македонија' if place.startswith('Република') else f'во општина {place}'
        country=values['Земја']
        if country.strip().casefold() in {'вкупно','сите земји','вкупно странски туристи','вкупно странски','вкупно странски земји','странски туристи','странски'}:
            visitors='туристи' if country.casefold() in {'вкупно','сите земји'} else 'странски туристи'
        elif country.lower().startswith('домашни') or country.startswith('Република'):
            visitors='домашни туристи'
        else:
            visitors='туристи од '+country
        nights=values['Број на туристи / Број на ноќевања']=='Број на ноќевања'
        noun=f'ноќевања на {visitors}' if nights else visitors
        subject=f'бројот на {noun} {where}'
        action=lambda q:f'{where} имало {q} {noun}'
    elif source_number==14:
        noun=communal[values['Вид']]
        subject=f'количината на собран {noun}'
        gender='f'
        unit='тони'
        action=lambda q:f'биле собрани {q} {noun}'
    elif source_number==15:
        sector=sector_name(values['Сектори / оддели'])
        where='во Северна Македонија' if sector in ('вкупно','вкупно република северна македонија') else f'во секторот „{sector}“ во Северна Македонија'
        noun={'мажи':'вработени мажи','жени':'вработени жени','вкупно':'вработени'}[values['Пол'].lower()]
        subject=f'бројот на {noun} {where}'
        action=lambda q:f'{where} имало {q} {noun}'
    elif source_number==16:
        where=museum_places[values['Вид на музејот']]
        noun=museum_objects[values['Предмети']]
        subject=f'бројот на {noun} {where}'
        action=lambda q:f'{where} имало {q} {noun}'
    elif source_number==17:
        label=values['Категории']
        subject,gender={'Бруто-домашен производ (пазарни цени)':('БДП по пазарни цени','m'),'Бруто-вредност на производството (основни цени)':('бруто-вредноста на производството по основни цени','f'),'Бруто-додадена вредност (основни цени)':('бруто-додадената вредност по основни цени','f'),'Даноци на производи, нето':('нето-даноците на производи','p'),'Меѓуфазна потрошувачка':('меѓуфазната потрошувачка','f')}[label]
        subject+=' во Северна Македонија по тековни цени'
        unit='милиони денари'
    elif source_number==18:
        place=values['Општина']
        where='во Северна Македонија' if place.startswith('Република') else f'во општина {place}'
        duration=values['Траење на бракот']
        duration='од '+re.sub(r'\s*-\s*',' до ',duration) if re.match(r'\d+\s*-\s*\d+',duration) else duration
        desc='' if duration=='Вкупно' else f' што траеле {duration}'
        subject=f'бројот на разведени бракови{desc} {where}'
        action=lambda q:f'{where} биле разведени {q} бракови{desc}'
    elif source_number==19:
        bride=age_phrase(values['Возраста на невеста'])
        groom=age_phrase(values['Возраст на младоженец'])
        parts=[]
        if bride:
            parts.append('невести '+bride)
        if groom:
            parts.append('младоженци '+groom)
        desc=' со '+' и '.join(parts) if parts else ''
        subject=f'бројот на склучени бракови{desc} во Северна Македонија'
        action=lambda q:f'во Северна Македонија биле склучени {q} бракови{desc}'
    elif source_number==20:
        label=values['Корисници на интернет - во последните 3 месеци']
        noun=online_groups.get(label,label.lower()+'те')
        subject=f'уделот на {noun} што користеле интернет во последните три месеци'
        action=lambda q:f'{q} од {noun} користеле интернет во последните три месеци'
        unit='%'
    elif source_number==21:
        noun=museum_rooms[values['Простории/Површина']]
        where=museum_places[values['Вид на музејот']]
        if values['Место']=='Површина':
            subject=f'вкупната површина на {noun} {where}'
            gender='f'
            unit='квадратни метри'
        else:
            subject=f'бројот на {noun} {where}'
            action=lambda q:f'{where} имало {q} {noun}'
    elif source_number==22:
        label=values['Користење интернет во последните 3 месеци, по видови намени']
        activity=online_actions[label]
        noun='корисниците на интернет на возраст од 15 до 74 години'
        subject=f'уделот на {noun} што {activity} во последните три месеци'
        action=lambda q:f'{q} од {noun} {activity} во последните три месеци'
        unit='%'
    elif source_number==23:
        kind={'Неопасен отпад':'создаден неопасен отпад','Опасен отпад':'создаден опасен отпад','Создаден отпад':'создаден отпад'}[values['Индикатор']]
        sector=sector_name(values['Сектор'])
        where='во Северна Македонија' if sector=='вкупно' else f'во секторот „{sector}“'
        subject=f'количината на {kind} {where}'
        gender='f'
        unit='тони'
        action=lambda q:f'{where} биле создадени {q} {kind.removeprefix("создаден ")}'
    else:
        raise ValueError(source_number)
    return subject,gender,unit,action,scope

def cap(text):
    return text[:1].upper()+text[1:]

def numeric(value):
    integer,dot,decimals=value.partition('.')
    nice=f'{int(integer):,}'.replace(',','.')
    if integer=='-0':
        nice='-0'
    return nice+(','+decimals if dot else '')

rewritten={}
for c in master['cases']:
    record=records[c['evidence_ids'][0]]
    detail=meta['records'][record['id']]
    scope=detail['scope']
    fields=dict(re.findall(r'(?:^|; )([^:;]+): (.*?)(?=; [^:;]+: |$)',scope))
    subject,gender,unit,action,extra=rendering(record,fields)
    rule=detail['rules'][c['id']]
    is_school=bool(re.search(r'\b\d{4}/\d{4}:',record['text']))
    is_tourism=record['source_id']=='makstat-12'
    is_online=record['source_id']=='makstat-22'
    def when(y):
        if is_school:
            return f'учебната {y}/{y+1} година'
        elif is_tourism:
            return f'{fields["Месец"].lower()} {y} година'
        elif is_online:
            return f'првото тримесечје на {y} година'
        return f'{y} година'
    if rule['type']=='exact':
        quantity=numeric(rule['value'])+(' '+unit if unit else '')
        statement=action(quantity) if action else f'{subject} '+{'m':'изнесувал','f':'изнесувала','n':'изнесувало','p':'изнесувале'}[gender]+f' {quantity}'
        text=f'Во {when(rule["year"])} {statement}.'
    else:
        first,second=rule['years']
        verb={'m':'бил','f':'била','n':'било','p':'биле'}[gender]
        comparison=({'m':'поголем','f':'поголема','n':'поголемо','p':'поголеми'} if rule['larger'] else {'m':'помал','f':'помала','n':'помало','p':'помали'})[gender]
        if int(c['id'][-1])%2:
            text=f'Во {when(first)} {subject} {verb} {comparison} отколку во {when(second)}.'
        else:
            text=f'{cap(subject)} во {when(first)} {verb} {comparison} отколку во {when(second)}.'
    assert 'МАКСТАТ' not in text.upper() and 'ДРЖАВЕН ЗАВОД' not in text.upper()
    assert not re.search(r'\b(?:Во|во) во\b|\s{2,}',text)
    assert text!=c['claim']
    if rule['type']=='exact':
        from decimal import Decimal
        assert Decimal(numeric(rule['value']).replace('.','').replace(',','.'))==Decimal(rule['value'])
    rewritten[c['id']]=text

print('Rewritten:',len(rewritten))
counts=Counter(rewritten.values())
print('Exact duplicates:', [t for t,k in counts.items() if k>1][:20])
for source_number in range(1,24):
    matches=[text for id,text in rewritten.items() if id.startswith(f'ms-{source_number:02d}-')]
    print(source_number, matches[0],matches[1])
for c in master['cases']:
    if c['evidence_ids'][0] in ['ms-19-074','ms-19-075','ms-19-076'] and c['verdict']=='поткрепено':
        print(c['evidence_ids'][0], rewritten[c['id']])

if sys.argv[-1]=='write':
    def json_text(obj):
        return json.dumps(obj,ensure_ascii=False,indent=2)+'\n'
    def revise(dataset):
        for c in dataset['cases']:
            c['claim']=rewritten[c['id']]
    def immutable_fingerprint(dataset):
        parts={k:v for k,v in dataset.items() if k!='cases'}
        parts['cases']=[{k:v for k,v in row.items() if k!='claim'} for row in dataset['cases']]
        return hashlib.sha256(json_text(parts).encode()).hexdigest()
    checks_before={'master':immutable_fingerprint(master)}
    for name,obj in documents.items():
        if name.endswith('/data/pilot-v1.json'):
            checks_before[name]=immutable_fingerprint(obj)
    revise(master)
    for name,obj in documents.items():
        if name.endswith('/data/pilot-v1.json'):
            revise(obj)
            assert obj['cases']
    starter=documents['batch-001/data/pilot-v1.json']
    meta['claim_wording_revision']='Source-free Macedonian prose, 2026-12-06'
    buffer=io.BytesIO()
    with ZipFile(buffer,'w',ZIP_DEFLATED,compresslevel=7) as z:
        for name,obj in documents.items():
            z.writestr(name,json_text(obj))
    (root/'makstat-v1.json').write_bytes(json_text(master).encode('utf-8'))
    (root/'starter.json').write_bytes(json_text(starter).encode('utf-8'))
    (root/'batches.zip').write_bytes(buffer.getvalue())
    saved_master=json.loads((root/'makstat-v1.json').read_bytes())
    assert checks_before['master']==immutable_fingerprint(saved_master)
    with ZipFile(root/'batches.zip') as z:
        assert z.testzip() is None
        seen={}
        for name in z.namelist():
            if name.endswith('/data/pilot-v1.json'):
                batch=json.loads(z.read(name))
                assert checks_before[name]==immutable_fingerprint(batch)
                for case in batch['cases']:
                    assert case['id'] not in seen
                    seen[case['id']]=case['claim']
        assert seen==rewritten
        assert json.loads(z.read('batch-001/data/pilot-v1.json'))==json.loads((root/'starter.json').read_bytes())
    assert len(set(rewritten.values()))==5430
    print('PASS: master, starter and archive agree. Evidence, IDs, verdicts and batch membership preserved.')
