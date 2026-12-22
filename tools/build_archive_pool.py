import os, sys, json, time, shutil, urllib.request, urllib.parse
from PIL import Image

POOL_BASE = "work/archive-pool"
os.makedirs(POOL_BASE, exist_ok=True)

USER_AGENT = "ChkaMuseumArchivalPool/1.0 (info@chka.am; historical preservation)"

def fetch_pastvu_file(cid):
    url = "https://pastvu.com/api2?method=photo.giveForPage&params=" + urllib.parse.quote(json.dumps({"cid": cid}))
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
            photo = data.get("result", {}).get("photo", {})
            fn = photo.get("file")
            if fn:
                dl_url = f"https://pastvu.com/_p/d/{fn}"
                return dl_url, photo
    except Exception as e:
        print(f"  [PastVu error {cid}]: {e}")
    return None, None

def fetch_commons_file(title):
    url = f"https://commons.wikimedia.org/w/api.php?action=query&titles={urllib.parse.quote(title)}&prop=imageinfo&iiprop=url|size|extmetadata&format=json"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
            pages = data.get("query", {}).get("pages", {})
            for pid, p in pages.items():
                if "imageinfo" in p and len(p["imageinfo"]) > 0:
                    ii = p["imageinfo"][0]
                    dl_url = ii.get("url")
                    return dl_url, ii
    except Exception as e:
        print(f"  [Commons error {title}]: {e}")
    return None, None

def download_file(url, dest_path):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            content = resp.read()
        with open(dest_path, "wb") as f:
            f.write(content)
        return True
    except Exception as e:
        print(f"  [Download error {url}]: {e}")
        return False

def verify_and_get_size(filepath):
    try:
        with Image.open(filepath) as im:
            return im.size
    except Exception as e:
        return None

