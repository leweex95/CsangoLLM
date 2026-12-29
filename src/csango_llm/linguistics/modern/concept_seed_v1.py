# ruff: noqa: E501
"""Self-authored seed inventory v1. Order defines domain-local priority."""

SEED = {
    "computing": """számítógép|általános célú digitális gép|A számítógép bekapcsolás után lassan indul.
laptop|hordozható számítógép|A laptop az asztalon maradt.
asztali gép|helyhez kötött számítógép|Az asztali géphez külön monitor tartozik.
billentyűzet|gépelésre szolgáló beviteli eszköz|A billentyűzet egyik gombja beragadt.
egér|mutatóeszköz|Az egér kurzora nem mozdul.
képernyő|megjelenített felület|A képernyő elsötétült.
monitor|különálló kijelző|A monitor fényerejét csökkentettük.
nyomtató|papírra nyomtató eszköz|A nyomtató kifogyott a papírból.
szkenner|dokumentum digitalizáló eszköz|A szkenner beolvasta az oldalt.
fájl|névvel tárolt adategység|A fájlt a mappába mentettem.
mappa|fájlok tárolási könyvtára|A mappában három dokumentum van.
meghajtó|adatokat tároló eszköz|A meghajtó megtelt.
memória|működés közbeni adattárolás|A program sok memóriát használ.
processzor|utasításokat végrehajtó egység|A processzor túlmelegedett.
akkumulátor|újratölthető energiaforrás|Az akkumulátor estére lemerült.
töltő|akkumulátort feltöltő eszköz|A töltőt a laptophoz csatlakoztattam.
operációs rendszer|a gép működését kezelő szoftver|Az operációs rendszer frissítést kér.
alkalmazás|feladatra szolgáló program|Az alkalmazás bezárult.
frissítés|szoftver új változatának telepítése|A frissítés újraindítást igényel.
biztonsági mentés|adatok tartalék másolata|A biztonsági mentés tegnap készült.
jelszó|azonosításhoz használt titkos szöveg|A jelszót nem szabad másnak megadni.
felhasználói fiók|személyhez tartozó hozzáférés|A felhasználói fiók zárolva van.
adatbázis|rendszerezett adatok gyűjteménye|Az adatbázis új bejegyzést kapott.
táblázat|sorokból és oszlopokból álló adatlap|A táblázatban összeadtuk a számokat.
fájlformátum|adatok tárolási szerkezete|A fájlformátumot a megnyitás előtt ellenőrizd.
menteni|adatot tartósan megőrizni|A dokumentumot menteni kell.|verb
újraindítani|működést újrakezdeni|A frissítés után újra kell indítani a gépet.|verb
""",
    "internet_ai": """internet|világméretű számítógép-hálózat|Az internet ma reggel megszakadt.
honlap|webhely kezdőoldala|A honlapon megtaláltam a nyitvatartást.
weboldal|böngészőben megjelenő oldal|A weboldal lassan töltődik be.
böngésző|weboldalak megjelenítésére való program|A böngészőben új lapot nyitottam.
hivatkozás|másik oldalra mutató kapcsolat|A hivatkozás egy tájékoztatóra mutat.
keresőmotor|webes keresést végző szolgáltatás|A keresőmotor több találatot adott.
keresési találat|keresés eredményeként megjelenő elem|Az első keresési találat hasznos volt.
e-mail|elektronikus levél|Az e-mail mellékletet is tartalmazott.
postafiók|elektronikus levelek tárhelye|A postafiók megtelt.
melléklet|levélhez csatolt fájl|A mellékletet külön kellett megnyitni.
vezeték nélküli hálózat|kábel nélküli helyi hálózat|A vezeték nélküli hálózat neve megváltozott.
útválasztó|hálózati forgalmat továbbító eszköz|Az útválasztót újraindítottam.
hálózati kapcsolat|eszközök közti adatkapcsolat|A hálózati kapcsolat helyreállt.
letöltés|adat fogadása távoli gépről|A letöltés még folyamatban van.
feltöltés|adat küldése távoli gépre|A feltöltés végén üzenet jelent meg.
videóhívás|képet és hangot továbbító hívás|A videóhívás alatt elment a hang.
üzenetküldő|elektronikus üzeneteket továbbító alkalmazás|Az üzenetküldő értesítést jelzett.
értesítés|új eseményről szóló jelzés|Az értesítés a képernyőn jelent meg.
mesterséges intelligencia|gépi intelligens feladatmegoldás|A mesterséges intelligencia segíthet a keresésben.
nyelvi modell|szövegek valószínűségeit tanuló modell|A nyelvi modell több mondatot javasolt.
tanítóadat|modell tanítására használt adat|A tanítóadat minőségét ellenőrizni kell.
gépi tanulás|adatokból történő algoritmikus tanulás|A gépi tanulás mintákat keres az adatokban.
fordítóprogram|szöveget más nyelvre átültető program|A fordítóprogram kihagyott egy mondatot.
parancs|programnak adott utasítás|A parancs hibát jelzett.
hozzáférés|erőforrás használatának lehetősége|A hozzáféréshez engedély szükséges.
letölteni|távoli helyről adatot fogadni|A fájlt le lehet tölteni az oldalról.|verb
keresni|információt felkutatni|Az interneten útvonalat lehet keresni.|verb
""",
    "healthcare": """orvos|gyógyítással foglalkozó szakember|Az orvos megvizsgálta a beteget.
ápoló|betegek ellátását végző szakember|Az ápoló megmérte a lázat.
beteg|egészségi panasszal ellátott személy|A beteg vizsgálatra vár.
rendelő|járóbeteg-ellátás helye|A rendelő délután nyitva van.
kórház|fekvőbeteg-ellátó intézmény|A kórházban új osztály nyílt.
időpontfoglalás|vizsgálati idő előzetes lefoglalása|Az időpontfoglalás telefonon történt.
vizsgálat|egészségi állapot ellenőrzése|A vizsgálat tíz percig tartott.
lelet|vizsgálat eredményét rögzítő irat|A lelet holnap készül el.
recept|gyógyszer kiadását elrendelő irat|A receptet az orvos írta fel.
gyógyszer|betegség kezelésére használt készítmény|A gyógyszert az előírás szerint kell bevenni.
gyógyszertár|gyógyszert kiadó üzlet|A gyógyszertár a téren található.
tabletta|préselt szilárd gyógyszerforma|A tablettát vízzel vette be.
oltás|védőoltás beadása|Az oltás előtt kérdéseket tettek fel.
láz|emelkedett testhőmérséklet|A láz estére csökkent.
vérnyomás|a vér érfalra gyakorolt nyomása|Az ápoló megmérte a vérnyomást.
pulzus|szívverés okozta érlüktetés|A pulzus nyugalomban lassabb lett.
tünet|betegség észlelhető jele|A tünet reggel jelentkezett.
köhögés|légutak reflexes tisztulása|A köhögés éjszaka erősödött.
seb|sérült szövetrész|A sebet tiszta kötéssel fedték le.
kötés|seb védelmére szolgáló fedés|A kötést naponta ellenőrizték.
mentőautó|sürgősségi betegszállító jármű|A mentőautó megérkezett a házhoz.
sürgősségi osztály|azonnali ellátást nyújtó részleg|A sürgősségi osztályon sokan vártak.
laborvizsgálat|minták laboratóriumi elemzése|A laborvizsgálat eredménye megérkezett.
egészségbiztosítás|egészségügyi ellátás finanszírozási rendszere|Az egészségbiztosítás adatait ellenőrizték.
gyógytorna|mozgásterápiás kezelés|A gyógytorna hetente kétszer van.
vizsgálni|egészségi állapotot ellenőrizni|Az orvosnak meg kell vizsgálnia a beteget.|verb
beoltani|védőoltást beadni|A rendelőben délután is beoltják a jelentkezőket.|verb
""",
    "education": """iskola|szervezett oktatás intézménye|Az iskola a falu közepén áll.
óvoda|kisgyermekek nevelési intézménye|Az óvoda reggel hétkor nyit.
tanár|oktatást végző szakember|A tanár felírta a feladatot.
tanuló|iskolában tanuló személy|A tanuló jelentkezett az órán.
osztályterem|tanórák helyisége|Az osztályteremben kinyitották az ablakot.
tanóra|szervezett oktatási időszak|A tanóra negyvenöt percig tart.
órarend|tanórák időbeosztása|Az órarend szerint ma matematika lesz.
tankönyv|oktatáshoz készített könyv|A tankönyv harmadik fejezetét olvastuk.
füzet|kézírásos jegyzetek könyvecskéje|A füzet első oldalára írtam a címet.
házi feladat|otthon elvégzendő iskolai munka|A házi feladat elkészült estére.
dolgozat|írásbeli iskolai számonkérés|A dolgozat pénteken lesz.
vizsga|tudás hivatalos számonkérése|A vizsga délelőtt kezdődik.
jegy|teljesítmény osztályzata|A jegyet beírták a naplóba.
könyvtár|könyveket hozzáférhetővé tevő intézmény|A könyvtárból két könyvet kölcsönöztem.
kölcsönzés|könyv ideiglenes használatra átvétele|A kölcsönzéshez olvasójegy kell.
tanszék|egyetemi oktatási szervezeti egység|A tanszék előadást szervezett.
egyetem|felsőoktatási intézmény|Az egyetem új képzést indított.
ösztöndíj|tanulást támogató pénzbeli juttatás|Az ösztöndíj kérelmét ma adták be.
bizonyítvány|tanulmányi eredményt igazoló irat|A bizonyítványt év végén osztják ki.
tananyag|elsajátítandó oktatási tartalom|A tananyag a honlapon is elérhető.
szótár|szavakat és jelentéseiket tartalmazó könyv|A szótárban megkerestük a szót.
fordítás|szöveg más nyelvű megfelelője|A fordításban két mondatot javítottunk.
csoportmunka|közösen végzett tanulási feladat|A csoportmunka az óra végén kezdődött.
tanterv|oktatási követelmények terve|A tanterv tartalmazza a témakört.
beiratkozás|tanulói jogviszony létesítése|A beiratkozás júniusban lesz.
tanulni|ismeretet elsajátítani|A vizsgára holnap kell tanulni.|verb
kölcsönözni|könyvet ideiglenes használatra átvenni|A könyvtárból lehet könyvet kölcsönözni.|verb
""",
    "employment": """munkahely|munkavégzés helye|A munkahely közel van az állomáshoz.
munkaszerződés|munkaviszonyt rögzítő megállapodás|A munkaszerződésben szerepel a munkaidő.
munkáltató|foglalkoztató fél|A munkáltató értesítette a dolgozókat.
munkavállaló|munkaviszonyban dolgozó személy|A munkavállaló szabadságot kért.
álláshirdetés|betöltendő munka közzétett leírása|Az álláshirdetés tapasztalatot kér.
önéletrajz|szakmai előzmények írásos összefoglalója|Az önéletrajzot csatoltam a levélhez.
állásinterjú|állásjelölttel folytatott beszélgetés|Az állásinterjú holnap lesz.
munkaidő|munkára előírt idő|A munkaidő reggel nyolckor kezdődik.
műszak|váltásban végzett munka időszaka|Az éjszakai műszak véget ért.
szabadság|munkavégzés alóli engedélyezett pihenőidő|A szabadság idejét előre egyeztettük.
munkabér|munkáért járó fizetés|A munkabér pénteken érkezett meg.
bérjegyzék|fizetés részleteit tartalmazó irat|A bérjegyzéken látszik a levonás.
adó|közterhek fedezésére fizetett összeg|Az adó összegét feltüntették.
járulék|jogszabály szerinti hozzájárulás|A járulék a bérjegyzéken szerepel.
vállalkozás|üzleti tevékenységet végző szervezet|A vállalkozás új üzletet nyitott.
vállalat|gazdasági szervezet|A vállalat új telephelyet keres.
ügyfél|szolgáltatást igénybe vevő fél|Az ügyfél időpontot kért.
megrendelés|áru vagy szolgáltatás igénylése|A megrendelés tegnap érkezett.
árajánlat|javasolt árat tartalmazó ajánlat|Az árajánlatot elküldték az ügyfélnek.
számla|fizetési kötelezettséget rögzítő bizonylat|A számlát határidő előtt kifizették.
költségvetés|bevételek és kiadások terve|A költségvetést a megbeszélésen elfogadták.
értekezlet|szervezett munkahelyi megbeszélés|Az értekezlet fél tízkor kezdődik.
határidő|feladat teljesítésének végső időpontja|A határidő péntekre esik.
projekt|meghatározott célú szervezett munka|A projekt következő szakasza indul.
beszerzés|szükséges áruk megszerzése|A beszerzés az új eszközökre vonatkozik.
raktár|áruk tárolására szolgáló hely|A raktárban megszámolták a dobozokat.
alkalmazni|munkaviszonyba felvenni|A vállalat új dolgozót szeretne alkalmazni.|verb
megrendelni|árut vagy szolgáltatást igényelni|Az eszközöket ma kell megrendelni.|verb
""",
    "public_services": """önkormányzat|helyi közigazgatási testület|Az önkormányzat ülést tartott.
polgármesteri hivatal|helyi ügyintézés intézménye|A polgármesteri hivatal hétfőn nyitva van.
ügyintéző|hivatali ügyeket kezelő dolgozó|Az ügyintéző átvette az iratot.
kérelem|hivatalos kérés|A kérelmet írásban nyújtották be.
nyomtatvány|kitöltendő szabványos űrlap|A nyomtatványt alá kell írni.
igazolás|tényt igazoló hivatalos irat|Az igazolás elkészült.
személyi igazolvány|személyazonosságot igazoló okmány|A személyi igazolvány érvényességét ellenőrizték.
lakcímkártya|lakcímet igazoló okmány|A lakcímkártya az iratok között van.
anyakönyvi kivonat|anyakönyvi bejegyzést igazoló irat|Az anyakönyvi kivonatot kikérték.
okmányiroda|okmányügyeket intéző hivatal|Az okmányirodába időpontot foglaltam.
adóhivatal|adóügyeket intéző szerv|Az adóhivatal levelet küldött.
posta|postai szolgáltatás helye|A posta délben bezár.
postai küldemény|postán továbbított tárgy|A postai küldemény megérkezett.
ajánlott levél|feladáskor igazolt levél|Az ajánlott levélhez bizonylat jár.
közszolgáltatás|közösségi szükségletet ellátó szolgáltatás|A közszolgáltatás elérhetőségét javítják.
vízszolgáltatás|vezetékes vízellátás|A vízszolgáltatás rövid időre szünetel.
áramszolgáltatás|villamosenergia-ellátás|Az áramszolgáltatás reggel helyreállt.
hulladékgyűjtés|hulladék összeszedése|A hulladékgyűjtés csütörtökön lesz.
szelektív gyűjtés|hulladékfajták elkülönített gyűjtése|A szelektív gyűjtéshez külön edények vannak.
közvilágítás|utcák közösségi megvilágítása|A közvilágítás este kapcsol be.
segélyhívás|sürgős segítség telefonos kérése|A segélyhívás során megadták a helyszínt.
rendőrség|közbiztonságért felelős szerv|A rendőrség felvette a bejelentést.
bejelentés|hivatalosan közölt esemény vagy adat|A bejelentést nyilvántartásba vették.
engedély|tevékenység végzését jóváhagyó irat|Az engedély még érvényes.
ügyfélkapcsolat|ügyfelekkel való kapcsolattartás|Az ügyfélkapcsolat telefonon is működik.
elektronikus ügyintézés|hivatalos ügyek digitális intézése|Az elektronikus ügyintézéshez azonosítás kell.
kérelmezni|hivatalosan kérni|Az igazolást online is lehet kérelmezni.|verb
bejelenteni|hivatalosan közölni|A lakcímváltozást be kell jelenteni.|verb
""",
    "transport": """autóbusz|közúti tömegközlekedési jármű|Az autóbusz késve érkezett.
vonat|vasúti személy- vagy teherszállító járműsor|A vonat a második vágányra érkezik.
villamos|városi kötöttpályás jármű|A villamos a hídon halad át.
metró|városi gyorsvasút|A metró néhány perc múlva indul.
kerékpár|pedállal hajtott kétkerekű jármű|A kerékpárt a kapunál hagytam.
személyautó|személyszállító gépkocsi|A személyautó a parkolóban áll.
teherautó|áruszállító gépkocsi|A teherautó dobozokat szállít.
megálló|járatok utasfelvételi helye|A következő megálló a téren van.
pályaudvar|nagyobb vasúti állomás|A pályaudvaron sok utas várakozik.
állomás|járatok megállására szolgáló hely|Az állomás a város szélén található.
menetrend|járatok indulási és érkezési idejeinek jegyzéke|A menetrend szerint délben indul a busz.
jegy|utazásra jogosító bizonylat|A jegyet felszállás előtt vettem meg.
bérlet|többszöri utazásra jogosító jegy|A bérlet a hónap végéig érvényes.
jegyautomata|jegyet értékesítő gép|A jegyautomatánál sor áll.
peron|utasok fel- és leszállására szolgáló felület|A peronon várjuk a vonatot.
vágány|vasúti sínpár|A vonat másik vágányra érkezett.
átszállás|másik járatra váltás utazás közben|Az átszállásra öt perc maradt.
kerékpárút|kerékpáros közlekedésre kijelölt út|A kerékpárút az iskola mellett halad.
gyalogátkelő|kijelölt úttest-átkelőhely|A gyalogátkelő előtt megállt az autó.
közlekedési lámpa|forgalmat irányító fényjelző|A közlekedési lámpa zöldre váltott.
parkoló|járművek elhelyezésére kijelölt terület|A parkoló megtelt.
vezetői engedély|járművezetésre jogosító okmány|A vezetői engedély nála van.
üzemanyag|motor működtetésére használt anyag|Az üzemanyag fogytán volt.
benzinkút|üzemanyag értékesítésének helye|A benzinkút éjjel is nyitva van.
sebességkorlátozás|megengedett legnagyobb sebesség előírása|A sebességkorlátozás az iskola előtt szigorúbb.
átszállni|másik járatra váltani|A következő állomáson kell átszállni.|verb
parkolni|járművet megállva elhelyezni|Az épület előtt lehet parkolni.|verb
""",
    "household_urban": """hűtőszekrény|élelmiszert hidegen tartó készülék|A hűtőszekrény ajtaja nyitva maradt.
mosógép|ruhát mosó gép|A mosógép programja lejárt.
mosogatógép|edényeket géppel mosó készülék|A mosogatógépbe tettük a tányérokat.
porszívó|port felszívó takarítógép|A porszívó porzsákját kicseréltem.
mikrohullámú sütő|ételt mikrohullámmal melegítő készülék|A mikrohullámú sütőben megmelegítettem a levest.
villanysütő|elektromos sütőkészülék|A villanysütő előmelegedett.
vízforraló|vizet melegítő készülék|A vízforralóban felforrt a víz.
termosztát|hőmérsékletet szabályozó eszköz|A termosztátot alacsonyabbra állítottam.
fűtés|helyiség melegítésének rendszere|A fűtés reggel bekapcsolt.
bojler|meleg vizet tároló készülék|A bojlerben elfogyott a meleg víz.
vízóra|elfogyasztott vizet mérő eszköz|A vízóra állását felírtuk.
villanyóra|áramfogyasztást mérő eszköz|A villanyóra a bejárat mellett van.
villanyszámla|áramfogyasztásról szóló számla|A villanyszámlát havonta fizetjük.
lakbér|lakás használatáért fizetett díj|A lakbér minden hónapban esedékes.
bérleti szerződés|bérbeadást rögzítő megállapodás|A bérleti szerződés egy évre szól.
társasház|külön tulajdonú lakásokat tartalmazó épület|A társasház udvarát közösen használják.
lift|szintek között közlekedő felvonó|A lift a harmadik emeleten állt meg.
lépcsőház|épületen belüli lépcsős közlekedőtér|A lépcsőházban ég a lámpa.
kaputelefon|bejárattal összekötött beszélőberendezés|A kaputelefon megszólalt.
postaláda|levelek elhelyezésére szolgáló doboz|A postaládában újság volt.
közös költség|társasházi fenntartás megosztott díja|A közös költséget átutaltuk.
szeméttároló|hulladék tárolására szolgáló edény|A szeméttároló fedele lezárult.
bevásárlóközpont|üzleteket egy helyen tartalmazó épület|A bevásárlóközpont vasárnap is nyitva van.
élelmiszerbolt|élelmiszereket árusító üzlet|Az élelmiszerboltban kenyeret vettünk.
játszótér|gyermekek játékára kialakított terület|A játszótér mellett padok vannak.
fűteni|helyiséget melegíteni|Télen reggeltől kell fűteni a lakást.|verb
bérelni|használatért díjat fizetni|A közelben lehet lakást bérelni.|verb
""",
}

