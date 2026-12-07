import json,sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
out=Path('data/public-claims')
sources={}
evidence={}
cases=[]
def source(id,title,url,date=None):
 sources[id]={'id':id,'title':title,'url':url}
 if date:sources[id]['published_at']=date
def passage(id,title,text,location,source_id):
 evidence[id]={'id':id,'title':title,'text':text,'location':location,'language':'mk','source_id':source_id}
def case(claim,verdict,evidence_id,claim_source_id):
 cases.append({'id':f'pub-{len(cases)+1:02d}','claim':claim,'verdict':verdict,'evidence_ids':[evidence_id],'claim_source_id':claim_source_id})
S='поткрепено'
R='противречи на доказите'
N='недоволно докази'

source('stats-census','Државен завод за статистика — Попис 2021, прв сет на податоци','https://www.stat.gov.mk/PrikaziSoopstenie.aspx?id=146&rbr=13929','2022-03-30')
source('press-population','Утрински Весник — Статистички портрет на 35 години независна Македонија','https://utrinskivesnik.mk/statistichki-portret-na-35-godini-nezavisna-makedoni-a-pomoderna-i-pobogata-no-so-se-pomalku-zhiteli/')
source('fb-census','Објава на Фејсбук за Пописот 2021, документирана од Вистиномер','https://vistinomer.mk/objava-na-fejsbuk-manipulira-so-paushalni-podatoci-za-popisot/')
passage('census-residence','Резидентно население на Пописот 2021','Пописот евидентирал 1.836.713 резиденти. Од нив, 58,44 % се изјасниле како Македонци и 24,30 % како Албанци.','Главни поенти, вкупно резидентно население и етничка припадност','stats-census')
case('Според Пописот од 2021 година, Северна Македонија имала 1.836.713 резидентни жители.',S,'census-residence','press-population')
case('На Пописот од 2021 година, меѓу 63 и 64 проценти од резидентите биле евидентирани како Македонци.',R,'census-residence','fb-census')
source('stats-census-ethnicity','Државен завод за статистика — Попис 2021, население според етничка припадност','https://www.stat.gov.mk/publikacii/2022/POPIS_DZS_web_MK.pdf#page=35')
passage('census-admin-data','Лица опфатени преку административни извори','За 132.260 резиденти на Пописот 2021 податоците се преземени од административни извори. За таа група нема пописен податок за етничка припадност.','Стр. 35, вкупно и ред за административни извори','stats-census-ethnicity')
case('Околу 70 проценти од лицата попишани преку административни извори во 2021 година биле Македонци.',N,'census-admin-data','fb-census')

source('stats-gdp-2025','Државен завод за статистика — БДП во 2025, претходни податоци','https://www.stat.mk/mk/stat/економија-и-финансии/bruto-domashen-proizvod/bruto-domashen-proizvod/bruto-domashen-proizvod-2025-godina-pretkhodni-podatofi/','2026-10-30')
source('press-gdp','Нова Македонија — БДП достигна 1.105 милијарди денари','https://novamakedonija.com.mk/ekonomija/bdp-dostigna-1-105-milijardi-denari-investiciite-porasnale-za-96-procenti/')
passage('gdp-2025-capita','БДП во 2025 година','Претходните податоци за 2025 година покажуваат БДП по жител од 9.859 евра и реален годишен раст од 3,8 %.','Главни поенти, соопштение од 30 октомври 2026','stats-gdp-2025')
case('Во 2025 година БДП по жител во Северна Македонија изнесувал 9.859 евра според претходните податоци.',S,'gdp-2025-capita','press-gdp')

source('fb-exchange','Објава на Фејсбук за курсот на еврото, документирана од Вистиномер','https://vistinomer.mk/ne-e-pokachen-kursot-na-evroto/')
source('nbrm-exchange','Народна банка — курсна листа за 8 декември 2022','https://www.nbrm.mk/KLServiceNOV/GetExchangeRate?StartDate=08.12.2022&EndDate=08.12.2022&format=json','2022-12-08')
passage('eur-mkd-20221208','Курс на еврото на 8 декември 2022','На 8 декември 2022 година средниот курс за едно евро изнесувал 61,6748 денари.','GetExchangeRate, 08.12.2022, EUR, поле sreden','nbrm-exchange')
case('На 8 декември 2022 година едно евро вредело 62,06 денари по средниот курс.',R,'eur-mkd-20221208','fb-exchange')