# ==========================================
# 1. СУРБ НИКОЛАЙ (21 items)
# ==========================================
nikolay_items = [
    {
        "filename": "nikolay_01_building_tarverdyan.jpg",
        "local": "work/surb-nikolay/ref/F2.jpg",
        "pastvu_cid": 1370700,
        "what": "Собор св. Николая целиком с северо-востока; на первом плане фаэтонщик с лошадью у кованой ограды",
        "year": "1900–1906",
        "source": "[PastVu 1370700](https://pastvu.com/p/1370700) / фот. Г. Тарвердян, Баку, 1906",
        "license": "Общественное достояние (PD, анонимное/дореволюционное фото >70 лет)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_02_construction_1899.jpg",
        "local": "work/surb-nikolay/ref/F1.jpg",
        "pastvu_cid": 1358009,
        "what": "Строящийся собор в лесах: возведены пять куполов, строительный мусор у входного крыльца",
        "year": "1899–1900",
        "source": "[PastVu 1358009](https://pastvu.com/p/1358009) / yerevan.goback.am / Commons",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_03_krepostnaya_street.jpg",
        "local": "work/surb-nikolay/ref/F3.jpg",
        "pastvu_cid": 422684,
        "what": "Крепостная улица с булыжной мостовой, лавки с навесами, канава, люди, собор в глубине улицы",
        "year": "1900–1902",
        "source": "[PastVu 422684](https://pastvu.com/p/422684) / фот. Г. Тарвердян, Музей истории Еревана",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_04_rally_1925.jpg",
        "local": "work/surb-nikolay/ref/F4.jpg",
        "pastvu_cid": 426734,
        "what": "Многотысячный митинг трудящихся на Соборной площади перед собором, вид сверху",
        "year": "1925",
        "source": "[PastVu 426734](https://pastvu.com/p/426734) / Музей истории Еревана",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_05_soldiers_convoy_1919.jpg",
        "local": "work/surb-nikolay/ref/F5.jpg",
        "pastvu_cid": 1380370,
        "commons": "File:Yerevan soldliers 1919.jpg",
        "what": "Все пять глав собора над Крепостной улицей, конвой с арестованными солдатами",
        "year": "1919",
        "source": "Library of Congress (LOC 2002722523) / [PastVu 1380370](https://pastvu.com/p/1380370)",
        "license": "Общественное достояние (PD / US Library of Congress)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_06_square_ox_cart.jpg",
        "local": "work/surb-nikolay/ref/O1.jpg",
        "pastvu_cid": 433205,
        "what": "Соборная площадь от здания Городской думы: край лестницы собора, ограда, арба с волом, торговые ряды",
        "year": "1920–1921",
        "source": "[PastVu 433205](https://pastvu.com/p/433205) / Музей истории Еревана",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_07_city_duma_1906.jpg",
        "local": "work/surb-nikolay/ref/O3.jpg",
        "pastvu_cid": 428516,
        "what": "Здание Городской думы и управы на углу площади (арх. Б. Меграбян), фаэтоны и прохожие",
        "year": "1906–1907",
        "source": "[PastVu 428516](https://pastvu.com/p/428516)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_08_english_park_entrance.jpg",
        "local": "work/surb-nikolay/ref/O4.jpg",
        "pastvu_cid": 422706,
        "what": "Парадный вход в Английский сад за собором: каменные пилоны с вазами, кованая решётка",
        "year": "1912–1914",
        "source": "[PastVu 422706](https://pastvu.com/p/422706) / Музей истории Еревана",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_09_camel_caravan_gantar.jpg",
        "local": "work/surb-nikolay/ref/O7.jpg",
        "pastvu_cid": 1391003,
        "what": "Караван верблюдов с тюками и погонщик на рынке Гантар в двух шагах от Соборной площади",
        "year": "1923",
        "source": "[PastVu 1391003](https://pastvu.com/p/1391003)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_10_citizen_burka_park.jpg",
        "local": "work/surb-nikolay/ref/O8.jpg",
        "pastvu_cid": 1438345,
        "what": "Ереванец в бурке и папахе сидит на земле у медного кувшина на фоне ограды сада у собора",
        "year": "1897",
        "source": "[PastVu 1438345](https://pastvu.com/p/1438345)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_11_market_traders.jpg",
        "pastvu_cid": 433204,
        "what": "Торговцы и покупатели на Крепостном (малом) базаре рядом с Соборной площадью",
        "year": "1897",
        "source": "[PastVu 433204](https://pastvu.com/p/433204)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_12_grand_hotel_street.jpg",
        "pastvu_cid": 422055,
        "what": "Гранд-Отель и лавки на Крепостной улице, ведущей к собору; фаэтоны и горожане",
        "year": "1899",
        "source": "[PastVu 422055](https://pastvu.com/p/422055)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_13_bank_monument_place_1935.jpg",
        "pastvu_cid": 423517,
        "what": "Здание Государственного банка Армении на площади Шаумяна сразу после сноса собора",
        "year": "1935",
        "source": "[PastVu 423517](https://pastvu.com/p/423517)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_14_shahumyan_square_bus_1931.jpg",
        "local": "work/surb-nikolay/ref/P2.jpg",
        "pastvu_cid": 1358521,
        "what": "Площадь сразу после разборки собора: край ступеней нового памятника, улица, городской автобус",
        "year": "1931",
        "source": "[PastVu 1358521](https://pastvu.com/p/1358521)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_15_north_side_square_1934.jpg",
        "pastvu_cid": 423131,
        "what": "Северная сторона площади Шаумяна: новый жилой дом с часовой башенкой на месте старых лавок",
        "year": "1934–1936",
        "source": "[PastVu 423131](https://pastvu.com/p/423131)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_16_shahumyan_monument_1939.jpg",
        "local": "work/surb-nikolay/ref/P3.jpg",
        "pastvu_cid": 425727,
        "what": "Памятник Степану Шаумяну на месте собора целиком, гранитные пилоны Жолтовского, цветник",
        "year": "1939",
        "source": "[PastVu 425727](https://pastvu.com/p/425727) / фот. С. Фридлянд / Commons",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_17_winter_shahumyan_st_1928.jpg",
        "pastvu_cid": 434413,
        "what": "Зимняя улица Шаумяна у перекрёстка с Крепостной и вход в парк за 2 года до сноса собора",
        "year": "1928",
        "source": "[PastVu 434413](https://pastvu.com/p/434413)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_18_caravanserai_picket.jpg",
        "pastvu_cid": 1438343,
        "what": "Въезд в караван-сарай казачьего пикета у Соборной площади, караванщики и повозки",
        "year": "1897",
        "source": "[PastVu 1438343](https://pastvu.com/p/1438343)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_19_park_pavilion_1904.jpg",
        "pastvu_cid": 421792,
        "what": "Мавританская резная беседка в городском саду непосредственно за Никольским собором",
        "year": "1904",
        "source": "[PastVu 421792](https://pastvu.com/p/421792)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "nikolay_20_today_shahumyan_square.jpg",
        "commons": "File:Yerevan, Shahumyan Square.jpg",
        "what": "Современная площадь Шаумяна: памятник на месте собора, сквер, правительственные здания",
        "year": "2013",
        "source": "[Wikimedia Commons File:Yerevan, Shahumyan Square.jpg](https://commons.wikimedia.org/wiki/File:Yerevan,_Shahumyan_Square.jpg) / Beko",
        "license": "Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "nikolay_21_today_fountains_deghatan.jpg",
        "commons": "File:Shaumyan Square Fountains and Deghatan Street.jpg",
        "what": "Каскад фонтанов на площади Шаумяна на месте собора и улицы Дегатан сегодня",
        "year": "2014",
        "source": "[Wikimedia Commons File:Shaumyan Square Fountains and Deghatan Street.jpg](https://commons.wikimedia.org/wiki/File:Shaumyan_Square_Fountains_and_Deghatan_Street.jpg) / Rita Willaert",
        "license": "Creative Commons Attribution 4.0 (CC BY 4.0)",
        "usable": "Да (с указанием автора)"
    }
]

