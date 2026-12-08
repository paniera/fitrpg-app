# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - KATALOG DEFINICJI RPG (same dane, bez logiki gry).

Definicja = wspólny opis przedmiotu (nazwa, kategoria, slot, cechy natywne, receptura, wartość, pula zaklęć, opis
fantasy). Jakość (Q1-Q6) i poziom (0-10) to stan konkretnego egzemplarza - nie ma osobnych definicji dla poziomów
(specyfikacja v3.0, rozdz. 29.1). Katalog: 24 zestawy zbroi x 5 części = 120, 72 bronie, 16 przedmiotów lewej ręki,
24 sztuki biżuterii, 108 surowców + Uranit, 30 skarbów, przedmioty specjalne (esencja, zwój, jajko).

Nowe przedmioty dodaje się tu (dane), bez zmian w logice (rozdz. 29.5).
"""
import fitrpg_rpg_balans as B

# ------------------------------------------------------------------------------------------------
#  SUROWCE (rozdz. 8, 21.6): (id, nazwa, grupa, wartość Q1, kolor ikony, opis)
# ------------------------------------------------------------------------------------------------
MATERIALS = [
    ("MET01", "Miedź", "metal", 2, "#c47a45", "Miękki, rudy metal z płytkich kopalni. Kowale uczą się na nim pierwszych uderzeń młota."),
    ("MET02", "Żelazo", "metal", 3, "#8b9099", "Najczęstszy metal królestw. Z niego kuje się większość mieczy i kolczug."),
    ("MET03", "Stal", "metal", 5, "#b9c2cd", "Żelazo hartowane w węglu drzewnym - twardsze i bardziej sprężyste."),
    ("MET04", "Srebro", "metal", 6, "#dfe4ec", "Jasny metal, którego boją się istoty nocy. Ceniony przez zaklinaczy."),
    ("MET05", "Złoto", "metal", 8, "#e7b53e", "Miękkie, ale nieśmiertelne - nie rdzewieje i nie traci blasku."),
    ("MET06", "Tytan", "metal", 12, "#9aa8b8", "Lekki jak stal, a twardy jak skała. Wydobywany głęboko pod górami."),
    ("MET07", "Platyna", "metal", 15, "#e9e8e4", "Rzadki metal o chłodnym połysku, posłuszny magii katalizatorów."),
    ("MET08", "Mithril", "metal", 18, "#cfe7f5", "Srebrzysty metal elfich kowali - lekki niczym tkanina, mocny jak stal."),
    ("MET09", "Adamant", "metal", 22, "#5f6c7a", "Metal tak twardy, że kuje się go tylko w ogniu z kilku kuźni naraz."),
    ("MET10", "Orichalcum", "metal", 26, "#dc8d3c", "Złotoczerwony stop z zatopionych miast, w którym podobno śpi dawna moc."),
    ("MET11", "Żelazo Meteorytowe", "metal", 24, "#4f525b", "Czarne żelazo z gwiazd, które spadły na pustkowia. Tnie jak nic innego."),
    ("MET12", "Stal Gwiezdna", "metal", 30, "#8fb4ff", "Stal hartowana w świetle komety. Mówi się, że pamięta niebo."),
    ("GEM01", "Kwarc", "gem", 3, "#eef2f5", "Przejrzysty kryształ z każdej górskiej szczeliny. Dobry na początek nauki szlifu."),
    ("GEM02", "Ametyst", "gem", 5, "#9b59d0", "Fioletowy kamień, który podobno chroni przed upojeniem i zwątpieniem."),
    ("GEM03", "Rubin", "gem", 8, "#d7263d", "Kamień o barwie krwi, ulubiony przez wojowników ognia."),
    ("GEM04", "Szafir", "gem", 8, "#2f6fd6", "Głęboko niebieski kamień spokoju i jasnego umysłu."),
    ("GEM05", "Szmaragd", "gem", 8, "#1fa865", "Zielony klejnot lasów, w którym druidzi zamykają oddech natury."),
    ("GEM06", "Diament", "gem", 15, "#d9f6ff", "Najtwardszy z kamieni. Rozszczepia światło na wszystkie barwy."),
    ("GEM07", "Onyks", "gem", 9, "#2a2a33", "Czarny, matowy kamień cieni, który pochłania światło świec."),
    ("GEM08", "Opal", "gem", 10, "#bfe7e0", "Mlecznobiały kamień z tęczowymi rozbłyskami w głębi."),
    ("GEM09", "Topaz", "gem", 6, "#f0a830", "Złocisty kamień kupców i podróżnych - przynosi pomyślne wiatry."),
    ("GEM10", "Kamień Księżycowy", "gem", 12, "#c9d6f2", "Bladoniebieski kamień, który świeci tylko w pełni księżyca."),
    ("GEM11", "Krwawnik", "gem", 6, "#7b1e2b", "Ciemnoczerwony kamień z jaśniejszymi żyłkami, noszony przez uzdrowicieli."),
    ("GEM12", "Kamień Smoczego Oka", "gem", 35, "#ff7a1a", "Kamień z pionową źrenicą w środku. Kto długo w niego patrzy, czuje żar."),
    ("GEM13", "Kryształ Runiczny", "gem", 12, "#5ad1e6", "Kryształ z wyrytymi przez naturę runami, które same się rozjaśniają."),
    ("GEM14", "Kryształ Ochronny", "gem", 12, "#8be0c8", "Krystaliczna osłona z jaskiń strażników - pochłania ciosy magii."),
    ("GEM15", "Kryształ Burzy", "gem", 14, "#7f7bff", "Kryształ, w którym uwięziono błyskawicę. Trzeszczy przy dotyku."),
    ("GEM16", "Kryształ Mrozu", "gem", 14, "#a6e8ff", "Wiecznie zimny kryształ z lodowców północy."),
    ("GEM17", "Kryształ Żaru", "gem", 14, "#ff6a3d", "Kryształ, który grzeje dłonie nawet w zimową noc."),
    ("GEM18", "Opal Niebiański", "gem", 30, "#e9d8ff", "Opal z odłamków spadającej gwiazdy, mieniący się kolorami świtu."),
    ("BIO01", "Skóra królika", "bio", 2, "#c9a27e", "Miękka, cienka skóra na podszewki i lekkie rękawice."),
    ("BIO02", "Skóra wilka", "bio", 4, "#8d8478", "Gęste futro i twarda skóra - ulubiony materiał łowców."),
    ("BIO03", "Skóra niedźwiedzia", "bio", 5, "#6b4a33", "Gruba skóra, która zatrzymuje chłód i niejeden cios."),
    ("BIO04", "Skóra lisa", "bio", 4, "#d9773a", "Rude, lśniące futro lisa - lekkie i zwinne jak jego dawny właściciel."),
    ("BIO05", "Skóra dzika", "bio", 3, "#5e4636", "Szorstka i wytrzymała, idealna na pasy i wzmocnienia."),
    ("BIO06", "Skóra trolla", "bio", 8, "#6f7f5a", "Skóra, która podobno sama zasklepia nacięcia."),
    ("BIO07", "Skóra gryfa", "bio", 15, "#b58a45", "Złocista skóra z grzbietu gryfa, lekka jak pergamin."),
    ("BIO08", "Skóra wiwerny", "bio", 12, "#4f7a57", "Łuskowata skóra wiwerny, odporna na jad i płomień."),
    ("BIO09", "Skóra smoka", "bio", 22, "#8e2f2f", "Skóra smoka - ciężka od żaru, który nosiła przez stulecia."),
    ("BIO10", "Skóra pradawnego smoka", "bio", 30, "#5a1f2e", "Skóra smoka starszego niż królestwa. Twardsza niż niejedna zbroja."),
    ("BIO11", "Smocza łuska", "bio", 18, "#b8402c", "Łuska, od której odbijają się strzały i płomienie."),
    ("BIO12", "Łuska wiwerny", "bio", 12, "#5f8f63", "Zielonkawe łuski wiwerny, ostre na krawędziach."),
    ("BIO13", "Pancerz żółwia skalnego", "bio", 10, "#7c7466", "Płyta z grzbietu skalnego żółwia - wygląda jak kamień, waży jak kość."),
    ("BIO14", "Pióro orła", "bio", 3, "#5b4a3a", "Lotka orła, z której wiąże się strzały i lekkie ozdoby."),
    ("BIO15", "Pióro gryfa", "bio", 10, "#d8b56a", "Pióro gryfa niesie wiatr nawet wtedy, gdy powietrze stoi."),
    ("BIO16", "Pióro feniksa", "bio", 28, "#ff8a2a", "Ciepłe pióro, które nie płonie w ogniu, tylko w nim jaśnieje."),
    ("BIO17", "Róg jelenia", "bio", 4, "#cdb89a", "Rozłożysty róg na rękojeści i guziki myśliwskich strojów."),
    ("BIO18", "Róg minotaura", "bio", 12, "#5b4b3d", "Ciężki róg z labiryntu, z którego wraca niewielu."),
    ("BIO19", "Kieł trolla", "bio", 5, "#d6cfb3", "Żółtawy kieł, który kruszy kamień, gdy troll się złości."),
    ("BIO20", "Ząb smoka", "bio", 18, "#f2e6c8", "Ząb smoka - nawet po latach pachnie siarką."),
    ("BIO21", "Ząb pradawnego smoka", "bio", 30, "#fff2d0", "Ząb, przy którym zwykły smoczy wygląda jak drzazga."),
    ("BONE01", "Zwykła kość", "bone", 2, "#e6dcc8", "Kość z pobojowisk i jatek - tania, ale przydatna."),
    ("BONE02", "Kość wilka", "bone", 3, "#ddd3bf", "Lekka kość, z której łowcy rzeźbią amulety."),
    ("BONE03", "Kość niedźwiedzia", "bone", 4, "#d3c7ad", "Gruba kość na rękojeści ciężkich narzędzi."),
    ("BONE04", "Kość trolla", "bone", 8, "#c4c8a8", "Kość trolla jest twarda jak kamień i równie ciężka."),
    ("BONE05", "Kość olbrzyma", "bone", 12, "#cfc3a2", "Jedna kość olbrzyma wystarcza na cały kostur."),
    ("BONE06", "Smocza kość", "bone", 20, "#e9d6b0", "Kość smoka - nie łamie się, tylko śpiewa przy uderzeniu."),
    ("BONE07", "Kość pradawnego smoka", "bone", 32, "#f3e2bd", "Kość tak stara, że zamieniła się w półprzezroczysty kamień."),
    ("BONE08", "Kręg tytana", "bone", 35, "#b9b0a0", "Pojedynczy kręg tytana służy kowalom krasnoludów za kowadło."),
    ("BONE09", "Skamieniały kieł", "bone", 10, "#a9a295", "Kieł dawnej bestii, który przez wieki zamienił się w kamień."),
    ("BONE10", "Rdzeń kostny", "bone", 18, "#e8c9a8", "Żywy szpik w krysztale - alchemicy płacą za niego srebrem."),
    ("TEX01", "Len", "textile", 2, "#d9cdb4", "Prosta, przewiewna tkanina z pól nad rzeką."),
    ("TEX02", "Bawełna", "textile", 2, "#f1ece2", "Miękka tkanina z południowych plantacji."),
    ("TEX03", "Jedwab", "textile", 5, "#e8d9f0", "Gładki jedwab, przez który nie przejdzie żaden komar."),
    ("TEX04", "Jedwab pajęczy", "textile", 8, "#d6dbe0", "Nić olbrzymiego pająka - cienka jak włos, mocna jak lina."),
    ("TEX05", "Jedwab cieni", "textile", 14, "#3a3550", "Tkanina, która w półmroku znika z oczu."),
    ("TEX06", "Włókno burzowe", "textile", 14, "#7f86ff", "Włókno tkane w czasie burzy. Delikatnie trzeszczy."),
    ("TEX07", "Nić srebrna", "textile", 8, "#dce2ea", "Srebrna nić do haftów i wiązań biżuterii."),
    ("TEX08", "Nić złota", "textile", 10, "#e8be52", "Złota nić na ozdobne obszycia i insygnia."),
    ("TEX09", "Nić runiczna", "textile", 18, "#59cbe0", "Nić z wplecionym pyłem runicznym - wzmacnia zaklęcia szwów."),
    ("TEX10", "Nić duchowa", "textile", 20, "#c9f2ff", "Półprzezroczysta nić, której nie da się przeciąć zwykłym ostrzem."),
    ("TEX11", "Włókno pradawnego drzewa", "textile", 12, "#7a9a52", "Włókno z kory drzew starszych niż pierwsze miasta."),
    ("TEX12", "Włókno feniksa", "textile", 25, "#ff9b3d", "Włókno ciepłe w dotyku, które odradza się po rozdarciu."),
    ("WOOD01", "Drewno sosnowe", "wood", 2, "#d8b27a", "Jasne, żywiczne drewno na trzonki i drzewca ćwiczebne."),
    ("WOOD02", "Drewno dębowe", "wood", 3, "#a87b48", "Twarde drewno, które wytrzyma tysiąc uderzeń."),
    ("WOOD03", "Drewno jesionowe", "wood", 3, "#c9a06a", "Sprężyste drewno na drzewca włóczni i halabard."),
    ("WOOD04", "Drewno cisowe", "wood", 6, "#9b5c38", "Cis - drewno najlepszych łuków, sprężyste i trujące w liściach."),
    ("WOOD05", "Drewno hebanowe", "wood", 8, "#3a2b24", "Czarne, ciężkie drewno z dalekich dżungli."),
    ("WOOD06", "Drewno pradawne", "wood", 16, "#6e5a3a", "Drewno z drzew, które pamiętają pierwszych druidów."),
    ("WOOD07", "Skamieniałe drewno", "wood", 18, "#8e8577", "Drewno zamienione w kamień przez wieki snu pod ziemią."),
    ("WOOD08", "Korzeń mandragory", "wood", 10, "#8a6b4f", "Korzeń, który krzyczy, gdy się go wyrywa - dlatego zbiera się go w nausznikach."),
    ("WOOD09", "Liść szmaragdowy", "wood", 8, "#2fbf71", "Liść, który nie usycha i zawsze pachnie wiosną."),
    ("WOOD10", "Żywica bursztynowa", "wood", 7, "#f0a52a", "Złocista żywica, w której czasem zastyga mały owad."),
    ("STONE01", "Zwykły kamień", "stone", 2, "#9a9a95", "Polny kamień na fundamenty i obciążniki."),
    ("STONE02", "Granit", "stone", 3, "#8f8a86", "Twardy, nakrapiany kamień murów obronnych."),
    ("STONE03", "Bazalt", "stone", 4, "#4f5257", "Ciemny kamień z zastygłej lawy."),
    ("STONE04", "Marmur", "stone", 5, "#ece9e4", "Biały kamień pałaców i posągów bohaterów."),
    ("STONE05", "Obsydian", "stone", 10, "#2d2a33", "Szkliwo wulkanów - kruche, ale ostre jak brzytwa."),
    ("STONE06", "Czarny obsydian", "stone", 18, "#141219", "Najczarniejszy obsydian, który nie odbija nawet blasku ognia."),
    ("STONE07", "Piaskowiec runiczny", "stone", 12, "#d9b36a", "Piaskowiec z ruin, w którym wciąż tlą się dawne runy."),
    ("STONE08", "Kamień księżycowy", "stone", 16, "#b9c4dd", "Blady kamień z kraterów, lżejszy niż wygląda."),
    ("STONE09", "Głaz tytanowy", "stone", 24, "#76818c", "Kamień przesycony tytanem - kowale kruszą go tygodniami."),
    ("STONE10", "Cegła runiczna", "stone", 8, "#b4553f", "Cegła wypalona w ogniu z runą ochronną."),
    ("ALC01", "Pył żaru", "alchemy", 8, "#ff7b39", "Rozżarzony pył z serca pieca - parzy nawet przez rękawicę."),
    ("ALC02", "Pył mrozu", "alchemy", 8, "#9fe3ff", "Pył, który szroni powietrze wokół fiolki."),
    ("ALC03", "Pył burzy", "alchemy", 8, "#8f8cff", "Pył zebrany z miejsc, w które uderzył piorun."),
    ("ALC04", "Pył cienia", "alchemy", 12, "#4b4466", "Pył, który rzuca cień nawet w zupełnej ciemności."),
    ("ALC05", "Esencja życia", "alchemy", 15, "#5fe08a", "Zielona esencja, od której więdnące rośliny znów się prostują."),
    ("ALC06", "Esencja pustki", "alchemy", 22, "#2a1f3d", "Esencja, która pochłania dźwięk w promieniu kroku."),
    ("ALC07", "Esencja gwiezdna", "alchemy", 30, "#b8c8ff", "Krople światła zebrane w noc spadających gwiazd."),
    ("ALC08", "Rdzeń ognia", "alchemy", 12, "#ff5a2a", "Żywy płomień zamknięty w kamiennej łupinie."),
    ("ALC09", "Rdzeń lodu", "alchemy", 12, "#7fd6ff", "Kawałek wiecznego lodu, który nie topnieje w dłoni."),
    ("ALC10", "Rdzeń błyskawicy", "alchemy", 15, "#a28bff", "Rdzeń z uwięzionym wyładowaniem - nie dotykać gołą ręką."),
    ("ALC11", "Łza feniksa", "alchemy", 35, "#ffb347", "Łza, która podobno goi każdą ranę, jeśli spadnie na nią o świcie."),
    ("ALC12", "Popiół smoka", "alchemy", 30, "#6a5a55", "Popiół smoczego ognia, wciąż ciepły po latach."),
    ("ALC13", "Pył pradawnej magii", "alchemy", 25, "#d58cff", "Pył z rozpadłych artefaktów dawnych magów."),
    ("ALC14", "Odłamek czasu", "alchemy", 40, "#e8e0b0", "Odłamek, w którym ziarenka piasku przesypują się w górę."),
    ("ALC15", "Odłamek duszy", "alchemy", 35, "#c6f1ff", "Zimny, świecący odłamek - mówi się, że szepcze imiona."),
]
URANIT = ("URANIT", "Uranit", "special", B.URANIT_SELL, "#35d9b5",
          "Niebieskozielony minerał, który rozpala w przedmiotach drzemiącą jakość. Zawsze rzadki, nigdy lepszy ani gorszy.")
BASIC_MATS = ["MET01", "MET02", "TEX01", "TEX02", "BIO01", "BIO02", "BIO05", "BONE01", "WOOD01", "WOOD02", "STONE01",
              "STONE02"]                                    # surowce podstawowe (oferty handlarza)
MAT_GROUP_NAMES = {"metal": "Metale", "gem": "Kamienie i kryształy", "bio": "Skóry, łuski i pióra", "bone": "Kości",
                   "textile": "Tkaniny i nici", "wood": "Drewno i rośliny", "stone": "Kamień i budulec",
                   "alchemy": "Materiały alchemiczne", "special": "Specjalne"}

# ------------------------------------------------------------------------------------------------
#  SKARBY (rozdz. 9, 21.7): (id, nazwa, wartość Q1, kolor, opis)
# ------------------------------------------------------------------------------------------------
TREASURES = [
    ("TR01", "Stara miedziana moneta", 10, "#c47a45", "Moneta z twarzą króla, którego imienia nikt już nie pamięta."),
    ("TR02", "Pęknięty sygnet szlachcica", 18, "#e2b13c", "Sygnet z herbem rodu, który wygasł w czasie wielkiej zarazy."),
    ("TR03", "Zardzewiała korona", 22, "#a06a3a", "Korona małego księstwa - rdza zjadła klejnoty, ale nie godność."),
    ("TR04", "Gobliński talizman", 15, "#7fa04a", "Talizman z kości i sznurka. Goblini wierzą, że odpędza pecha."),
    ("TR05", "Srebrna łyżka królewska", 25, "#dfe4ec", "Łyżka z królewskiej zastawy, zgubiona podczas ucieczki dworu."),
    ("TR06", "Złoty puchar", 45, "#e7b53e", "Puchar zwycięzców turnieju, który odbywał się co sto lat."),
    ("TR07", "Miniatura smoczej czaszki", 60, "#e9d6b0", "Czaszka małej wiwerny oprawiona jak relikwia."),
    ("TR08", "Starożytny kompas", 35, "#b98a4a", "Kompas, którego igła wskazuje nie północ, lecz najbliższy skarb."),
    ("TR09", "Mapa zapomnianych ruin", 50, "#d9c38f", "Mapa z zaznaczonym miejscem, którego nie ma na żadnej innej."),
    ("TR10", "Złamana pieczęć króla", 70, "#c0392b", "Pieczęć, którą złamano w dniu upadku królestwa."),
    ("TR11", "Kryształowa figurka gryfa", 65, "#bfe7f5", "Figurka tak przejrzysta, że widać przez nią gwiazdy."),
    ("TR12", "Statuetka trolla", 40, "#6f7f5a", "Kamienna statuetka - podobno w nocy zmienia pozycję."),
    ("TR13", "Pióro feniksa w szklanej oprawie", 100, "#ff8a2a", "Pióro zamknięte w szkle, żeby nie spaliło komnaty."),
    ("TR14", "Smoczy kieł w złotej oprawie", 90, "#f2e6c8", "Trofeum łowcy smoków, oprawione przez złotnika z południa."),
    ("TR15", "Zaginiony medal legionu", 55, "#b9c2cd", "Medal za odwagę legionu, który zaginął w górskiej przełęczy."),
    ("TR16", "Pierścień bez kamienia", 20, "#e2b13c", "Pusta oprawa czeka na klejnot, który ktoś kiedyś wyłuskał."),
    ("TR17", "Skrzynka z dawnymi monetami", 80, "#a87b48", "Okuta skrzynka pełna monet z różnych epok."),
    ("TR18", "Bursztynowa relikwia", 75, "#f0a52a", "Bursztyn z zatopionym listkiem z pierwszego lasu świata."),
    ("TR19", "Fragment posągu tytana", 110, "#9a9a95", "Kamienny palec tytana - wielkości dorosłego człowieka."),
    ("TR20", "Zwój bez czytelnego tekstu", 30, "#e8dcc0", "Zwój, na którym litery uciekają, gdy próbuje się je czytać."),
    ("TR21", "Zegar kieszonkowy z Otchłani", 85, "#4b4466", "Zegarek, który tyka wstecz i nigdy nie trzeba go nakręcać."),
    ("TR22", "Naczynie alchemika", 65, "#5fe08a", "Kolba z resztką mikstury, która zmienia kolor co godzinę."),
    ("TR23", "Maska dawnego władcy", 120, "#e7b53e", "Złota maska pośmiertna władcy pustynnego imperium."),
    ("TR24", "Karta nawigacyjna gwiezdnego żeglarza", 100, "#8fb4ff", "Mapa nieba z trasami, którymi żeglowano między gwiazdami."),
    ("TR25", "Serce kryształowego golema", 140, "#8be0c8", "Kryształ, który pulsuje słabo, jakby golem wciąż śnił."),
    ("TR26", "Pęknięty artefakt księżycowy", 95, "#c9d6f2", "Tarcza z srebra i kamienia księżycowego, pęknięta na pół."),
    ("TR27", "Skrzydło pradawnego motyla", 45, "#9bd0ff", "Skrzydło motyla wielkości dłoni, twarde jak szkło."),
    ("TR28", "Rubinowy amulet bez mocy", 100, "#d7263d", "Amulet, którego magia wygasła, ale rubin nadal zachwyca."),
    ("TR29", "Relikwiarz pustynnego króla", 130, "#d9b36a", "Relikwiarz z piaskowca i złota z grobowca pod wydmami."),
    ("TR30", "Złoty fragment smoczego jaja", 150, "#ffd36a", "Skorupka złotego smoczego jaja - smok wykluł się dawno temu."),
]

# ------------------------------------------------------------------------------------------------
#  ZESTAWY ZBROI (rozdz. 5.4): 24 zestawy x 5 części
# ------------------------------------------------------------------------------------------------
# (id, archetyp, nazwa zestawu, [nazwy części: hełm, napierśnik, rękawice, nogawice, buty], [(materiał, udział)],
#  materiał pomocniczy, bonus 2/5, bonus 4/5, (id efektu 5/5, nazwa, opis), wada, kolory (główny, drugi, akcent),
#  korekta bazowego pancerza całego zestawu, legenda zestawu)
ARMOR_SETS = [
    ("L01", "light", "Wędrowca", ["Skórzany kaptur Wędrowca", "Kaftan Wędrowca", "Rękawice Wędrowca", "Spodnie Wędrowca",
                                  "Buty Wędrowca"], [("BIO01", .7), ("TEX01", .3)], "TEX02",
     [("dodge", .012)], [("aps", .018)], ("lekki_krok", "Lekki krok", "Po udanym uniku następny atak zadaje +20% obrażeń."),
     [("resPhys", -.015)], ("#8a6a4a", "#cdbd9a", "#5e8a4a"), 0,
     "Strój ludzi gościńca, którzy przemierzali królestwa z jednym tobołkiem i nigdy nie gubili drogi."),
    ("L02", "light", "Leśnego Łowcy", ["Kaptur Leśnego Łowcy", "Kaftan Leśnego Łowcy", "Rękawice Leśnego Łowcy",
                                       "Nogawice Leśnego Łowcy", "Buty Leśnego Łowcy"], [("BIO02", .6), ("WOOD04", .4)], "TEX01",
     [("crit", .029)], [("dmgRanged", .072)], ("instynkt_lowcy", "Instynkt łowcy", "Pierwsze trafienie w pojedynku ma +15 pp szansy krytycznej."),
     [("hpPct", -.02)], ("#3f5a35", "#8d8478", "#c9a24a"), 0,
     "Łowcy z puszczy szyli te stroje z wilczych skór, by stąpać ciszej niż zwierzyna, na którą polowali."),
    ("L03", "light", "Cienia", ["Maska Cienia", "Pancerz Cienia", "Rękawice Cienia", "Nogawice Cienia", "Buty Cienia"],
     [("TEX05", .5), ("STONE05", .5)], "TEX03",
     [("dodge", .022)], [("critDmg", .043)], ("znikniecie", "Zniknięcie", "Raz na pojedynek pierwszy otrzymany cios ma 15% szansy na całkowite uniknięcie."),
     [("hpPct", -.03)], ("#2e2a40", "#4b4466", "#8a7cff"), 0,
     "Bractwo Cienia nie ma siedziby ani imion. Zostawia po sobie tylko ten strój - i ciszę."),
    ("L04", "light", "Wichru", ["Diadem Wichru", "Tunika Wichru", "Rękawice Wichru", "Nogawice Wichru", "Buty Wichru"],
     [("BIO15", .7), ("MET04", .3)], "TEX07",
     [("aps", .03)], [("dodge", .02)], ("prad_powietrza", "Prąd powietrza", "Krytyczny Szybki atak zadaje pełne obrażenia (bez kary szybkiego ataku)."),
     [], ("#cfe0ea", "#d8b56a", "#7fc4e8"), -4,
     "Strój jeźdźców gryfów z wysokich gniazd - lekki jak powiew, który nosi ich wierzchowce."),
    ("L05", "light", "Płomiennego Lisa", ["Maska Płomiennego Lisa", "Kaftan Płomiennego Lisa", "Rękawice Płomiennego Lisa",
                                          "Nogawice Płomiennego Lisa", "Buty Płomiennego Lisa"], [("BIO04", .5), ("ALC08", .5)], "ALC01",
     [("resFire", .028)], [("aps", .021)], ("zarzacy_slad", "Żarzący ślad", "12% obrażeń ataku podstawowego zamienia się w ogień."),
     [("resIce", -.03)], ("#d9773a", "#6a2f1e", "#ffb347"), 0,
     "Legenda mówi o lisie, który ukradł ogień z kuźni boga. Kto nosi jego barwy, biegnie tak samo zuchwale."),
    ("L06", "light", "Księżycowej Strzały", ["Kaptur Księżycowej Strzały", "Tunika Księżycowej Strzały",
                                             "Rękawice Księżycowej Strzały", "Nogawice Księżycowej Strzały",
                                             "Buty Księżycowej Strzały"], [("MET04", .5), ("TEX03", .5)], "GEM10",
     [("dmgRanged", .03)], [("crit", .02)], ("celownik_ksiezyca", "Celownik księżyca", "Mocny cios z łuku lub kuszy zadaje +10% obrażeń."),
     [("resPhys", -.03)], ("#c9d6f2", "#4a5a8a", "#e8eeff"), 0,
     "Strzelczynie z wieży nad jeziorem strzelały tylko przy pełni. Ich srebrne stroje odbijają światło księżyca."),
    ("L07", "light", "Burzowego Tancerza", ["Diadem Burzowego Tancerza", "Płaszcz Burzowego Tancerza",
                                            "Rękawice Burzowego Tancerza", "Nogawice Burzowego Tancerza",
                                            "Buty Burzowego Tancerza"], [("TEX06", .6), ("MET03", .4)], "GEM15",
     [("resLight", .04)], [("aps", .03)], ("wyladowanie", "Wyładowanie", "Co czwarty atak dodaje 8% obrażeń od błyskawic."),
     [("resPoison", -.03)], ("#4a4f9e", "#b9c2cd", "#a28bff"), 0,
     "Tancerze burzy walczyli na dachach w czasie nawałnic - im głośniej grzmiało, tym szybciej się poruszali."),
    ("L08", "light", "Feniksa", ["Pióropusz Feniksa", "Szata Feniksa", "Rękawice Feniksa", "Nogawice Feniksa",
                                 "Buty Feniksa"], [("BIO16", .7), ("MET05", .3)], "TEX12",
     [("resFire", .05)], [("hpPct", .05)], ("popiol_odrodzenia", "Popiół odrodzenia", "Raz w pojedynku, gdy HP spadnie do zera, postać odzyskuje 8% maksymalnego HP (bardzo mocny cios może przebić tę rezerwę)."),
     [("resIce", -.02)], ("#ff8a2a", "#e7b53e", "#ffe08a"), 0,
     "Szaty z piór feniksa przekazywano w zakonie tylko temu, kto raz już wrócił z pewnej śmierci."),
    ("M09", "medium", "Żelaznego Strażnika", ["Hełm Żelaznego Strażnika", "Kirys Żelaznego Strażnika",
                                              "Rękawice Żelaznego Strażnika", "Nogawice Żelaznego Strażnika",
                                              "Buty Żelaznego Strażnika"], [("MET02", .8), ("BIO05", .2)], "BIO02",
     [("armorPct", .048)], [("hpPct", .04)], ("postawa_straznika", "Postawa strażnika", "Obrona zmniejsza otrzymane obrażenia o dodatkowe 11%."),
     [("dodge", -.015)], ("#8b9099", "#5e4636", "#c0392b"), 0,
     "Mówi się, że pierwsze sztuki tej zbroi wykuto z metalu spod ruin dawnej warowni. Strażnicy nosili ją w noce, gdy z gór schodziły bestie."),
    ("M10", "medium", "Najemnika", ["Hełm Najemnika", "Pancerz Najemnika", "Rękawice Najemnika", "Nogawice Najemnika",
                                    "Buty Najemnika"], [("MET03", .6), ("BIO03", .4)], "TEX01",
     [("atk", .032)], [("crit", .026)], ("zaprawiony", "Zaprawiony w boju", "Po otrzymaniu krytyka następny atak zadaje +30% obrażeń."),
     [("resMagic", -.015)], ("#7d858f", "#6b4a33", "#d68910"), 0,
     "Każda rysa na tym pancerzu to inna wojna, w której walczył ktoś za cudze złoto."),
    ("M11", "medium", "Srebrnego Strażnika", ["Hełm Srebrnego Strażnika", "Pancerz Srebrnego Strażnika",
                                              "Rękawice Srebrnego Strażnika", "Nogawice Srebrnego Strażnika",
                                              "Buty Srebrnego Strażnika"], [("MET04", .7), ("MET02", .3)], "TEX07",
     [("resMagic", .04)], [("armorPct", .03)], ("srebrna_pieczec", "Srebrna pieczęć", "Zmniejsza siłę zaklęć przeciwnika o 8%."),
     [("aps", -.02)], ("#dfe4ec", "#8b9099", "#5a8fd6"), 0,
     "Straż świątyń nosiła srebrne pancerze, od których odbijały się przekleństwa i złe uroki."),
    ("M12", "medium", "Runicznego Kowala", ["Hełm Runicznego Kowala", "Kirys Runicznego Kowala", "Rękawice Runicznego Kowala",
                                            "Nogawice Runicznego Kowala", "Buty Runicznego Kowala"],
     [("MET02", .6), ("GEM13", .4)], "TEX09",
     [("resElem", .025)], [("dmgMagic", .025)], ("runiczny_rezonans", "Runiczny rezonans", "Zaklęcia ognia, lodu, błyskawic i trucizny zadają +25% obrażeń."),
     [("dodge", -.015)], ("#6a7480", "#5ad1e6", "#1f8aa0"), 0,
     "Kowale runiczni wykuwali zbroje dla siebie, a każdy nit nosił runę - dlatego kuźnia nigdy ich nie parzyła."),
    ("M13", "medium", "Smoczej Łuski", ["Hełm Smoczej Łuski", "Napierśnik Smoczej Łuski", "Rękawice Smoczej Łuski",
                                        "Nogawice Smoczej Łuski", "Buty Smoczej Łuski"], [("BIO11", .6), ("MET02", .4)], "BIO08",
     [("resFire", .05)], [("hpPct", .05)], ("serce_smoka", "Serce smoka", "Mocny cios raz na trzy rundy dodaje ognisty efekt 12% obrażeń."),
     [("aps", -.03)], ("#b8402c", "#5a5f68", "#ffb347"), 0,
     "Zbroja z łusek zrzuconych przez smoka podczas snu - kto ją nosi, czuje w piersi echo smoczego serca."),
    ("M14", "medium", "Kryształowego Strażnika", ["Diadem Kryształowego Strażnika", "Pancerz Kryształowego Strażnika",
                                                  "Rękawice Kryształowego Strażnika", "Nogawice Kryształowego Strażnika",
                                                  "Buty Kryształowego Strażnika"], [("GEM14", .5), ("MET03", .5)], "TEX09",
     [("resMagic", .03)], [("armorPct", .03)], ("krysztalowa_bariera", "Kryształowa bariera", "Pierwsze otrzymane w pojedynku trafienie z obrażeniami magii lub żywiołów jest słabsze o 20%."),
     [("aps", -.02)], ("#8be0c8", "#b9c2cd", "#e8fff8"), 0,
     "Strażnicy kryształowych jaskiń wplatali w stal okruchy, które pochłaniają magię jak gąbka wodę."),
    ("M15", "medium", "Rycerza Horyzontu", ["Hełm Rycerza Horyzontu", "Kirys Rycerza Horyzontu", "Rękawice Rycerza Horyzontu",
                                            "Nogawice Rycerza Horyzontu", "Buty Rycerza Horyzontu"],
     [("MET05", .5), ("MET03", .5)], "BIO03",
     [("atk", .02)], [("hpPct", .02)], ("rownowaga", "Równowaga", "Po wykonaniu obrony następny atak zadaje +8% obrażeń."),
     [("resElem", -.01)], ("#e7b53e", "#b9c2cd", "#2e86de"), 0,
     "Rycerze Horyzontu ślubowali jechać zawsze ku linii nieba - złoto na ich zbrojach błyszczało o świcie."),
    ("M16", "medium", "Szmaragdowego Druida", ["Diadem Szmaragdowego Druida", "Szata Szmaragdowego Druida",
                                               "Rękawice Szmaragdowego Druida", "Nogawice Szmaragdowego Druida",
                                               "Buty Szmaragdowego Druida"], [("GEM05", .5), ("WOOD06", .5)], "TEX11",
     [("resPoison", .041)], [("lifesteal", .015)], ("zielona_regeneracja", "Zielona regeneracja", "Po każdej trzeciej rundzie odzyskuje 1% maksymalnego HP."),
     [("resFire", -.04)], ("#1fa865", "#6e5a3a", "#b6f0a0"), 0,
     "Druidzi z kręgu szmaragdu nosili korę i klejnoty, by las rozpoznawał ich jako swoich."),
    ("H17", "heavy", "Miedzianego Bastionu", ["Hełm Miedzianego Bastionu", "Napierśnik Miedzianego Bastionu",
                                              "Rękawice Miedzianego Bastionu", "Nogawice Miedzianego Bastionu",
                                              "Buty Miedzianego Bastionu"], [("MET01", .7), ("BIO03", .3)], "BONE01",
     [("blockRed", .04)], [("hpPct", .028)], ("miedziany_mur", "Miedziany mur", "Obrona daje dodatkowe 8% redukcji obrażeń."),
     [("aps", -.03)], ("#c47a45", "#6b4a33", "#e8a06a"), 0,
     "Pierwsze ciężkie zbroje królestwa kuto z miedzi - zielenieją z wiekiem, ale nie pękają."),
    ("H18", "heavy", "Żelaznego Muru", ["Hełm Żelaznego Muru", "Napierśnik Żelaznego Muru", "Rękawice Żelaznego Muru",
                                        "Nogawice Żelaznego Muru", "Buty Żelaznego Muru"], [("MET02", 1.0)], "MET03",
     [("armorPct", .05)], [("hpPct", .05)], ("nieugiety", "Nieugięty", "Pierwsze otrzymane trafienie w każdej walce jest zredukowane o 20%."),
     [("aps", -.05), ("dodge", -.03)], ("#6f757e", "#3c4047", "#a0a6ae"), 0,
     "Zbroja obrońców bramy, która przez trzy dni wytrzymała oblężenie całej armii."),
    ("H19", "heavy", "Tytanowej Kolumny", ["Hełm Tytanowej Kolumny", "Napierśnik Tytanowej Kolumny",
                                           "Rękawice Tytanowej Kolumny", "Nogawice Tytanowej Kolumny",
                                           "Buty Tytanowej Kolumny"], [("MET06", 1.0)], "MET03",
     [("hpPct", .028)], [("armorPct", .028)], ("tytanowa_sila", "Tytanowa siła", "Mocny cios zadaje +8% obrażeń."),
     [("aps", -.045)], ("#9aa8b8", "#5f6c7a", "#dfe7ef"), 0,
     "Kolumny w świątyni tytanów stoją od tysiąca lat. Ta zbroja została wykuta, by stać równie długo."),
    ("H20", "heavy", "Obsydianowej Ściany", ["Hełm Obsydianowej Ściany", "Napierśnik Obsydianowej Ściany",
                                             "Rękawice Obsydianowej Ściany", "Nogawice Obsydianowej Ściany",
                                             "Buty Obsydianowej Ściany"], [("STONE05", .6), ("MET03", .4)], "STONE06",
     [("resPhys", .033)], [("resFire", .029)], ("czarna_skala", "Czarna skała", "Obrona zmniejsza obrażenia krytyczne przeciwnika o 35% w tej rundzie."),
     [("dodge", -.03)], ("#2d2a33", "#5a5f68", "#ff6a3d"), 0,
     "Zbroja wyszlifowana z zastygłej lawy wulkanu, u stóp którego stała ostatnia twierdza południa."),
    ("H21", "heavy", "Kolosa Smoczej Kości", ["Hełm Kolosa Smoczej Kości", "Napierśnik Kolosa Smoczej Kości",
                                              "Rękawice Kolosa Smoczej Kości", "Nogawice Kolosa Smoczej Kości",
                                              "Buty Kolosa Smoczej Kości"], [("BONE06", .6), ("MET03", .4)], "BONE10",
     [("resFire", .05)], [("hpPct", .05)], ("koscianny_kolos", "Kościany kolos", "Po zejściu poniżej 30% HP otrzymuje jednorazowo tarczę równą 8% maksymalnego HP."),
     [("aps", -.05)], ("#e9d6b0", "#6a7078", "#b8402c"), 0,
     "Z kości smoka, którego nikt nie pokonał - zdechł ze starości, a łowcy zabrali tylko jego szkielet."),
    ("H22", "heavy", "Niebiańskiej Aegis", ["Hełm Niebiańskiej Aegis", "Napierśnik Niebiańskiej Aegis",
                                            "Rękawice Niebiańskiej Aegis", "Nogawice Niebiańskiej Aegis",
                                            "Buty Niebiańskiej Aegis"], [("MET12", .5), ("GEM18", .5)], "ALC07",
     [("resMagic", .04)], [("armorPct", .03), ("hpPct", .03)], ("aegis", "Aegis", "Raz na pojedynek osłabia o 20% pierwsze mocne trafienie (co najmniej 10% maksymalnego HP)."),
     [("atk", -.02)], ("#e9e8f6", "#8fb4ff", "#e9d8ff"), 0,
     "Legenda mówi, że tę zbroję zrzucono z nieba jednemu wybrańcowi. Każdy kolejny właściciel musiał na nią zasłużyć."),
    ("H23", "heavy", "Kuźni Krasnoludów", ["Hełm Kuźni Krasnoludów", "Napierśnik Kuźni Krasnoludów",
                                           "Rękawice Kuźni Krasnoludów", "Nogawice Kuźni Krasnoludów",
                                           "Buty Kuźni Krasnoludów"], [("MET03", .6), ("STONE07", .4)], "MET02",
     [("blockRed", .05)], [("armorPct", .04)], ("mistrzowskie_nitowanie", "Mistrzowskie nitowanie", "Tarcza blokuje dodatkowe 10% obrażeń."),
     [("dodge", -.03)], ("#7b8794", "#b4553f", "#e2b13c"), 0,
     "Krasnoludy nitują każdą płytę sto razy i liczą uderzenia na głos - jedna pomyłka i zaczynają od nowa."),
    ("H24", "heavy", "Pancerza Otchłani", ["Hełm Otchłani", "Napierśnik Otchłani", "Rękawice Otchłani", "Nogawice Otchłani",
                                           "Buty Otchłani"], [("MET03", .6), ("GEM07", .4)], "ALC06",
     [("lifesteal", .024)], [("critDmg", .033)], ("zar_otchlani", "Żar Otchłani", "Po krytyku odzyskuje 3,5% maksymalnego HP, maksymalnie raz na rundę."),
     [("hpPct", -.03)], ("#2a1f3d", "#5a5f68", "#c0392b"), 0,
     "Zbroja wykuta w świetle, którego nie ma. Jej poprzedni właściciele zawsze wracali z Otchłani - nigdy tacy sami."),
]

# opisy części: wspólny motyw zestawu + własne zdanie każdej części (rozdz. 29.2)
PIECE_LORE = {
    "light": {"helm": "Osłania głowę, a nie ogranicza pola widzenia ani słuchu.",
              "chest": "Pierś okrywa warstwa, która ugina się przy każdym skręcie ciała.",
              "gloves": "Cienkie palce pozwalają czuć cięciwę i rękojeść.",
              "legs": "Skrojone tak, by nie szeleściły przy skradaniu.",
              "boots": "Miękka podeszwa tłumi krok na kamieniu i w poszyciu."},
    "medium": {"helm": "Hełm dobrze leży i nie dzwoni przy uderzeniu.",
               "chest": "Napierśnik łączy płyty i ogniwa tak, by chronić bez krępowania.",
               "gloves": "Wzmocnione knykcie przyjmują cios, a palce zostają zwinne.",
               "legs": "Nogawice z nakładkami na kolana wytrzymują długi marsz.",
               "boots": "Okute buty pewnie trzymają się błotnistej ziemi."},
    "heavy": {"helm": "Ciężki hełm z wąską szczeliną - przyjmie cios, który powaliłby konia.",
              "chest": "Napierśnik grubości dłoni, który niewiele przepuści.",
              "gloves": "Płytowe rękawice, w których dłoń zamienia się w taran.",
              "legs": "Płyty na udach i goleniach zachodzą na siebie jak łuski.",
              "boots": "Sabatony tak ciężkie, że każdy krok brzmi jak wyrok."},
}

# ------------------------------------------------------------------------------------------------
#  BROŃ (rozdz. 6.2): (id, nazwa, klasa, cechy indywidualne, opis)
# ------------------------------------------------------------------------------------------------
WEAPONS = [
    # Beta 1.17 (specyfikacja rebalansu, rozdz. 3.2): nowe cechy 36 aktywnych broni (archiwalne bez zmian);
    # Beta 1.18: wartości aktywnych po kalibracji symulacjami (druga iteracja, raport Bety 1.18)
    ("W01", "Miecz Strażnika", "miecz", [("armorPct", .048)], "Służbowy miecz straży miejskiej - nieefektowny, ale niezawodny."),
    ("W02", "Miecz Wędrowca", "miecz", [("dodge", .01)], "Lekki miecz podróżnych, wyważony do szybkich uników."),
    ("W03", "Miecz Srebrnej Przysięgi", "miecz", [("resMagic", .02)], "Miecz paladynów, na którego klindze wyryto słowa przysięgi."),
    ("W04", "Miecz Żelaznego Słońca", "miecz", [("atk", .022)], "Wykuty w dniu zaćmienia, gdy kuźnia była jedynym światłem."),
    ("W05", "Miecz Królewskiego Gwardzisty", "miecz", [("hpPct", .02)], "Miecz gwardii, która nigdy nie opuściła swojego króla."),
    ("W06", "Miecz Złamanej Korony", "miecz", [("crit", .032), ("hpPct", -.006)], "Ostrze buntownika, który zdjął koronę z głowy tyrana."),
    ("W07", "Ostrze Dwóch Świtów", "miecz_dlugi", [("dmgHeavy", .08)], "Długi miecz, który według legendy widział dwa wschody słońca jednego dnia."),
    ("W08", "Wielki Miecz Tytanów", "wielki_miecz", [("atk", .033), ("aps", -.011)], "Miecz tak ciężki, że zwykli ludzie noszą go we dwóch."),
    ("W09", "Ostrze Lodowego Tronu", "miecz_dlugi", [("dmgIce", .019)], "Klinga z sali tronowej wiecznej zimy - szroni powietrze przy cięciu."),
    ("W10", "Rozcinacz Burz", "wielki_miecz", [("dmgLight", .019)], "Mówi się, że jego właściciel rozciął nim chmurę burzową na pół."),
    ("W11", "Miecz Popiołów", "miecz_dlugi", [("dmgFire", .03)], "Miecz wyciągnięty z popiołów spalonego miasta, wciąż ciepły."),
    ("W12", "Ostatni Argument", "wielki_miecz", [("dmgHeavy", .06), ("crit", -.02)], "Gdy kończą się słowa, zaczyna mówić ten miecz."),
    ("W13", "Sztylet Kieszonkowy", "sztylet", [("crit", .02)], "Mały sztylet, który mieści się w rękawie - i w sercu przeciwnika."),
    ("W14", "Sztylet Cichego Kroku", "sztylet", [("dodge", .018)], "Sztylet zwiadowców, którzy wracali, zanim ktoś zauważył ich wyjście."),
    ("W15", "Żądło Skorpiona", "sztylet", [("dmgPoison", .019)], "Zakrzywione ostrze z rowkiem na truciznę."),
    ("W16", "Sztylet Krwawego Księżyca", "sztylet", [("lifesteal", .017)], "Sztylet, który czerwienieje w noc krwawego księżyca."),
    ("W17", "Ostrze Złodzieja Cieni", "sztylet", [("aps", .03), ("atk", -.01)], "Lekkie ostrze mistrza złodziei - szybsze niż myśl strażnika."),
    ("W18", "Dwa Zęby Gryfa", "sztylet", [("fastCrit", .03)], "Para identycznych sztyletów z zakrzywionymi ostrzami jak pazury gryfa."),
    ("W19", "Buzdygan Żelaznej Pięści", "buzdygan", [("vsHeavy", .04)], "Buzdygan stworzony do gniecenia płyt pancerza."),
    ("W20", "Buzdygan Młynarza", "buzdygan", [("dmgHeavy", .03)], "Ciężki jak kamień młyński i równie bezlitosny."),
    ("W21", "Gwóźdź Olbrzyma", "buzdygan", [("atk", .03), ("aps", -.02)], "Ogromny okuty pal z kolcami, zgubiony przez olbrzyma."),
    ("W22", "Buzdygan Srebrnego Sędziego", "buzdygan", [("resMagic", .04)], "Buzdygan sędziów, którzy wydawali wyroki na czarnoksiężników."),
    ("W23", "Kruszarka Kości", "buzdygan", [("armorPen", .03)], "Nazwa nie jest przenośnią."),
    ("W24", "Buzdygan Trzech Dzwonów", "buzdygan", [("shieldBlock", .02)], "Głowica z trzema dzwonami, których dźwięk dodaje odwagi obrońcom."),
    ("W25", "Katana Wschodniego Wiatru", "katana", [("aps", .027)], "Katana szybka jak wiatr, który przynosi wiosnę."),
    ("W26", "Katana Czerwonego Liścia", "katana", [("critDmg", .03)], "Na klindze wygrawerowano spadający klonowy liść."),
    ("W27", "Katana Pękniętego Nieba", "katana", [("crit", .029)], "Hartowana w czasie burzy, gdy niebo zdawało się pękać."),
    ("W28", "Katana Smoczego Oddechu", "katana", [("dmgFire", .019)], "Klinga, w której stal miesza się z łuską czerwonego smoka."),
    ("W29", "Katana Bezszelestna", "katana", [("dodge", .02)], "Wyciągana z pochwy bez najmniejszego dźwięku."),
    ("W30", "Katana Siedmiu Cięć", "katana", [("fastDmg", .05)], "Mistrz, który ją nosił, zadawał siedem cięć jednym ruchem."),
    ("W31", "Włócznia Straży Granicznej", "wlocznia", [("firstAtk", .048)], "Włócznia strażników przełęczy - pierwszy cios zawsze należy do nich."),
    ("W32", "Włócznia Białego Jelenia", "wlocznia", [("dodge", .02)], "Drzewce z poroża białego jelenia, którego nikt nie upolował."),
    ("W33", "Włócznia Gromu", "wlocznia", [("dmgLight", .019)], "Grot przyciąga pioruny - nosi się ją z dala od wież."),
    ("W34", "Włócznia Smoczego Serca", "wlocznia", [("dmgFire", .03)], "Grot podobno przebił serce smoka i zatrzymał jego żar."),
    ("W35", "Włócznia Trzech Królestw", "wlocznia", [("hpPct", .02)], "Wspólny dar trzech władców na znak przymierza."),
    ("W36", "Włócznia Przebicia", "wlocznia", [("armorPen", .028)], "Wąski grot szuka szczelin w każdej zbroi."),
    ("W37", "Młot Kowalskiej Przysięgi", "mlot", [("armorPct", .033)], "Młot, na którym kowale składają przysięgę cechu."),
    ("W38", "Młot Górskiego Króla", "mlot", [("dmgHeavy", .05)], "Młot krasnoludzkiego króla, który rozbijał nim skały w tunelach."),
    ("W39", "Młot Burzowego Szczytu", "mlot", [("dmgLight", .04)], "Wykuty na szczycie góry w czasie burzy - każdy cios brzmi jak grzmot."),
    ("W40", "Młot Łamacza", "mlot", [("armorPen", .06), ("aps", -.03)], "Młot oblężniczy łamaczy bram, przerobiony do ręcznej walki."),
    ("W41", "Młot Runicznej Kuźni", "mlot", [("resMagic", .03)], "Runy na obuchu gaszą zaklęcia rzucane w stronę właściciela."),
    ("W42", "Młot Ostatniego Giganta", "mlot", [("hpPct", .039), ("aps", -.02)], "Młot ostatniego giganta z gór - ten, kto go uniesie, zyskuje jego wytrwałość."),
    ("W43", "Topór Drwala", "topor", [("atk", .019)], "Topór, którym ścięto pierwszy dąb pod budowę stolicy."),
    ("W44", "Topór Zimowego Wilka", "topor", [("dmgIce", .019)], "Rękojeść owinięta wilczym futrem, ostrze zawsze oszronione."),
    ("W45", "Topór Czerwonej Kuźni", "topor", [("dmgFire", .03)], "Wykuty w kuźni, której ogień nigdy nie wygasł."),
    ("W46", "Topór Myśliwego", "topor", [("crit", .02)], "Lekki topór, którym myśliwi kończą polowanie jednym celnym ciosem."),
    ("W47", "Topór Dębowego Króla", "topor", [("hpPct", .019)], "Toporzysko z serca dębu, przy którym koronowano królów lasu."),
    ("W48", "Topór Rozdarcia", "topor", [("atk", .04), ("resPhys", -.01)], "Ząbkowane ostrze, które tnie, rozdziera i nie zna litości."),
    ("W49", "Topór Dwugłowy", "topor_bojowy", [("dmgHeavy", .05)], "Dwa ostrza - jedno dla wroga, drugie dla jego tarczy."),
    ("W50", "Topór Tytanowego Żniwiarza", "topor_bojowy", [("atk", .019)], "Ostrze z tytanu, które ścina wrogów jak zboże."),
    ("W51", "Topór Smoczej Paszczy", "topor_bojowy", [("dmgFire", .019)], "Ostrze wykute na kształt otwartej smoczej paszczy."),
    ("W52", "Topór Krwawego Oblężenia", "topor_bojowy", [("lifesteal", .028)], "Topór, który przetrwał najkrwawsze oblężenie w kronikach."),
    ("W53", "Topór Lodowego Rozłamu", "topor_bojowy", [("dmgIce", .04)], "Uderzenie tym toporem rozłupało podobno lodowiec."),
    ("W54", "Topór Króla Wichrów", "topor_bojowy", [("aps", .03), ("atk", -.02)], "Zaskakująco lekki topór, który tnie powietrze ze świstem."),
    ("W55", "Halabarda Królewskiej Straży", "halabarda", [("armorPct", .064)], "Paradna, ale prawdziwie groźna broń straży pałacowej."),
    ("W56", "Halabarda Czarnego Sztandaru", "halabarda", [("atk", .03)], "Halabarda najemnej kompanii, która walczyła pod czarnym sztandarem."),
    ("W57", "Halabarda Srebrnego Brzasku", "halabarda", [("resMagic", .02)], "Ostrze ze srebra, które o świcie świeci jak latarnia."),
    ("W58", "Halabarda Burzowego Gniazda", "halabarda", [("dmgLight", .019)], "Broń strażników gniazda gryfów na szczycie burz."),
    ("W59", "Halabarda Łowcy Smoków", "halabarda", [("vsHeavy", .05)], "Hak halabardy był stworzony, by ściągać smoki z nieba."),
    ("W60", "Halabarda Kościanego Kolosa", "halabarda", [("hpPct", .04), ("aps", -.02)], "Drzewce z kości kolosa, ciężkie jak sam kolos."),
    ("W61", "Łuk Leśnego Łowcy", "luk_krotki", [("dmgRanged", .034)], "Krótki łuk łowców z puszczy - celny wśród gęstych gałęzi."),
    ("W62", "Łuk Srebrnej Strzały", "luk_refleks", [("crit", .04)], "Łuk zwycięzcy turnieju, który trafił srebrną strzałą w środek tarczy."),
    ("W63", "Łuk Długiego Zmierzchu", "luk_dlugi", [("dmgRanged", .032), ("aps", -.011)], "Długi łuk, z którego strzela się najlepiej o zmierzchu."),
    ("W64", "Łuk Wichrowego Sokoła", "luk_krotki", [("aps", .03)], "Lekki łuk, którego strzały lecą szybko jak sokół."),
    ("W65", "Łuk Smoczego Pióra", "luk_refleks", [("dmgFire", .019)], "Ramiona łuku wzmocniono smoczą łuską - strzały rozżarzają się w locie."),
    ("W66", "Łuk Księżycowy", "luk_dlugi", [("crit", .04)], "Łuk strzelczyń z wieży nad jeziorem - trafia nawet w ciemności."),
    ("W67", "Kusza Strażnicza", "kusza", [("atk", .028)], "Ciężka kusza z murów miejskich, prosta i skuteczna."),
    ("W68", "Kusza Oblężnicza", "kusza", [("atk", .07), ("aps", -.05)], "Kusza tak mocna, że jej bełt przebija drewniany mur."),
    ("W69", "Kusza Powtarzalna", "kusza_powt", [("aps", .045), ("atk", -.012)], "Mechanizm z magazynkiem na dziesięć bełtów - słaba, ale nieustanna."),
    ("W70", "Kusza Łowcy Bestii", "kusza", [("vsHeavy", .05)], "Kusza z hakami na bełtach, stworzona do polowań na pancerne bestie."),
    ("W71", "Kusza Mroźnego Bełtu", "kusza", [("dmgIce", .04)], "Bełty z grotami z kryształu mrozu zamrażają ranę."),
    ("W72", "Kusza Smoczego Pogromcy", "kusza", [("dmgFire", .05), ("aps", -.02)], "Ta kusza ma na kolbie siedem nacięć - jedno za każdego smoka."),
]

# ------------------------------------------------------------------------------------------------
#  LEWA RĘKA (rozdz. 6.3): (id, nazwa, rodzaj, szansa bloku, skuteczność bloku, pancerz Q1, cechy, opis)
# ------------------------------------------------------------------------------------------------
OFFHANDS = [
    ("OH01", "Drewniana Tarcza Strażnika", "shield", .04, .35, 4.0, [], "Prosta tarcza z desek okutych żelazem. Każdy strażnik zaczyna od niej."),
    ("OH02", "Okrągła Tarcza Żelazna", "shield", .06, .40, 6.0, [], "Okrągła tarcza z umbem, która odbija ciosy na boki."),
    ("OH03", "Tarcza Miedzianego Bastionu", "shield", .07, .42, 7.0, [], "Tarcza obrońców miedzianego bastionu - zielona od patyny, twarda jak mur."),
    ("OH04", "Pawęż Najemnika", "shield", .08, .45, 9.0, [("aps", -.01)], "Wysoka tarcza najemników, za którą chowa się cały człowiek."),
    ("OH05", "Tarcza Srebrnego Strażnika", "shield", .08, .40, 7.0, [("resMagic", .02)], "Srebrne okucia odbijają nie tylko miecze, ale i klątwy."),
    ("OH06", "Tarcza Runiczna", "shield", .09, .40, 7.0, [("resElem", .02)], "Tarcza z kręgiem run, które gaszą ogień, lód i błyskawice."),
    ("OH07", "Tarcza Smoczej Łuski", "shield", .10, .40, 8.0, [("resFire", .035)], "Tarcza pokryta smoczą łuską - płomień spływa po niej jak woda."),
    ("OH08", "Aegis Niebiańska", "shield", .12, .50, 9.0, [("resMagic", .03)], "Tarcza, która według legendy spadła z nieba razem z gwiazdą."),
    ("OH09", "Kula Wędrownego Maga", "catalyst", 0, 0, 0, [("dmgMagic", .024)], "Szklana kula, w której wędrowny mag nosił swoją moc."),
    ("OH10", "Księga Lodowych Znaków", "catalyst", 0, 0, 0, [("dmgIce", .024), ("aps", -.0075)], "Księga, której strony są zimne jak lód i pokryte szronem."),
    ("OH11", "Talizman Ognistego Rdzenia", "catalyst", 0, 0, 0, [("dmgFire", .024)], "Talizman z rdzeniem ognia, który pulsuje jak serce."),
    ("OH12", "Kamień Burzowy", "catalyst", 0, 0, 0, [("dmgLight", .024)], "Kamień, nad którym zawsze unosi się drobna iskra."),
    ("OH13", "Relikwiarz Cienia", "catalyst", 0, 0, 0, [("crit", .02), ("hpPct", -.02)], "Mroczny relikwiarz, który wskazuje słabe punkty wroga - za cenę."),
    ("OH14", "Różdżkowy Fokuser Runiczny", "catalyst", 0, 0, 0, [("resMagic", .03)], "Pręt z kryształem runicznym, który skupia i rozprasza magię."),
    ("OH15", "Kryształ Truciciela", "catalyst", 0, 0, 0, [("dmgPoison", .03)], "Zielony kryształ, z którego skapuje jad."),
    ("OH16", "Oko Smoka", "catalyst", 0, 0, 0, [("dmgElem", .04), ("resPhys", -.02)], "Kamień ze smoczą źrenicą - widzi za właściciela, ale osłabia jego czujność."),
]

# ------------------------------------------------------------------------------------------------
#  BIŻUTERIA (rozdz. 7): (id, nazwa, rodzaj neck/ring, cechy, kolor kamienia, opis)
# ------------------------------------------------------------------------------------------------
JEWELRY = [
    # Beta 1.17 (specyfikacja rebalansu, rozdz. 6): nowe cechy wszystkich 24 elementów biżuterii;
    # Beta 1.18: wartości po kalibracji symulacjami (druga iteracja)
    ("J01", "Naszyjnik Żelaznej Woli", "neck", [("hpPct", .033), ("dodge", -.005)], "#8b9099", "Prosty łańcuch z żelaznym ogniwem - przypomina, by nigdy się nie poddawać."),
    ("J02", "Amulet Srebrnego Księżyca", "neck", [("crit", .023), ("resMagic", .03)], "#c9d6f2", "Srebrny sierp, który chłodzi myśli i wyostrza spojrzenie."),
    ("J03", "Naszyjnik Smoczego Serca", "neck", [("dmgFire", .017), ("hpPct", .014)], "#d7263d", "Rubin w kształcie serca, ciepły jak żywy."),
    ("J04", "Talizman Wichru", "neck", [("aps", .023), ("armorPct", -.011)], "#7fc4e8", "Talizman z piórem gryfa, który niesie ręce szybciej."),
    ("J05", "Medalion Strażnika", "neck", [("armorPct", .055)], "#b9c2cd", "Medalion z herbem straży - dawny znak, że nosiciel stoi na posterunku."),
    ("J06", "Amulet Cienia", "neck", [("dodge", .035), ("hpPct", -.011)], "#4b4466", "Amulet, który rozmywa sylwetkę - i trochę odbiera sił."),
    ("J07", "Naszyjnik Zielonego Życia", "neck", [("lifesteal", .013), ("resPoison", .032)], "#1fa865", "Szmaragd oplecony żywym pędem, który nigdy nie więdnie."),
    ("J08", "Zawieszka Mroźnej Korony", "neck", [("dmgIce", .019), ("resIce", .011)], "#a6e8ff", "Zawieszka z odłamkiem korony wiecznej zimy."),
    ("J09", "Gwiezdny Medalion", "neck", [("resMagicAll", .04)], "#e9d8ff", "Medalion z okruchem gwiazdy, który rozprasza każdą magię."),
    ("J10", "Oko Burzy", "neck", [("dmgLight", .016), ("crit", .0045)], "#7f7bff", "Kryształ burzy w srebrnej oprawie - widzi, gdzie uderzy piorun."),
    ("J11", "Naszyjnik Krwawego Przymierza", "neck", [("lifesteal", .024), ("hpPct", -.013)], "#7b1e2b", "Przymierze zawarte krwią - daje siłę, ale też jej żąda."),
    ("J12", "Serce Pradawnego Drzewa", "neck", [("hpPct", .035), ("postRegen", .013)], "#7a9a52", "Kawałek serca drzewa starszego niż góry, wciąż powoli bijący."),
    ("J13", "Pierścień Siły", "ring", [("atk", .019)], "#c0392b", "Ciężki pierścień, który zaciska się na palcu przy każdym ciosie."),
    ("J14", "Pierścień Precyzji", "ring", [("crit", .024)], "#2f6fd6", "Szafir szlifowany tak dokładnie, że widać w nim cel."),
    ("J15", "Pierścień Szybkości", "ring", [("aps", .023)], "#7fc4e8", "Lekki pierścień, który wiruje na palcu przy ruchu."),
    ("J16", "Pierścień Twardości", "ring", [("armorPct", .056)], "#6f757e", "Pierścień z żelaza meteorytowego, twardszy niż palec, który go nosi."),
    ("J17", "Pierścień Żywotności", "ring", [("hpPct", .028)], "#5fe08a", "Pierścień z esencją życia, który rozgrzewa dłoń."),
    ("J18", "Pierścień Uniku", "ring", [("dodge", .022)], "#cfd6df", "Gładki pierścień, który podobno sam wyskakuje spod ciosu."),
    ("J19", "Pierścień Ognia", "ring", [("dmgFire", .019), ("resIce", -.027)], "#ff6a3d", "Kryształ żaru w oprawie - parzy w mroźne dni."),
    ("J20", "Pierścień Lodu", "ring", [("dmgIce", .019), ("resFire", -.027)], "#a6e8ff", "Kryształ mrozu, który topnieje tylko w smoczym ogniu."),
    ("J21", "Pierścień Trucizny", "ring", [("dmgPoison", .022), ("hpPct", -.016)], "#3fae4a", "Pierścień z ukrytą komorą - i własnym jadem."),
    ("J22", "Pierścień Burzy", "ring", [("dmgLight", .026)], "#a28bff", "Pierścień, który iskrzy przy każdym dotknięciu metalu."),
    ("J23", "Pierścień Strażnika", "ring", [("block", .024)], "#b9c2cd", "Sygnet straży z wygrawerowaną tarczą."),
    ("J24", "Pierścień Złodzieja Dusz", "ring", [("lifesteal", .012), ("crit", .012), ("armorPct", -.01)], "#2a1f3d", "Onyks, w którym mieszkają cienie dawnych właścicieli."),
]

# ------------------------------------------------------------------------------------------------
#  PRZEDMIOTY SPECJALNE (rozdz. 10.5, 13, 14)
# ------------------------------------------------------------------------------------------------
SPECIALS = [
    ("ESSENCE", "Magiczna Esencja", "Fiolka zaklętej mgły. Zaklinacz zużywa ją do losowania zaklęć, wyciągania ich do zwojów i nakładania zwojów."),
    ("SCROLL", "Magiczny Zwój", "Zwój przechowujący dokładnie jedno zaklęcie, gotowe do nałożenia na inny przedmiot."),
    ("EGG", "Jajko peta", "Ciepłe jajko, które wykluje się, gdy wykonasz zapisany na nim cel treningowy. Gatunek poznasz dopiero przy wykluciu."),
    ("CHEST", "Skrzynia", "Okuta skrzynia kupiona za kryształy z regularnych treningów. Zawsze kryje surowce swojej jakości, a czasem także przedmiot wyposażenia."),
]

# ------------------------------------------------------------------------------------------------
#  PETY (rozdz. 13.6) - 9 gatunków: (id, nazwa, specjalizacja, opis fantasy). Premie w fitrpg_rpg_balans.PET_BONUS.
# ------------------------------------------------------------------------------------------------
PETS = [
    ("P01", "Kot", "unik i krytyk", "Cichy łowca, który znika w cieniu, zanim przeciwnik zdąży mrugnąć. Uczy swojego wojownika czekać na właściwą chwilę."),
    ("P02", "Pies", "obrona i równowaga", "Wierny strażnik, który nie odstąpi na krok. Jego czujność sprawia, że żaden cios nie spada niespodziewanie."),
    ("P03", "Koń", "mobilność", "Rącze zwierzę z dalekich stepów. Kto biega u jego boku, sam staje się szybszy i trudniejszy do trafienia."),
    ("P04", "Małpa", "tempo i zręczność", "Psotny akrobata z dżungli południa. Pokazuje, jak uderzać szybko i odskakiwać, zanim padnie odpowiedź."),
    ("P05", "Goryl", "siła", "Władca górskich lasów o pięściach jak głazy. Daje ogromną siłę, choć nie lubi uników."),
    ("P06", "Niedźwiedź", "wytrzymałość", "Potężny opiekun leśnych ostępów. Przy nim wojownik wytrzymuje więcej, a tarcza trzyma pewniej."),
    ("P07", "Troll", "ciężka obrona", "Kamiennoskóry stwór spod mostów północy. Twardy jak skała i równie niespieszny."),
    ("P08", "Gryf", "atak precyzyjny", "Pół orzeł, pół lew. Z wysoka wypatruje słabego punktu i spada na niego jak błyskawica."),
    ("P09", "Smok", "wszechstronność", "Młody smok z wygasłego wulkanu. Wszystkiego po trochu: siła, żywotność, ogień - ale w żadnej dziedzinie nie jest najlepszy."),
]

# ------------------------------------------------------------------------------------------------
#  v3.0 Beta 1.6 - AKTYWNY KATALOG I ARCHIWUM (rebalans po audycie kodu, rozdz. 2)
#  Żaden stary identyfikator nie znika: archiwalne surowce i wyposażenie zostają w definicjach (dziennik, stare
#  partie i egzemplarze nadal się wczytują), można je nosić, sprzedać, ulepszać i zaklinać - ale nie wypadają z łupu,
#  skrzyń ani u handlarza i nie zwiększają wag losowania surowców.
# ------------------------------------------------------------------------------------------------
ACTIVE_MATERIAL_IDS = [
    "MET01", "MET02", "MET03", "MET04", "MET05", "MET06",            # metale (6)
    "GEM03", "GEM04", "GEM05", "GEM06", "GEM13",                     # kamienie i kryształy (5)
    "BIO01", "BIO02", "BIO03", "BIO11", "BIO15",                     # skóry, łuski, pióra (5)
    "BONE01", "BONE06",                                              # kości (2)
    "TEX01", "TEX03", "TEX09",                                       # tkaniny i nici (3)
    "WOOD02", "WOOD04", "WOOD06",                                    # drewno (3)
    "STONE02", "STONE05",                                            # kamień / budulec (2)
    "ALC01", "ALC02", "ALC03", "ALC05", "ALC07", "ALC13",            # alchemia (6)
]
# Każdy wyłączony surowiec -> jeden aktywny odpowiednik (archiwalny zapas może go zastąpić w recepturze; partia
# zachowuje swój identyfikator, pochodzenie i wartość sprzedaży - bez automatycznej zamiany 1:1).
MATERIAL_ALIASES = {
    # metale: szlachetne i rzadkie stopy -> Tytan
    "MET07": "MET06", "MET08": "MET06", "MET09": "MET06", "MET10": "MET06", "MET11": "MET06", "MET12": "MET06",
    # kamienie: magiczne / jasne -> Kryształ Runiczny; ciemne i przejrzyste -> Diament; ogniste i krwiste -> Rubin
    "GEM01": "GEM13", "GEM02": "GEM13", "GEM08": "GEM13", "GEM10": "GEM13", "GEM14": "GEM13", "GEM15": "GEM13",
    "GEM16": "GEM13", "GEM18": "GEM13",
    "GEM07": "GEM06", "GEM09": "GEM06",
    "GEM11": "GEM03", "GEM12": "GEM03", "GEM17": "GEM03",
    # skóry i części zwierząt: lekkie -> Skóra wilka, grube -> Skóra niedźwiedzia, smocze -> Smocza łuska,
    # pióra -> Pióro gryfa
    "BIO04": "BIO02", "BIO07": "BIO02", "BIO17": "BIO02",
    "BIO05": "BIO03", "BIO06": "BIO03", "BIO18": "BIO03", "BIO19": "BIO03",
    "BIO08": "BIO11", "BIO09": "BIO11", "BIO10": "BIO11", "BIO12": "BIO11", "BIO13": "BIO11", "BIO20": "BIO11",
    "BIO21": "BIO11",
    "BIO14": "BIO15", "BIO16": "BIO15",
    # kości: zwykłe -> Zwykła kość, smocze i pradawne -> Smocza kość
    "BONE02": "BONE01", "BONE03": "BONE01", "BONE04": "BONE01", "BONE05": "BONE01", "BONE09": "BONE01",
    "BONE07": "BONE06", "BONE08": "BONE06", "BONE10": "BONE06",
    # tkaniny: włókna roślinne -> Len, jedwabie -> Jedwab, nici i włókna magiczne -> Nić runiczna
    "TEX02": "TEX01", "TEX11": "TEX01",
    "TEX04": "TEX03", "TEX05": "TEX03",
    "TEX06": "TEX09", "TEX07": "TEX09", "TEX08": "TEX09", "TEX10": "TEX09", "TEX12": "TEX09",
    # drewno: zwykłe -> Drewno dębowe, twarde i sprężyste -> Drewno cisowe, magiczne -> Drewno pradawne
    "WOOD01": "WOOD02", "WOOD03": "WOOD02",
    "WOOD05": "WOOD04", "WOOD10": "WOOD04",
    "WOOD07": "WOOD06", "WOOD08": "WOOD06", "WOOD09": "WOOD06",
    # kamień: budulec -> Granit, wulkaniczne i ciężkie -> Obsydian
    "STONE01": "STONE02", "STONE03": "STONE02", "STONE04": "STONE02", "STONE07": "STONE02", "STONE10": "STONE02",
    "STONE06": "STONE05", "STONE08": "STONE05", "STONE09": "STONE05",
    # alchemia: ogień -> Pył żaru, lód -> Pył mrozu, błyskawica -> Pył burzy, życie -> Esencja życia,
    # pustka i czas -> Esencja gwiezdna, cień i dusza -> Pył pradawnej magii
    "ALC08": "ALC01", "ALC12": "ALC01", "ALC09": "ALC02", "ALC10": "ALC03", "ALC11": "ALC05",
    "ALC06": "ALC07", "ALC14": "ALC07", "ALC04": "ALC13", "ALC15": "ALC13",
}
# Aktywne wyposażenie: 12 zestawów (4 lekkie, 4 średnie, 4 ciężkie - każdy z innym kompromisem), 36 broni (wszystkie
# klasy, różne style: szybkie, zbalansowane, ciężkie, dystansowe, żywiołowe), 8 lewych rąk (4 tarcze, 4 katalizatory).
# Biżuteria (24), pety (9) i skarby (30) - bez redukcji.
ACTIVE_SETS = ["L01", "L02", "L03", "L05", "M09", "M10", "M12", "M16", "H17", "H19", "H20", "H24"]
ACTIVE_WEAPONS = [
    "W01", "W04", "W06",                  # miecz: obrona / atak / krytyk kosztem HP
    "W07", "W09",                         # miecz długi: ciężki cios / lód
    "W08", "W10",                         # wielki miecz: tytan / burza
    "W14", "W15", "W16",                  # sztylet: unik / trucizna / kradzież życia
    "W19", "W22", "W23",                  # buzdygan: na ciężkich / odporność na magię / przebicie
    "W25", "W27", "W28",                  # katana: szybkość / krytyk / ogień
    "W31", "W33", "W36",                  # włócznia: pierwszy atak / błyskawica / przebicie
    "W37", "W38", "W42",                  # młot: pancerz / ciężki cios / HP
    "W43", "W44", "W47",                  # topór: atak / lód / HP
    "W50", "W51", "W52",                  # topór bojowy: atak / ogień / kradzież życia
    "W55", "W58",                         # halabarda: pancerz / błyskawica
    "W61", "W62", "W63", "W65",           # łuki: krótki / refleksyjny / długi / ogień
    "W67", "W69",                         # kusze: ciężka / powtarzalna
]
ACTIVE_OFFHANDS = ["OH01", "OH02", "OH05", "OH07", "OH09", "OH10", "OH11", "OH12"]
# Receptury aktywnych zestawów - tylko aktywne surowce: (materiały główne [(id, udział)], pomocniczy)
SET_RECIPES = {
    "L01": ([("BIO01", .6), ("TEX01", .4)], "BONE01"),        # Wędrowiec: skóra królika i len
    "L02": ([("BIO02", .6), ("TEX01", .4)], "BIO15"),         # Leśny Łowca: skóra wilka, len, pióro gryfa
    "L03": ([("TEX03", .5), ("STONE05", .5)], "TEX09"),       # Cień: jedwab i obsydian
    "L05": ([("BIO02", .5), ("GEM03", .5)], "ALC01"),         # Płomienny Lis: skóra i rubin, pył żaru
    "M09": ([("MET02", .7), ("BIO03", .3)], "TEX01"),         # Żelazny Strażnik: żelazo i skóra niedźwiedzia
    "M10": ([("MET03", .6), ("BIO03", .4)], "BONE01"),        # Najemnik: stal i skóra niedźwiedzia
    "M12": ([("MET02", .6), ("GEM13", .4)], "ALC13"),         # Runiczny Kowal: żelazo i kryształ runiczny
    "M16": ([("GEM05", .5), ("WOOD06", .5)], "ALC05"),        # Szmaragdowy Druid: szmaragd i drewno pradawne
    "H17": ([("MET01", .7), ("BIO03", .3)], "STONE02"),       # Miedziany Bastion: miedź i skóra niedźwiedzia
    "H19": ([("MET06", .8), ("STONE05", .2)], "MET03"),       # Tytanowa Kolumna: tytan i obsydian
    "H20": ([("STONE05", .6), ("MET03", .4)], "STONE02"),     # Obsydianowa Ściana: obsydian i stal
    "H24": ([("MET03", .6), ("BIO11", .4)], "BONE06"),        # Pancerz Otchłani: stal, smocza łuska, smocza kość
}