source('stats-vehicles','Државен завод за статистика — Регионите во Република Северна Македонија, 2026','https://www.stat.mk/media/2u5aosfp/regionite-vo-rm-2026-web.pdf#page=95')
passage('cars-per-thousand','Регистрирани патнички автомобили','На 1.000 жители во Северна Македонија имало 318 регистрирани патнички автомобили во 2024, а 338 во 2025 година.','Стр. 95, графикон за регистрирани патнички автомобили','stats-vehicles')
case('Во 2025 година во Северна Македонија имало 338 регистрирани патнички автомобили на 1.000 жители.',S,'cars-per-thousand','press-population')

source('fb-jsp','Објава на Фејсбук за картичка на ЈСП, документирана од Вистиномер','https://vistinomer.mk/izmama-jsp-ne-nudi-besplaten-prevoz-shest-meseci-za-120-denari/')
source('jsp-warning-vistinomer','Вистиномер — предупредување на ЈСП за лажна Фејсбук-страница','https://vistinomer.mk/izmama-jsp-ne-nudi-besplaten-prevoz-shest-meseci-za-120-denari/','2025-08-22')
passage('jsp-card-aug-2025','Картички за јавен превоз во Скопје','Во август 2025 ЈСП Скопје соопштило дека нема поврзаност со страницата што ја рекламирала шестмесечната карта од 120 денари.','Соопштение на ЈСП пренесено во проверката','jsp-warning-vistinomer')
case('Во август 2025 година ЈСП Скопје нудело картичка за шест месеци неограничен превоз за 120 денари.',R,'jsp-card-aug-2025','fb-jsp')

source('press-buses','Слободен печат — Речиси цела автобуска флота во Македонија е зависна од дизел','https://www.slobodenpecat.mk/rechisi-cela-avtobuska-flota-vo-makedonija-e-zavisna-od-dizel-samo-15-avtobusi-se-elektrichni/')
source('eurostat-buses-public','Eurostat — Buses and motor coaches by type of motor energy','https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/road_eqs_busmot?lang=EN&geo=MK&time=2024')
passage('bus-fleet-fuel','Автобуси по вид на погон','Во 2024 година во Северна Македонија биле пријавени 3.690 автобуси и моторни автобуси. На електричен погон биле 15, а на дизел 3.609.','road_eqs_busmot, geo=MK, time=2024, mot_nrg=TOTAL/ELC/DIE','eurostat-buses-public')
case('Во 2024 година само 15 од регистрираните автобуси во Северна Македонија биле електрични.',S,'bus-fleet-fuel','press-buses')

source('fb-census-law','Фејсбук-објава на Александар Пандов, документирана од Вистиномер','https://vistinomer.mk/kontraspin-pandov-udri-so-kloci-po-popisot/')
source('census-law','Закон за Попис 2021 — Службен весник бр. 19/2021','https://www.stat.gov.mk/Dokumenti/ZakonZaPopis_mk.pdf#page=8','2021-01-25')
passage('census-registration-penalty','Казни за одбивање да се дадат пописни податоци','Член 51 од Законот за Попис 2021 предвидува глоба од 200 до 300 евра за одбивање да се дадат бараните податоци. Член 49 предвидува најмалку пет години затвор за учесник во пописот или службено лице што ги уништило, прикрило, оштетило или преправило внесените податоци.','Членови 49 и 51, стр. 8 од PDF','census-law')
case('За одбивање да се дадат податоци за Пописот 2021 била предвидена казна од пет години затвор.',R,'census-registration-penalty','fb-census-law')