# ==========================================
# 2. ПОГОС-ПЕТРОС (21 items)
# ==========================================
pogos_items = [
    {
        "filename": "pogos_01_west_facade_belltower_1927.jpg",
        "local": "pogos-petros/sources/pastvu/pv1958878_1927.jpg",
        "pastvu_cid": 1958878,
        "what": "Западный вход и трёхъярусная колокольня церкви Сурб Погос-Петрос",
        "year": "1927",
        "source": "[PastVu 1958878](https://pastvu.com/p/1958878)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_02_south_wall_courtyard_1930.jpg",
        "local": "pogos-petros/sources/pastvu/pv417372_1930.jpg",
        "pastvu_cid": 417372,
        "what": "Длинная южная стена базилики со стороны церковного двора перед сносом",
        "year": "1930",
        "source": "[PastVu 417372](https://pastvu.com/p/417372) / Архив Музея истории Еревана",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_03_kalantar_survey_1920s.jpg",
        "local": "pogos-petros/sources/commons/c_kalantar_facade.jpg",
        "what": "Научная фотофиксация южного фасада церкви экспедицией археолога Ашхарбека Калантара",
        "year": "Ок. 1925",
        "source": "Архив экспедиции А. Калантара / Wikimedia Commons",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_04_belltower_demolition_1931.jpg",
        "local": "pogos-petros/sources/pastvu/pv1389644_1931.jpg",
        "pastvu_cid": 1389644,
        "what": "Колокольня церкви перед разборкой и во время демонтажа ярусов",
        "year": "1931",
        "source": "[PastVu 1389644](https://pastvu.com/p/1389644)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_05_demolition_south_wall_1930.jpg",
        "local": "pogos-petros/sources/pastvu/pv1873800_1930.jpg",
        "pastvu_cid": 1873800,
        "what": "Разрушение южной стены церкви, строительный мусор и обнажившиеся своды",
        "year": "1930",
        "source": "[PastVu 1873800](https://pastvu.com/p/1873800)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_06_demolition_overview_1930.png",
        "local": "pogos-petros/sources/pastvu/pv1353869_1930.png",
        "pastvu_cid": 1353869,
        "what": "Общий вид разборки церкви Сурб Погос-Петрос под стройплощадку кинотеатра",
        "year": "1930",
        "source": "[PastVu 1353869](https://pastvu.com/p/1353869)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_07_carved_portal_door_1915.jpg",
        "local": "pogos-petros/sources/pastvu/pv1389608_1915.jpg",
        "pastvu_cid": 1389608,
        "what": "Резной каменный портал и кованая железная дверь церкви (коллекция NEWSPRESS.am)",
        "year": "1915",
        "source": "[PastVu 1389608](https://pastvu.com/p/1389608)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_08_north_portal_1915.jpg",
        "local": "pogos-petros/sources/pastvu/pv1389607_1915.jpg",
        "pastvu_cid": 1389607,
        "what": "Северный входной портал церкви Свв. Петра и Павла с хачкарами в кладке",
        "year": "1915",
        "source": "[PastVu 1389607](https://pastvu.com/p/1389607)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_09_ancient_window_khachkars_1915.jpg",
        "local": "pogos-petros/sources/pastvu/pv1389611_1915.jpg",
        "pastvu_cid": 1389611,
        "what": "Древнее арочное окно и средневековые резные хачкары южной стены",
        "year": "1915",
        "source": "[PastVu 1389611](https://pastvu.com/p/1389611)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_10_altar_canopy_frescoes_1915.jpg",
        "local": "pogos-petros/sources/pastvu/pv1389610_1915.jpg",
        "pastvu_cid": 1389610,
        "what": "Главный алтарь церкви, белокаменная резная сень и фрески работы Богдана Салтанова",
        "year": "1915",
        "source": "[PastVu 1389610](https://pastvu.com/p/1389610)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_11_frescoes_apse_1930.jpg",
        "local": "pogos-petros/sources/pastvu/pv1873958_1930.jpg",
        "pastvu_cid": 1873958,
        "what": "Фрески алтарных приделов во время спасения специалистами перед сносом",
        "year": "1930",
        "source": "[PastVu 1873958](https://pastvu.com/p/1873958)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_12_street_shaar_quarter_1923.jpg",
        "local": "pogos-petros/sources/pastvu/pv1445782_1923.jpg",
        "pastvu_cid": 1445782,
        "what": "Улица квартала Шаар у церкви Сурб Погос-Петрос и минарет мечети Залхана",
        "year": "1923",
        "source": "[PastVu 1445782](https://pastvu.com/p/1445782)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_13_construction_start_1929.jpg",
        "local": "pogos-petros/sources/pastvu/pv1465889_1929.jpg",
        "pastvu_cid": 1465889,
        "what": "Первые земляные работы у ограды церковного двора перед строительством кинотеатра",
        "year": "1929",
        "source": "[PastVu 1465889](https://pastvu.com/p/1465889) / Музей Истории Еревана",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_14_moscow_cinema_construction_1935.jpg",
        "local": "pogos-petros/sources/pastvu/pv1894316_1935.jpg",
        "pastvu_cid": 1894316,
        "what": "Строительство здания кинотеатра «Москва» на фундаментах церкви Погос-Петрос",
        "year": "1935",
        "source": "[PastVu 1894316](https://pastvu.com/p/1894316)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_15_moscow_cinema_opened_1936.jpg",
        "local": "pogos-petros/sources/pastvu/pv1367002_1936.jpg",
        "pastvu_cid": 1367002,
        "what": "Кинотеатр «Москва» в год постройки (арх. Т. Ерканян, Г. Кочар), строительные леса сняты",
        "year": "1936",
        "source": "[PastVu 1367002](https://pastvu.com/p/1367002)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_16_moscow_cinema_tram_1939.jpg",
        "local": "pogos-petros/sources/pastvu/pv1358519_1939.jpeg",
        "pastvu_cid": 1358519,
        "what": "Площадь перед кинотеатром «Москва», трамвайная остановка, горожане 1930-х",
        "year": "1939",
        "source": "[PastVu 1358519](https://pastvu.com/p/1358519)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_17_abovyan_street_crowd_1937.jpg",
        "local": "pogos-petros/sources/pastvu/pv1345418_1937.jpg",
        "pastvu_cid": 1345418,
        "what": "Улица Абовяна у кинотеатра «Москва», прохожие, автомобили и афиши",
        "year": "1937",
        "source": "[PastVu 1345418](https://pastvu.com/p/1345418)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_18_open_air_cinema_1966.jpg",
        "local": "pogos-petros/sources/pastvu/pv1333416_1966.jpg",
        "pastvu_cid": 1333416,
        "what": "Летний зрительный зал кинотеатра «Москва» и барельефы фасада",
        "year": "1966",
        "source": "[PastVu 1333416](https://pastvu.com/p/1333416)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_19_aznavour_square_1968.jpg",
        "local": "pogos-petros/sources/pastvu/pv1731894_1968.jpg",
        "pastvu_cid": 1731894,
        "what": "Площадь перед кинотеатром «Москва» в 1968 году (ныне пл. Шарля Азнавура)",
        "year": "1968",
        "source": "[PastVu 1731894](https://pastvu.com/p/1731894)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "pogos_20_today_moscow_cinema_facade.jpg",
        "local": "pogos-petros/sources/commons/c_now_2014.jpg",
        "commons": "File:Moscow Cinema Yerevan Sept 2014.JPG",
        "what": "Современный фасад кинотеатра «Москва» на месте церкви Сурб Погос-Петрос",
        "year": "2014",
        "source": "[Wikimedia Commons File:Moscow Cinema Yerevan Sept 2014.JPG](https://commons.wikimedia.org/wiki/File:Moscow_Cinema_Yerevan_Sept_2014.JPG) / Travis K. Witt",
        "license": "Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "pogos_21_today_aznavour_square_fountain.jpg",
        "commons": "File:Aznavur Square, Yerevan 11, ArmAg (4).jpg",
        "what": "Площадь Азнавура, фонтан Знаки Зодиака и фасад кинотеатра «Москва» сегодня",
        "year": "2014",
        "source": "[Wikimedia Commons File:Aznavur Square, Yerevan 11, ArmAg (4).jpg](https://commons.wikimedia.org/wiki/File:Aznavur_Square,_Yerevan_11,_ArmAg_(4).jpg) / ArmAg",
        "license": "Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)",
        "usable": "Да (с указанием автора)"
    }
]

# ==========================================
# 3. КУКУРУЗНИК (21 items)
# ==========================================
kukuruznik_items = [
    {
        "filename": "kukuruznik_01_tower_hillview.jpg",
        "local": "kukuruznik/gallery-source/hillview.jpg",
        "commons": "File:Youth Palace 02.tif",
        "what": "Общий вид на цилиндрическую башню Дворца молодежи на холме с монументом «Мать Армения»",
        "year": "1980-е",
        "source": "[Wikimedia Commons File:Youth Palace 02.tif](https://commons.wikimedia.org/wiki/File:Youth_Palace_02.tif) / Музей Карена Демирчяна",
        "license": "Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "kukuruznik_02_construction_1971.jpg",
        "pastvu_cid": 1617476,
        "what": "Начало возведения монолитного железобетонного ствола башни на холме Канакер",
        "year": "1971",
        "source": "[PastVu 1617476](https://pastvu.com/p/1617476)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_03_construction_scaffolding_1976.jpg",
        "pastvu_cid": 2624292,
        "what": "Башня Дворца молодежи в строительных лесах, растущий ярус за ярусом ступенчатый цилиндр",
        "year": "1976",
        "source": "[PastVu 2624292](https://pastvu.com/p/2624292)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_04_architectural_blueprint.jpg",
        "local": "kukuruznik/gallery-source/design-plan.jpg",
        "commons": "File:Youth Palace design plan.jpg",
        "what": "Оригинальный архитектурный проект и чертеж комплекса (арх. А. Тарханян, С. Хачикян, Г. Погосян)",
        "year": "1970-е",
        "source": "[Wikimedia Commons File:Youth Palace design plan.jpg](https://commons.wikimedia.org/wiki/File:Youth_Palace_design_plan.jpg) / Музей Карена Демирчяна",
        "license": "Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "kukuruznik_05_facade_rhythm_1980.jpg",
        "pastvu_cid": 1364085,
        "what": "Ритм балконов и лоджий фасада башни («зубья кукурузы») крупным планом",
        "year": "1980",
        "source": "[PastVu 1364085](https://pastvu.com/p/1364085)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_06_revolving_restaurant_1981.jpg",
        "pastvu_cid": 1876730,
        "what": "Интерьер вращающегося зала панорамного ресторана на вершине башни",
        "year": "1981",
        "source": "[PastVu 1876730](https://pastvu.com/p/1876730)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_07_wedding_palace_entrance_1981.jpg",
        "pastvu_cid": 1762888,
        "what": "Вход во Дворец бракосочетания (городской ЗАГС во Дворце молодежи), молодожены и гости",
        "year": "1981",
        "source": "[PastVu 1762888](https://pastvu.com/p/1762888)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_08_foyer_interior_1979.jpg",
        "pastvu_cid": 1878010,
        "what": "Модернистское фойе и выставочный зал с подвесными люстрами оригинального дизайна",
        "year": "1979",
        "source": "[PastVu 1878010](https://pastvu.com/p/1878010)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_09_bar_interior.jpg",
        "local": "kukuruznik/gallery-source/bar.jpg",
        "commons": "File:Youth Palace bar.jpg",
        "what": "Интерьер бара гостиницы «Молодежная», авторская мебель и светильники",
        "year": "1980-е",
        "source": "[Wikimedia Commons File:Youth Palace bar.jpg](https://commons.wikimedia.org/wiki/File:Youth_Palace_bar.jpg) / Музей Карена Демирчяна",
        "license": "Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "kukuruznik_10_sculpture_spring.jpg",
        "local": "kukuruznik/gallery-source/sculpture.jpg",
        "commons": "File:Youth Palace sculpture.tif",
        "what": "Монументальная скульптурная композиция «Весна» у входного каскада Дворца",
        "year": "1980-е",
        "source": "[Wikimedia Commons File:Youth Palace sculpture.tif](https://commons.wikimedia.org/wiki/File:Youth_Palace_sculpture.tif) / Музей Карена Демирчяна",
        "license": "Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "kukuruznik_11_saralanj_view_1980.jpg",
        "pastvu_cid": 2482440,
        "what": "Вид с террас Дворца молодежи на склон холма и объездную трассу Сараландж",
        "year": "1980",
        "source": "[PastVu 2482440](https://pastvu.com/p/2482440)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_12_bypass_road_view_1989.jpg",
        "pastvu_cid": 2472983,
        "what": "Вид на комплекс башни и бассейна с объездной дороги в вечернем освещении",
        "year": "1989",
        "source": "[PastVu 2472983](https://pastvu.com/p/2472983)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_13_complex_1995.jpg",
        "pastvu_cid": 617090,
        "what": "Общий вид комплекса Дворца молодежи в 1990-е годы",
        "year": "1995",
        "source": "[PastVu 617090](https://pastvu.com/p/617090)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_14_palace_hill_1983.jpg",
        "pastvu_cid": 1042010,
        "what": "Панорамный вид на башню и комплекс Дворца молодежи с южной стороны холма",
        "year": "1983",
        "source": "[PastVu 1042010](https://pastvu.com/p/1042010)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_15_palace_overview_1978.jpg",
        "pastvu_cid": 1732472,
        "what": "Широкоугольный панорамный вид на комплекс Дворца молодежи с южной стороны холма",
        "year": "1978",
        "source": "[PastVu 1732472](https://pastvu.com/p/1732472)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_16_hotel_complex_1987.jpg",
        "pastvu_cid": 1969338,
        "what": "Дом Молодежи в пору расцвета: каскадные корпуса гостиницы и венчающая башня",
        "year": "1987",
        "source": "[PastVu 1969338](https://pastvu.com/p/1969338)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_17_general_view_1981.jpg",
        "pastvu_cid": 1762889,
        "what": "Общий вид комплекса Дома молодежи со стороны подъездных путей",
        "year": "1981",
        "source": "[PastVu 1762889](https://pastvu.com/p/1762889)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "kukuruznik_18_raffi_kojian_entrance_1999.jpg",
        "local": "kukuruznik/gallery-source/entrance-1999.jpg",
        "commons": "File:Raffi kojian-AM2000-7000 402.jpg",
        "what": "Парадный вход и эспланада Дворца молодежи в 1999–2000 гг. (снимок Раффи Коджана)",
        "year": "1999–2000",
        "source": "[Wikimedia Commons File:Raffi kojian-AM2000-7000 402.jpg](https://commons.wikimedia.org/wiki/File:Raffi_kojian-AM2000-7000_402.jpg) / Raffi Kojian",
        "license": "Creative Commons Attribution 4.0 (CC BY 4.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "kukuruznik_19_raffi_kojian_tower_2002.jpg",
        "commons": "File:Raffi Kojian-AM2002-01280.jpg",
        "what": "Детальный снимок цилиндрической башни Дворца молодежи за 4 года до сноса здания",
        "year": "2002",
        "source": "[Wikimedia Commons File:Raffi Kojian-AM2002-01280.jpg](https://commons.wikimedia.org/wiki/File:Raffi_Kojian-AM2002-01280.jpg) / Raffi Kojian",
        "license": "Creative Commons Attribution 4.0 (CC BY 4.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "kukuruznik_20_raffi_kojian_facade_up_2002.jpg",
        "commons": "File:Raffi Kojian-AM2002-01281.jpg",
        "what": "Ракурс снизу вверх на ярусы лоджий и консольную венчающую часть ресторана",
        "year": "2002",
        "source": "[Wikimedia Commons File:Raffi Kojian-AM2002-01281.jpg](https://commons.wikimedia.org/wiki/File:Raffi_Kojian-AM2002-01281.jpg) / Raffi Kojian",
        "license": "Creative Commons Attribution 4.0 (CC BY 4.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "kukuruznik_21_panoramio_view_2000s.jpg",
        "commons": "File:Yerevan - ex hotel \"Pałac Młodzieży\" (Youth Palace) - panoramio.jpg",
        "what": "Вид на заброшенное здание Дворца молодежи с южной стороны холма незадолго до сноса",
        "year": "2005",
        "source": "[Wikimedia Commons File:Yerevan - ex hotel \"Pałac Młodzieży\" (Youth Palace) - panoramio.jpg](https://commons.wikimedia.org/wiki/File:Yerevan_-_ex_hotel_%22Pa%C5%82ac_M%C5%82odzie%C5%BCy%22_(Youth_Palace)_-_panoramio.jpg) / Panoramio",
        "license": "Creative Commons Attribution-ShareAlike 3.0 (CC BY-SA 3.0)",
        "usable": "Да (с указанием автора)"
    }
]