source('press-tourism','МКД.МК — Статистички портрет на 35 години независна Македонија','https://mkd.mk/makedonija/pomoderna-i-pobogata-no-so-se-pomalku-zhiteli-statistichki-portret-na-35-godini-nezavisna-makedonija/')
source('stats-tourism-2025','Државен завод за статистика — Туризам, декември 2025','https://www.stat.mk/mk/stat/транспорт-туризам-и-трговија/turizam/turizam/turizam-dekemvri-2025-godina/','2026-02-11')
passage('tourism-year-nights','Туристички ноќевања во 2025 година','Вкупниот број ноќевања во Северна Македонија бил 3.297.732 во 2024 и 3.323.210 во 2025 година.','Т-01, јануари–декември, вкупно ноќевања','stats-tourism-2025')
case('Во 2025 година во Северна Македонија имало 3.323.210 туристички ноќевања.',S,'tourism-year-nights','press-tourism')

source('fb-ees','Објава на Фејсбук за балканските превозници, документирана од Вистиномер','https://vistinomer.mk/ne-e-tochno-deka-kosovo-i-albanija-se-izzemeni-od-novite-pravila-na-ees-sistemot-na-eu/')
source('eu-ees','Европска Унија — Правила за системот за влез и излез (EES)','https://travel-europe.europa.eu/ees/rtl/what-is-the-ees.html')
passage('ees-schengen-travel','Краток престој во Шенген и EES','EES се применува на патници од земји надвор од ЕУ за краток престој до 90 дена во 180 дена, и кога им треба виза и кога патуваат без виза. Ниту државјанството на Косово или Албанија ниту професијата превозник се наведени како општо изземање.','Кои патници се регистрираат и наведени исклучоци; парафраза на македонски','eu-ees')
case('Превозниците од Косово и Албанија се изземени од шенгенското ограничување за краток престој што се применува преку EES.',R,'ees-schengen-travel','fb-ees')

source('press-employment','TIME.mk — Во октомври 2025 година во Македонија имало 614.334 вработени лица','https://time.mk/c/974bc32309/mk/vo-oktomvri-2025-godina-vo-makedonija-imalo-614-334-vraboteni-lica.html')
source('stats-employment','Државен завод за статистика — Вработени и нето плати, октомври 2025','https://www.stat.mk/mk/stat/население-и-услови-за-живеење/pazar-na-trudot/вработени-и-нето-плати-состојба-октомври/вработени-и-нето-плати-состојба-октомври-2025-година/')
passage('employment-oct-2025','Вработени во октомври 2025','Во статистиката за вработени и нето плати за октомври 2025 се евидентирани 614.334 вработени: 330.240 мажи и 284.094 жени.','Почетен пасус и вкупен ред, октомвриско соопштение','stats-employment')
case('Во октомвриската статистика за вработени и плати во 2025 биле евидентирани 614.334 вработени во Северна Македонија.',S,'employment-oct-2025','press-employment')

source('fb-digital-euro','Објава на Фејсбук за дигиталното евро, документирана од Вистиномер','https://vistinomer.mk/objava-shiri-dezinformacii-za-digitalnite-valuti-na-evropskata-centralna-banka/')
source('ecb-digital-euro','Европска централна банка — Прашања и одговори за дигиталното евро','https://www.ecb.europa.eu/euro/digital_euro/faqs/html/ecb.faq_digital_euro.en.html','2026-12-02')
passage('digital-euro-cash','Улогата на готовината со дигиталното евро','Дигиталното евро е предвидено да се користи покрај банкнотите и монетите. Готовината би останала законско средство за плаќање.','Прашање 4, парафраза на македонски','ecb-digital-euro')
case('Планот за дигиталното евро предвидува постепено укинување на готовината.',R,'digital-euro-cash','fb-digital-euro')

source('press-demography','Земјоделие.мк — Природен прираст по региони','https://zemjodelie.mk/2026/12/02/priroden-prirast-po-regioni-2025/','2026-12-02')
source('stats-vital','Државен завод за статистика — Статистички годишник 2026','https://www.stat.mk/media/4rajhcwf/sg-sy2026-web.pdf#page=95')
passage('births-deaths-2025','Живородени и починати во 2025','Во Северна Македонија во 2025 година имало 15.850 живородени деца и 20.287 починати лица.','Т-03.02.15, ред за целата држава, стр. 95','stats-vital')
case('Во 2025 година во Северна Македонија имало повеќе починати лица отколку живородени деца.',S,'births-deaths-2025','press-demography')