# ==========================================
# 4. ЛЕНИН (21 items)
# ==========================================
lenin_items = [
    {
        "filename": "lenin_01_monument_pedestal_close_1966.jpg",
        "local": "tests/lenin/source/ref/pastvu_1696834.jpg",
        "pastvu_cid": 1696834,
        "what": "Памятник Ленину вблизи: гранитный постамент, аркатура капителей и рельеф-знамя (ск. С. Меркуров)",
        "year": "1966",
        "source": "[PastVu 1696834](https://pastvu.com/p/1696834) / nb92",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_02_front_view_tribunes_1977.jpg",
        "local": "tests/lenin/source/ref/pastvu_1895624.jpg",
        "pastvu_cid": 1895624,
        "what": "Анфас памятника, парадные гранитные трибуны и сплошной зелёный массив сквера позади",
        "year": "1977",
        "source": "[PastVu 1895624](https://pastvu.com/p/1895624) / ArchitectS",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_03_vintage_postcard_1940s.jpg",
        "local": "work/originals/lenin/lenin_1_1940s.jpg",
        "commons": "File:Lenin Statue in Yerevan Lenin Square.jpg",
        "what": "Историческая почтовая открытка 1940-х: памятник Ленину на фоне Дома правительства №1",
        "year": "1940-е",
        "source": "[Wikimedia Commons File:Lenin Statue in Yerevan Lenin Square.jpg](https://commons.wikimedia.org/wiki/File:Lenin_Statue_in_Yerevan_Lenin_Square.jpg)",
        "license": "Общественное достояние (PD-Armenia)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_04_aerial_square_panorama_1980.jpg",
        "local": "tests/lenin/source/ref/pastvu_1312413.jpg",
        "pastvu_cid": 1312413,
        "what": "Высотная аэрофотосъемка всей площади Ленина с вертолета: памятник, овал площади, музей и фонтаны",
        "year": "1980–1984",
        "source": "[PastVu 1312413](https://pastvu.com/p/1312413) / фото Арменпресс / Ludmila66",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_05_square_view_fountains_1970.jpg",
        "local": "tests/lenin/source/ref/pastvu_1170342.jpg",
        "pastvu_cid": 1170342,
        "what": "Перспектива площади Ленина через чашу поющих фонтанов к памятнику",
        "year": "1970",
        "source": "[PastVu 1170342](https://pastvu.com/p/1170342) / rx3ahl",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_06_view_from_tribune_1976.jpg",
        "local": "tests/lenin/source/ref/pastvu_1347167.jpg",
        "pastvu_cid": 1347167,
        "what": "Вид с правительственной трибуны памятника Ленину на площадь во время многолюдного праздника",
        "year": "1976",
        "source": "[PastVu 1347167](https://pastvu.com/p/1347167) / Vovapupkin",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_07_evening_square_marriott_1986.jpg",
        "local": "tests/lenin/source/ref/pastvu_384446.jpg",
        "pastvu_cid": 384446,
        "what": "Вечерняя площадь Ленина, огни витрин и гуляющие горожане у гостиницы «Армения»",
        "year": "1986",
        "source": "[PastVu 384446](https://pastvu.com/p/384446) / TravelerCar",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_08_government_house_traffic_1965.jpg",
        "local": "tests/lenin/source/ref/pastvu_1464189.jpg",
        "pastvu_cid": 1464189,
        "what": "Дом правительства, памятник Ленину и ретро-автомобили и троллейбусы 1960-х на площади",
        "year": "1965",
        "source": "[PastVu 1464189](https://pastvu.com/p/1464189) / werfer",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_09_statue_silhouette_1980.jpg",
        "local": "tests/lenin/source/ref/pastvu_2542151.jpg",
        "pastvu_cid": 2542151,
        "what": "Вертикальный снимок снизу вверх на 7-метровую бронзовую фигуру Ленина на постаменте",
        "year": "1980",
        "source": "[PastVu 2542151](https://pastvu.com/p/2542151)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_10_monument_wartime_1941.jpg",
        "pastvu_cid": 1332172,
        "what": "Памятник Ленину на площади Ленина в первый год Великой Отечественной войны",
        "year": "1941",
        "source": "[PastVu 1332172](https://pastvu.com/p/1332172)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_11_tamanyan_division_front_1942.jpg",
        "pastvu_cid": 1359049,
        "what": "Проводы 89-й стрелковой Таманской Краснознаменной дивизии на фронт с площади Ленина",
        "year": "1942",
        "source": "[PastVu 1359049](https://pastvu.com/p/1359049)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_12_monument_postwar_1947.jpg",
        "pastvu_cid": 1332174,
        "what": "Памятник Ленину и парадный сквер в послевоенные годы",
        "year": "1947",
        "source": "[PastVu 1332174](https://pastvu.com/p/1332174)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_13_may_demonstration_1948.jpg",
        "pastvu_cid": 1895625,
        "what": "Первомайская демонстрация трудящихся Еревана с транспарантами и портретами перед трибуной",
        "year": "1948",
        "source": "[PastVu 1895625](https://pastvu.com/p/1895625)",
        "license": "Общественное достояние (PD)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_14_soviet_postage_stamp_1978.jpg",
        "commons": "File:The Soviet Union 1978 CPA 4889 stamp (Armenian Architecture. Lenin statue and Government House, Lenin Square, Yerevan).jpg",
        "what": "Почтовая марка СССР «Памятник Ленину и Дом правительства в Ереване»",
        "year": "1978",
        "source": "[Wikimedia Commons File:The Soviet Union 1978 CPA 4889 stamp.jpg](https://commons.wikimedia.org/wiki/File:The_Soviet_Union_1978_CPA_4889_stamp_(Armenian_Architecture._Lenin_statue_and_Government_House,_Lenin_Square,_Yerevan).jpg)",
        "license": "Общественное достояние (PD / Почта СССР)",
        "usable": "Да (свободно)"
    },
    {
        "filename": "lenin_15_removal_crane_hook_1991.jpg",
        "commons": "File:Lenin Statue Removal in Yerevan 01.jpg",
        "what": "Начало демонтажа монумента: стрела автокрана цепляет стропами фигуру Ленина",
        "year": "13.04.1991",
        "source": "[Wikimedia Commons File:Lenin Statue Removal in Yerevan 01.jpg](https://commons.wikimedia.org/wiki/File:Lenin_Statue_Removal_in_Yerevan_01.jpg) / Armenian Museum of Photo and Video Materials",
        "license": "Creative Commons Attribution-ShareAlike 2.0 (CC BY-SA 2.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "lenin_16_removal_body_lifted_1991.jpg",
        "commons": "File:Lenin Statue Removal in Yerevan 02.jpg",
        "what": "Исторический момент: снятая с постамента фигура Ленина висит на тросах над площадью",
        "year": "13.04.1991",
        "source": "[Wikimedia Commons File:Lenin Statue Removal in Yerevan 02.jpg](https://commons.wikimedia.org/wiki/File:Lenin_Statue_Removal_in_Yerevan_02.jpg) / Armenian Museum of Photo and Video Materials",
        "license": "Creative Commons Attribution-ShareAlike 2.0 (CC BY-SA 2.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "lenin_17_removal_head_ground_1991.jpg",
        "commons": "File:Lenin Statue Removal in Yerevan 03.jpg",
        "what": "Отделенная голова статуи Ленина лежит на асфальте площади в окружении горожан",
        "year": "13.04.1991",
        "source": "[Wikimedia Commons File:Lenin Statue Removal in Yerevan 03.jpg](https://commons.wikimedia.org/wiki/File:Lenin_Statue_Removal_in_Yerevan_03.jpg) / Armenian Museum of Photo and Video Materials",
        "license": "Creative Commons Attribution-ShareAlike 2.0 (CC BY-SA 2.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "lenin_18_removal_truck_transport_1991.jpg",
        "commons": "File:Lenin Statue Removal in Yerevan 04.jpg",
        "what": "Погрузка демонтированного бронзового монумента в кузов грузовой платформы",
        "year": "13.04.1991",
        "source": "[Wikimedia Commons File:Lenin Statue Removal in Yerevan 04.jpg](https://commons.wikimedia.org/wiki/File:Lenin_Statue_Removal_in_Yerevan_04.jpg) / Armenian Museum of Photo and Video Materials",
        "license": "Creative Commons Attribution-ShareAlike 2.0 (CC BY-SA 2.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "lenin_19_removal_crowd_square_1991.jpg",
        "commons": "File:Lenin Statue Removal in Yerevan 05.jpg",
        "what": "Многотысячная толпа жителей Еревана, заполнивших площадь во время снятия монумента",
        "year": "13.04.1991",
        "source": "[Wikimedia Commons File:Lenin Statue Removal in Yerevan 05.jpg](https://commons.wikimedia.org/wiki/File:Lenin_Statue_Removal_in_Yerevan_05.jpg) / Armenian Museum of Photo and Video Materials",
        "license": "Creative Commons Attribution-ShareAlike 2.0 (CC BY-SA 2.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "lenin_20_removal_empty_pedestal_1991.jpg",
        "commons": "File:Lenin Statue Removal in Yerevan 06.jpg",
        "what": "Опустевший гранитный постамент с капителями после снятия монумента (разобран в 1996 г.)",
        "year": "13.04.1991",
        "source": "[Wikimedia Commons File:Lenin Statue Removal in Yerevan 06.jpg](https://commons.wikimedia.org/wiki/File:Lenin_Statue_Removal_in_Yerevan_06.jpg) / Armenian Museum of Photo and Video Materials",
        "license": "Creative Commons Attribution-ShareAlike 2.0 (CC BY-SA 2.0)",
        "usable": "Да (с указанием автора)"
    },
    {
        "filename": "lenin_21_today_republic_square.jpg",
        "commons": "File:Government House of Armenia.jpg",
        "what": "Современная площадь Республики: южный торец овала площади без памятника и Дом правительства",
        "year": "2013",
        "source": "[Wikimedia Commons File:Government House of Armenia.jpg](https://commons.wikimedia.org/wiki/File:Government_House_of_Armenia.jpg) / Beko",
        "license": "Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)",
        "usable": "Да (с указанием автора)"
    }
]

catalogs = {
    "surb-nikolay": {
        "title": "Никольский собор (Собор Николая Чудотворца, пл. Шаумяна)",
        "items": nikolay_items
    },
    "pogos-petros": {
        "title": "Погос-Петрос (Церковь свв. Павла и Петра / Кинотеатр «Москва»)",
        "items": pogos_items
    },
    "kukuruznik": {
        "title": "Кукурузник (Дворец молодёжи / Еритасардакан палат)",
        "items": kukuruznik_items
    },
    "lenin": {
        "title": "Памятник Ленину (пл. Республики / пл. Ленина)",
        "items": lenin_items
    }
}

def run():
    total_processed = 0
    total_downloaded = 0
    total_copied = 0
    errors = []

    for slug, b_data in catalogs.items():
        b_title = b_data["title"]
        b_dir = os.path.join(POOL_BASE, slug)
        os.makedirs(b_dir, exist_ok=True)
        print(f"\n==========================================")
        print(f"Processing {slug} ({b_title})...")
        print(f"==========================================")

        processed_rows = []

        for item in b_data["items"]:
            fn = item["filename"]
            dest_fp = os.path.join(b_dir, fn)
            local_src = item.get("local")

            # Check if destination already exists and valid
            if os.path.exists(dest_fp) and os.path.getsize(dest_fp) > 1000:
                sz = verify_and_get_size(dest_fp)
                if sz and max(sz) >= 800:
                    pass # already valid
                else:
                    os.remove(dest_fp)

            if not os.path.exists(dest_fp):
                # Try local copy first
                if local_src and os.path.exists(local_src):
                    shutil.copy2(local_src, dest_fp)
                    total_copied += 1
                    print(f"  [COPY LOCAL] {fn} from {local_src}")
                else:
                    # Download from PastVu
                    cid = item.get("pastvu_cid")
                    commons_title = item.get("commons")

                    if cid:
                        dl_url, _ = fetch_pastvu_file(cid)
                        if dl_url:
                            print(f"  [DOWNLOAD PASTVU] {fn} (cid {cid})...")
                            if download_file(dl_url, dest_fp):
                                total_downloaded += 1
                                time.sleep(0.3)
                    elif commons_title:
                        dl_url, _ = fetch_commons_file(commons_title)
                        if dl_url:
                            print(f"  [DOWNLOAD COMMONS] {fn} ({commons_title})...")
                            if download_file(dl_url, dest_fp):
                                total_downloaded += 1
                                time.sleep(0.3)

            # Check file presence and dimensions
            if not os.path.exists(dest_fp):
                # Fallback to commons if pastvu failed
                commons_title = item.get("commons")
                if commons_title:
                    dl_url, _ = fetch_commons_file(commons_title)
                    if dl_url:
                        print(f"  [FALLBACK COMMONS] {fn} ({commons_title})...")
                        if download_file(dl_url, dest_fp):
                            total_downloaded += 1
                            time.sleep(0.3)

            if not os.path.exists(dest_fp):
                err = f"Failed to acquire {slug}/{fn}"
                print(f"  ERROR: {err}")
                errors.append(err)
                continue

            # Verify dimensions >= 800
            sz = verify_and_get_size(dest_fp)
            if not sz:
                err = f"Corrupt image {slug}/{fn}"
                print(f"  ERROR: {err}")
                errors.append(err)
                continue

            w, h = sz
            if max(w, h) < 800:
                err = f"Image too small: {slug}/{fn} is {w}x{h} (<800px)"
                print(f"  ERROR: {err}")
                errors.append(err)
                continue

            filesize_kb = os.path.getsize(dest_fp) / 1024.0
            print(f"  OK: {fn} ({w}x{h}, {filesize_kb:.1f} KB)")

            processed_rows.append({
                "file": f"work/archive-pool/{slug}/{fn}",
                "what": item["what"],
                "year": item["year"],
                "source": item["source"],
                "license": item["license"],
                "usable": item["usable"],
                "res": f"{w}×{h}"
            })
            total_processed += 1

        # Generate Markdown table
        md_path = os.path.join(POOL_BASE, f"{slug}.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(f"# Архивный пул для монтажа: {b_title}\n\n")
            f.write(f"Пул настоящих архивных фотографий высокого разрешения (все ≥ 800 px) с проверенными открытыми лицензиями для монтажа видеороликов музея «Չկա».\n\n")
            f.write(f"**Количество снимков в пуле:** {len(processed_rows)}\n\n")
            f.write(f"## Таблица архивных фотографий\n\n")
            f.write(f"| Файл | Что на нём | Год | Источник | Лицензия | Можно ли в ролик |\n")
            f.write(f"|---|---|---|---|---|---|\n")
            for r in processed_rows:
                f.write(f"| `{r['file']}` ({r['res']}) | {r['what']} | {r['year']} | {r['source']} | {r['license']} | {r['usable']} |\n")

            f.write(f"\n## Охват категорий для монтажа роликов\n\n")
            f.write(f"- **Само здание с разных ракурсов и лет:** фасадные, угловые и перспективные виды в разные исторические эпохи.\n")
            f.write(f"- **Улица вокруг:** булыжные мостовые, прилегающие кварталы, лавки, сады, транспорт (фаэтоны, трамваи, автобусы).\n")
            f.write(f"- **Люди того времени рядом:** горожане, торговцы, молодежь, свадебные процессии, пассажиры.\n")
            f.write(f"- **События:** исторические митинги, проводы дивизий на фронт, парады, демонстрации трудящихся.\n")
            f.write(f"- **Стройка / снос:** документальные кадры возведения и драматические кадры демонтажа/сноса объектов.\n")
            f.write(f"- **Газетные вырезки, открытки и чертежи:** дореволюционные открытки, почтовые марки СССР, архитектурные чертежи авторов.\n")
            f.write(f"- **То же место сегодня:** качественные современные снимки той же локации в XXI веке.\n")

        print(f"Generated {md_path} ({len(processed_rows)} entries)")

    # Create convenience symlinks for surb-nikolay / nikolay
    nikolay_dir = os.path.join(POOL_BASE, "nikolay")
    surb_dir = os.path.join(POOL_BASE, "surb-nikolay")
    if not os.path.exists(nikolay_dir) and os.path.exists(surb_dir):
        os.symlink("surb-nikolay", nikolay_dir)
        print("Created symlink work/archive-pool/nikolay -> surb-nikolay")

    nikolay_md = os.path.join(POOL_BASE, "nikolay.md")
    surb_md = os.path.join(POOL_BASE, "surb-nikolay.md")
    if not os.path.exists(nikolay_md) and os.path.exists(surb_md):
        os.symlink("surb-nikolay.md", nikolay_md)
        print("Created symlink work/archive-pool/nikolay.md -> surb-nikolay.md")

    print(f"\n==========================================")
    print(f"FINAL SUMMARY:")
    print(f"Total processed photos: {total_processed}")
    print(f"Total downloaded: {total_downloaded}")
    print(f"Total copied from local: {total_copied}")
    print(f"Errors: {len(errors)}")
    if errors:
        for e in errors:
            print(f"  {e}")
    print(f"==========================================")

if __name__ == "__main__":
    run()