source('fb-name','Објава на Фејсбук за Преспанскиот договор, документирана од Вистиномер','https://vistinomer.mk/imeto-severna-makedonija-dogovoreno-so-prespanskiot-dogovor-e-prifatlivo-za-grcija-i-go-koristi/')
source('prespa-un','Обединети нации — Преспански договор, договор бр. 55707','https://treaties.un.org/doc/Publication/UNTS/No%20Volume/55707/Part/I-55707-0800000280544ac1.pdf#page=3')
passage('greece-official-name','Официјално име според Преспанскиот договор','Со Преспанскиот договор, двете страни, вклучително и Грција, се согласиле официјалното име да биде „Република Северна Македонија“, а краткото „Северна Македонија“.','Член 1, став 3(а); парафраза на македонски','prespa-un')
case('Грција не го прифатила името Северна Македонија.',R,'greece-official-name','fb-name')

source('press-nato','Нова Македонија — Официјално станавме 30-та членка на НАТО','https://novamakedonija.com.mk/makedonija/politika/официјално-станавме-30-та-членка-на-нато/','2020-03-27')
source('nato-accession','НАТО — Северна Македонија се приклучува како 30. членка','https://www.nato.int/en/news-and-events/articles/news/2020/03/27/north-macedonia-joins-nato-as-30th-ally','2020-03-27')
passage('nato-mk-accession','Пристапување на Северна Македонија во НАТО','Северна Македонија пристапила во НАТО на 27 март 2020 година и станала 30. членка на Алијансата.','Соопштение за пристапување, наслов и прв пасус; парафраза на македонски','nato-accession')
case('На 27 март 2020 година Северна Македонија станала 30. членка на НАТО.',S,'nato-mk-accession','press-nato')

source('press-eu-cars','Телма — Македонија со два автобуса на 1.000 жители','https://telma.com.mk/%D0%B2%D0%B5%D1%81%D1%82%D0%B8/makedonija/makedonija-so-dva-avtobusa-na-1-000-zhiteli-nad-evropskiot-prosek-od-16-analiza-na-evrostat/')
source('eurostat-eu-cars','Eurostat — Transport equipment statistics','https://ec.europa.eu/eurostat/statistics-explained/index.php?title=Transport_equipment_statistics')
passage('eu-car-rate-2024','Патнички автомобили на 1.000 жители во ЕУ','Во 2024 година во Европската Унија имало 578 патнички автомобили на 1.000 жители.','Дел за стапка на моторизација на патничките автомобили, карта 1','eurostat-eu-cars')
case('Во 2024 година во ЕУ имало 578 патнички автомобили на 1.000 жители.',S,'eu-car-rate-2024','press-eu-cars')

source('reddit-census','Reddit, r/mkd — Дискусија за првите резултати од Пописот 2021','https://www.reddit.com/r/mkd/comments/ts32x1/','2022-03-30')
case('На Пописот од 2021 година, 24,3 проценти од резидентите се изјасниле како Албанци.',S,'census-residence','reddit-census')

def subset(selected):
 ids={e for c in selected for e in c['evidence_ids']}
 passages=[r for i,r in evidence.items() if i in ids]
 used={c['claim_source_id'] for c in selected}|{r['source_id'] for r in passages}
 return {'sources':[s for i,s in sources.items() if i in used],'evidence':passages,'cases':selected}
def size(dataset):
 return sum(len(f"ID: {e['id']}\nНаслов: {e['title']}\nТекст: {e['text']}\n\n".encode()) for e in dataset['evidence'])
master=subset(cases)
print(len(cases),len(evidence),len(sources),size(master),dict(Counter(c['verdict'] for c in cases)))
assert len({c['claim'] for c in cases})==len(cases)
assert all(c['claim_source_id'] in sources and c['evidence_ids'][0] in evidence for c in cases)
if sys.argv[-1]=='write':
 out.mkdir(exist_ok=True)
 files={'public-claims-v1.json':master,'batch-01.json':subset(cases[:8]+cases[-1:]),'batch-02.json':subset(cases[8:-1])}
 for name,dataset in files.items():
  print(name,len(dataset['cases']),size(dataset))
  (out/name).write_bytes((json.dumps(dataset,ensure_ascii=False,indent=2)+'\n').encode())
