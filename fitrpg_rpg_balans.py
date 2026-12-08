# -*- coding: utf-8 -*-
"""
FitRPG v3.0 - BALANS WARSTWY RPG (jedyne miejsce ze stałymi).

Specyfikacja v3.0, rozdz. 26.5: wszystkie mnożniki, capy, szanse, ceny i koszty są tutaj. Logika (fitrpg_rpg_*.py)
i interfejsy (telefon, komputer) czytają je stąd - nie wpisują liczb na sztywno.

Jednostki (rozdz. 3.3): procenty przechowywane jako ułamki (5% = 0.05). Rodzaj statystyki (STAT_META) mówi, czy to
punkty procentowe ("pp", np. szansa krytyczna), mnożnik procentowy ("pct", np. +3% ataku), wartość płaska ("flat")
czy mnożnik krytyka ("mult"). Warstwa RPG NIE wpływa na XP, poziomy, rekordy, progres ani odznaki.
"""

BALANCE_VERSION = "3.0"   # zapisywana w każdej nowej nagrodzie (pole "bal"); sprawdzana przed pojedynkiem
# v3.0 Beta 1.18 (druga iteracja balansu po testach 1.17, decyzja użytkownika): wartości cech 36 broni, 24 elementów
# biżuterii, katalizatorów i premii 12 zestawów dopasowane symulacjami do ok. 50% wygranych (każda cecha najwyżej
# x0,45-1,6 wartości ze specyfikacji 1.17; cechy żywiołów niżej, bo omijają pancerz), efekty 5/5 do ok. +3..+8 pp,
# średnia zbroja HP +3%, Moc bojowa liczy żywioły jako silniejsze. Telefony z 1.17 nie zaczną walki z 1.18.
# v3.0 Beta 1.17 (Desktop\FitRPG_Beta_1.16_rekomendowany_rebalans_przedmiotow_dla_Claude.txt): wolniejsze skalowanie
# cech przedmiotów (S_GENERAL / S_CONDITIONAL), nowe cechy klas i 36 aktywnych broni, premie i efekty 12 aktywnych
# zestawów, wspólny blok tarczy 61,5%/58%, cechy biżuterii, Moc bojowa z szacunkiem efektów 5/5 i cech sytuacyjnych.
# Archiwalne definicje bez zmian. Telefony z 1.16 nie zaczną walki z 1.17. Ekonomia, łup, XP bez zmian.
# v3.0 Beta 1.16 (prośba użytkownika): bez osłabiania broni w pojedynku - zamiast tego zbroja rośnie razem z bronią.
# Usunięte: normalizacja trafień (limit 40% HP), mniejszy wkład drugiej broni przy Q5-Q6 i wszystkie tabele Q1-Q6
# tylko dla pojedynku. Zbroja (pancerz i HP) rośnie razem z bronią (ARMOR_GROWTH), redukcja pancerza zależy od jakości
# broni przeciwnika, a tarcza, broń dwuręczna i katalizator mają statystyki przedmiotu (te same w panelu i w walce).
# Klasy broni wyrównane w górę (WEAPON_CLASSES), archetypy zbroi skalibrowane (ARCHETYPES). Telefony z 1.15 nie zaczną
# walki z 1.16. Łup, ceny, koszty, XP i cała reszta gry bez zmian.
# v3.0 Beta 1.13 (specyfikacja naprawcza): dzienne limity surowców i nagród za dungeony, schematy kowala, walidacja
# zestawu i drzewka w pojedynku (protokół 3) - telefony z 1.12 nie zaczną walki z 1.13.
# v3.0 Beta 1.9: zmiana tylko wzorów pojedynku (16 rund, ograniczenie burstu Q5-Q6) - telefony z 1.6-1.8 nie zaczną
# walki z 1.9. Łup, ceny i koszty bez zmian.
# v3.0 Beta 1.10: tarcza w pojedynku (DUEL_SHIELD_BLOCK) - telefony z 1.9 nie zaczną walki z 1.10. Reszta bez zmian.
# v3.0 Beta 1.11: broń dwuręczna i katalizator w pojedynku (DUEL_2H_DMG, DUEL_CAT_DMG) - telefony z 1.10 nie zaczną
# walki z 1.11. Łup, ceny i koszty bez zmian.
# v3.0 Beta 1.12: dane do pojedynku mają znacznik nierzetelnego profilu (u) - telefony z 1.11 nie zaczną walki z 1.12.
# v3.0 Beta 1.6 (rebalans po audycie kodu, 03.12.2026): nowe losowania tylko dla NOWYCH nagród - zapisane nagrody,
# skrzynie i zakupy zostają bez zmian (dziennik ich nie przelicza).
REWARD_SYSTEM_VERSION = 3           # część klucza idempotencji i ziarna łupu (rozdz. 22.9); 2 = Beta 1.6, 3 = Beta 1.13
CATALOG_VERSION = 2                 # 2 = aktywny katalog (32 surowce, 12 zestawów, 36 broni, 8 lewych rąk) + archiwum
MERCHANT_VERSION = 2
SCHEMA_VERSION = 2                  # wersja struktury data["rpg"]; 2 = Beta 1.13 (dailyMatsFrom, schematy w nagrodach)

# ------------------------------------------------------------------------------------------------
#  JAKOŚCI I POZIOMY (rozdz. 3)
# ------------------------------------------------------------------------------------------------
QUALITIES = [1, 2, 3, 4, 5, 6]
LEVEL_MAX = 10
QUALITY_NAMES = {1: "Pospolity", 2: "Niepospolity", 3: "Rzadki", 4: "Epicki", 5: "Legendarny", 6: "Elitarny"}
QUALITY_SYMBOL = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI"}      # kolor nigdy nie jest jedynym oznaczeniem
QUALITY_COLOR = {1: "#9aa1ad", 2: "#4fc26b", 3: "#3d8bff", 4: "#a65cff", 5: "#f2c230", 6: "#ec3b48"}
Q_BASE = 1.70                       # Q(q) = 1.70^(q-1)
L_STEP = 0.045                      # L(level) = 1 + 0.045 x level
S_FACTOR = 0.25                     # S = 1 + 0.25 x (M - 1) - od Bety 1.17 tylko mnożnik broni dwuręcznej (S_TWO_HAND)
# Beta 1.17 (specyfikacja rebalansu wyposażenia z Pulpitu, rozdz. 2.2): natywne cechy przedmiotów rosną wolniej i mają
# limit - zwykłe cechy wg S_GENERAL = min(4,0; 1 + 0,15 x (M - 1)), cechy sytuacyjne (działające tylko przy danej akcji,
# rywalu albo pierwszej rundzie) wg S_CONDITIONAL = min(2,5; 1 + 0,10 x (M - 1)). Do Bety 1.16 wszystkie wg S (Q6
# poziom 10: x5,9). Zaklęcia, premie zestawów, wady i efekty 5/5 - bez skalowania (jak dotąd).
S_GEN_FACTOR, S_GEN_MAX = 0.15, 4.00
S_COND_FACTOR, S_COND_MAX = 0.10, 2.50
COND_STATS = ("dmgHeavy", "fastDmg", "fastCrit", "firstAtk", "vsHeavy", "armorPen", "accuracy", "dmgShield",
              "shieldBlock")

# ------------------------------------------------------------------------------------------------
#  STATYSTYKI (rozdz. 2.5, 3.5, 4)
# ------------------------------------------------------------------------------------------------
# klucz: (nazwa, rodzaj, grupa w panelu)
STAT_META = {
    "armor": ("Pancerz", "flat", "obrona"),
    "hp": ("Punkty życia", "flat", "obrona"),
    "atk": ("Atak", "pct", "atak"),
    "armorPct": ("Pancerz", "pct", "obrona"),
    "hpPct": ("Maksymalne HP", "pct", "obrona"),
    "aps": ("Szybkość ataku", "pct", "atak"),
    "crit": ("Szansa krytyczna", "pp", "atak"),
    "critDmg": ("Obrażenia krytyczne", "pct", "atak"),
    "dodge": ("Unik", "pp", "obrona"),
    "block": ("Szansa bloku", "pp", "obrona"),
    "blockRed": ("Skuteczność bloku", "pct", "obrona"),
    "resPhys": ("Odporność fizyczna", "pct", "odporność"),
    "resFire": ("Odporność na ogień", "pct", "odporność"),
    "resIce": ("Odporność na lód", "pct", "odporność"),
    "resPoison": ("Odporność na truciznę", "pct", "odporność"),
    "resLight": ("Odporność na błyskawice", "pct", "odporność"),
    "resMagic": ("Odporność na magię", "pct", "odporność"),
    "dmgFire": ("Obrażenia od ognia", "pct", "specjalne"),
    "dmgIce": ("Obrażenia od lodu", "pct", "specjalne"),
    "dmgPoison": ("Obrażenia od trucizny", "pct", "specjalne"),
    "dmgLight": ("Obrażenia od błyskawic", "pct", "specjalne"),
    "dmgMagic": ("Obrażenia magiczne", "pct", "specjalne"),
    "dmgElem": ("Obrażenia żywiołów", "pct", "specjalne"),
    "dmgRanged": ("Obrażenia dystansowe", "pct", "specjalne"),
    "dmgHeavy": ("Obrażenia mocnego ciosu", "pct", "specjalne"),
    "vsHeavy": ("Obrażenia przeciw ciężkiej zbroi", "pct", "specjalne"),
    "armorPen": ("Obrażenia przeciw pancerzowi", "pct", "specjalne"),
    "accuracy": ("Pewność ataku", "pct", "specjalne"),
    "lifesteal": ("Kradzież życia", "pct", "atak"),
    "regen": ("Regeneracja HP po rundzie", "pct", "specjalne"),
    "postRegen": ("Regeneracja po walce", "pct", "specjalne"),
    "cdr": ("Redukcja czasu odnowienia", "pct", "specjalne"),
    "dmgShield": ("Obrażenia przeciw tarczy i blokowi", "pct", "specjalne"),
    "fastCrit": ("Szansa krytyczna szybkiego ataku", "pp", "specjalne"),
    "fastDmg": ("Obrażenia szybkiego ataku", "pct", "specjalne"),
    "firstAtk": ("Atak w pierwszej rundzie", "pct", "specjalne"),
    "shieldBlock": ("Blok z założoną tarczą", "pp", "specjalne"),
    "power": ("Wzmocnienie obrażeń (katalizator)", "pct", "atak"),       # Beta 1.16
}
RES_KEYS = ["resPhys", "resFire", "resIce", "resPoison", "resLight", "resMagic"]
ELEM_RES = ["resFire", "resIce", "resPoison", "resLight"]               # „wszystkie żywioły”
# skróty w katalogu rozwijane na kilka statystyk
STAT_GROUPS = {"resElem": ELEM_RES, "resAll": RES_KEYS, "resMagicAll": ELEM_RES + ["resMagic"]}

# Beta 1.16: HP postaci bez wyposażenia 100 -> 20 (HP daje głównie zbroja i rośnie z jej jakością - ARMOR_SLOT_BASE)
BASE_CHAR = dict(hp=10.0, armor=0.0, crit=0.05, critDmg=1.50, dodge=0.0, block=0.0, blockRed=0.0)
NO_SHIELD_BLOCK_RED = 0.25          # skuteczność bloku bez tarczy (np. blok z pierścienia albo peta)
FISTS = dict(name="Pięści", dmg=4.0, aps=1.0)       # bez broni (statystyki bojowe nigdy nie wpływają na trening)

# Beta 1.16: blok maks. 75% (było 45% w statystykach i 75% tylko w pojedynku) - jedna wartość w panelu i w walce
CAPS = dict(crit=0.40, critDmg=2.50, apsBonus=0.50, dodge=0.30, block=0.75, blockRed=0.70, res=0.60,
            totalRed=0.80, atk=1.00, lifesteal=0.10, cdr=0.25)
# Beta 1.16: redukcja pancerza zależy od broni przeciwnika: 0,70 x P / (P + K x W), W = mnożnik jakości i poziomu jego
# broni w prawej ręce (Q1/L0 = 1; pięści = 1). Pancerz i broń rosną razem, więc przy tej samej jakości redukcja jest
# taka sama na Q1 i na Q6, a lepsza broń przebija słabszą zbroję (i odwrotnie). W panelu: wobec broni tej samej
# jakości i poziomu co zbroja (do Bety 1.15: 0,70 x P / (P + 180) - pancerz Q5-Q6 nasycał się, HP stało w miejscu).
ARMOR_RED_MAX, ARMOR_RED_K = 0.70, 100.0
# Beta 1.16: mnożnik ZBROI (pancerz i HP części zbroi, pancerz tarcz i biżuterii): MA = M x (1 + ARMOR_GROWTH x (M - 1)),
# M = mnożnik jakości i poziomu jak dla broni. Zbroja rośnie jak broń i trochę szybciej, bo z jakością rosną też premie
# procentowe (krytyk, atak). Kalibracja: walka równych graczy trwa tyle samo rund na Q1 i na Q6 poziom 10.
ARMOR_GROWTH = 0.016
OFFHAND_WEAPON_DPS = 0.45                           # druga broń jednoręczna: 45% jej DPS (Beta 1.16: także w pojedynku)
DUAL_WIELD_APS = 0.05                               # +5% szybkości ataku za dwie bronie
# Beta 1.16: stałe statystyki konfiguracji (w panelu i w walce, każda jakość) zamiast tabel tylko dla pojedynku:
#   S = 1 + 0,25 x (M - 1) jak dla cech przedmiotów (Q1 poziom 0: S = 1; Q6 poziom 10: S = 5,9). Druga broń
#   i katalizator wnoszą własne cechy procentowe rosnące z jakością - broń dwuręczna i tarcza dostają za to wzrost wg S.
TWO_HAND_DMG, TWO_HAND_STEP = 1.49, 0.017           # broń dwuręczna: obrażenia klasy x (1,49 + 0,017 x (S - 1))
CATALYST_POWER = 0.50               # katalizator: +50% obrażeń postaci (było: x1,27-1,51 tylko w pojedynku)
# tarcza: szansa bloku i skuteczność takie same dla każdego modelu (modele różnią się pancerzem i cechami;
# do Bety 1.15 blok modelu 4-12% i skuteczność 35-50%, po wyrównaniu w pojedynku: drewniana 35/51, smocza 49/38).
# Beta 1.17 (specyfikacja, rozdz. 5.1): szansa 61,5% + 2,6 pp x (S_GENERAL - 1), maks. 72%; skuteczność 58%
# (Beta 1.16: 62% + 2,5 pp x (S - 1), skuteczność 59%).
SHIELD_BLOCK, SHIELD_RED = 0.615, 0.58
SHIELD_BLOCK_STEP, SHIELD_RED_STEP = 0.026, 0.0
SHIELD_BLOCK_MAX = 0.72
# Beta 1.16: Moc bojowa = CP_SCALE x pierwiastek(obrażenia x przeżywalność) - oba człony jak w rekomendatorze:
# obrażenia = DPS x oczekiwany mnożnik krytyka, przeżywalność = HP / (1 - redukcja fiz.) / (1 - unik) / (1 - blok x skut.)
CP_SCALE = 1.0
# Beta 1.17 (specyfikacja rebalansu, rozdz. 9.4 i 10F): Moc bojowa (a więc i rekomendator) uwzględnia też cechy
# sytuacyjne i efekt kompletu 5/5 - jako szacunek ich wartości w walce, liczony w jednym miejscu (RI.char_stats).
# Częstość akcji z symulacji (bot kontra bot): Mocny cios 17%, Szybki atak 13%, walka ok. 8 rund. Rywal: 1/3 szans na
# ciężką zbroję, 1/4 na tarczę (blok 61,5% / 58%), typowy unik 5%. Regeneracja po rundzie ~ 6 rund walki.
CP_EST = dict(heavy=0.17, quick=0.13, rounds=8.0, vs_heavy=1 / 3, shield=0.25, shield_block=0.615, shield_red=0.58,
              dodge=0.05, regen_rounds=6.0,
              armor_red=0.27)   # Beta 1.18: typowa redukcja pancerza przy równej jakości (żywioły ją omijają)
# efekt 5/5: zmierzona przewaga w walce lustrzanej (pp, Beta 1.17, styl gry zgodny z efektem) -> Moc bojowa
# x (1 + pp x CP_PER_PP); +1 pp ~ +0,14% Mocy bojowej (+1% HP = +0,5% MB = ok. +3,5 pp). "off" / "def" - do trybów
# rekomendatora „Obrażenia” / „Przeżywalność”.
CP_PER_PP = 1 / 700
# aktywne zestawy - pomiar Bety 1.18 (10 000 walk na efekt, 5 ziaren, losowy styl; wartości ujemne = 0);
# archiwalne - pomiar Bety 1.16 (efekty bez zmian)
FX_CP_PP = {
    "lekki_krok": (4.0, "off"), "instynkt_lowcy": (4.0, "off"), "znikniecie": (5.5, "def"), "zarzacy_slad": (4.5, "off"),
    "postawa_straznika": (3.0, "def"), "zaprawiony": (6.1, "off"), "runiczny_rezonans": (2.9, "off"),
    "zielona_regeneracja": (6.8, "def"), "miedziany_mur": (1.4, "def"), "tytanowa_sila": (7.0, "off"),
    "czarna_skala": (0.0, "def"), "zar_otchlani": (4.4, "def"),
    "prad_powietrza": (0.0, "off"), "celownik_ksiezyca": (0.0, "off"), "wyladowanie": (0.0, "off"),
    "popiol_odrodzenia": (17.5, "def"), "srebrna_pieczec": (3.4, "def"), "serce_smoka": (12.6, "off"),
    "krysztalowa_bariera": (15.4, "def"), "rownowaga": (3.0, "off"), "nieugiety": (7.1, "def"),
    "koscianny_kolos": (12.7, "def"), "aegis": (16.3, "def"), "mistrzowskie_nitowanie": (4.3, "def"),
}

# ------------------------------------------------------------------------------------------------
#  SLOTY, ZBROJE, BIŻUTERIA (rozdz. 2.2, 5, 7)
# ------------------------------------------------------------------------------------------------
SLOTS = ["helm", "chest", "gloves", "legs", "boots", "mainHand", "offHand", "neck", "ring1", "ring2"]
SLOT_NAMES = {"helm": "Hełm", "chest": "Napierśnik", "gloves": "Rękawice", "legs": "Nogawice", "boots": "Buty",
              "mainHand": "Prawa ręka", "offHand": "Lewa ręka", "neck": "Naszyjnik", "ring1": "Pierścień 1",
              "ring2": "Pierścień 2"}
ARMOR_SLOTS = ["helm", "chest", "gloves", "legs", "boots"]
# (pancerz, HP) Q1/L0 przed archetypem; Beta 1.16: HP 7/26/7/13/13 (było 1/4/1/2/2) - HP daje zbroja, nie postać
ARMOR_SLOT_BASE = {"helm": (7.0, 7.0), "chest": (17.0, 26.0), "gloves": (5.0, 7.0), "legs": (11.0, 13.0),
                   "boots": (7.0, 13.0)}
ARMOR_SLOT_TRAIT = {"helm": [("resMagic", 0.010)], "chest": [("hpPct", 0.020)], "gloves": [("atk", 0.015)],
                    "legs": [("hpPct", 0.010)], "boots": [("dodge", 0.010)]}   # cechy natywne slotu (rosną wg S)
# Beta 1.16 (kalibracja archetypów - w 1.15 lekka przegrywała 8-13 pp przy Q1-Q4): lekka pancerz x0,87 (było 0,70),
# unik i szybkość +3 (było +2); ciężka HP +5% (było +3%). Średnia bez zmian.
ARCHETYPES = {
    "light": dict(name="Lekka", armor=0.87, profile=[("dodge", 0.03), ("aps", 0.03)], flaw=[("resPhys", -0.02)]),
    # Beta 1.18: średnia HP +2% -> +3% (w 1.17 przegrywała z ciężką 5-8 pp przy Q1-Q5)
    "medium": dict(name="Średnia", armor=1.00, profile=[("hpPct", 0.03), ("resAll", 0.01)], flaw=[("aps", -0.01)]),
    "heavy": dict(name="Ciężka", armor=1.45, profile=[("blockRed", 0.04), ("hpPct", 0.05)],
                  flaw=[("aps", -0.04), ("dodge", -0.03)]),
}
ARCHETYPE_MIN_PIECES = 3            # profil archetypu: min. 3 z 5 części (liczony raz)
SET_TIERS = (2, 4, 5)               # progi bonusów zestawu
SET_FLAW_FROM = 2                   # wada zestawu od 2/5 (liczona raz)
JEWEL_ARMOR = {"neck": 2.0, "ring": 1.0}            # biżuteria: mały pancerz (wartość płaska wg M)

# ------------------------------------------------------------------------------------------------
#  BROŃ (rozdz. 6.1): klasa -> (nazwa, ręce, obrażenia, APS, dystansowa, cechy domyślne)
# ------------------------------------------------------------------------------------------------
# Beta 1.16 (wyrównanie klas, bez osłabiania): każda klasa ma ten sam bazowy DPS (obrażenia x APS) - jednoręczne jak
# katana 14,7, dwuręczne jak wielki miecz 15,1 (przed mnożnikiem TWO_HAND_DMG). Klasy różnią się rytmem (szybkie,
# lekkie ciosy albo wolne, ciężkie) i cechami. Do Bety 1.15 bazowy DPS wynosił 10,2 (sztylet) ... 14,7 (katana)
# i 10,4 (łuk krótki) ... 15,1 - w pojedynkach katana wygrywała 53-58% walk, sztylety 27-31%, łuk krótki 18%.
# Podniesione (było): sztylet 7, krótki miecz 9, miecz 12, rapier 10, buzdygan 14, topór 13, różdżka 8, miecz długi 18,
# topór bojowy 22, młot 24, halabarda 20, włócznia 15, kosa 18, łuk krótki 9, łuk długi 17, łuk refleksyjny 14,
# kusza 24, kusza powtarzalna 14, laska 12. Bez zmian: katana 14, wielki miecz 21.
WEAPON_CLASSES = {
    "sztylet": ("Sztylet", 1, 10.1, 1.45, False, [("crit", 0.01)]),
    "krotki_miecz": ("Krótki miecz", 1, 11.8, 1.25, False, []),
    "miecz": ("Miecz", 1, 14.7, 1.00, False, []),
    "rapier": ("Rapier", 1, 12.8, 1.15, False, [("crit", 0.02)]),
    "katana": ("Katana", 1, 14.0, 1.05, False, [("critDmg", 0.03)]),
    # Beta 1.17 (specyfikacja, rozdz. 3.1) - cechy klas (było): buzdygan vsHeavy 2%, topór atak 2%, wielki miecz /
    # topór bojowy / kusza mocny cios 5%, młot przebicie 3%, halabarda pewność 2%, włócznia / łuk refleksyjny szybkość 2%,
    # łuk długi krytyk 3 pp. Obrażenia i APS bez zmian.
    "buzdygan": ("Buzdygan", 1, 16.7, 0.88, False, [("vsHeavy", 0.015)]),
    "topor": ("Topór", 1, 16.0, 0.92, False, [("atk", 0.01)]),
    "miecz_dlugi": ("Miecz długi", 2, 18.9, 0.80, False, []),
    "wielki_miecz": ("Wielki miecz", 2, 21.0, 0.72, False, [("dmgHeavy", 0.04)]),
    "topor_bojowy": ("Topór bojowy", 2, 22.2, 0.68, False, [("dmgHeavy", 0.04)]),
    "mlot": ("Młot bojowy", 2, 24.4, 0.62, False, [("armorPen", 0.025)]),
    "halabarda": ("Halabarda", 2, 21.0, 0.72, False, [("accuracy", 0.015)]),
    "wlocznia": ("Włócznia", 2, 15.9, 0.95, False, [("aps", 0.015)]),
    "kosa": ("Kosa bojowa", 2, 19.4, 0.78, False, [("crit", 0.02)]),
    "luk_krotki": ("Łuk krótki", 2, 13.1, 1.15, True, []),
    "luk_dlugi": ("Łuk długi", 2, 19.4, 0.78, True, [("crit", 0.025)]),
    "luk_refleks": ("Łuk refleksyjny", 2, 15.9, 0.95, True, [("aps", 0.015)]),
    "kusza": ("Kusza", 2, 27.5, 0.55, True, [("dmgHeavy", 0.04)]),
    "kusza_powt": ("Kusza powtarzalna", 2, 15.9, 0.95, True, []),
    "laska": ("Laska bojowa", 2, 18.4, 0.82, False, [("resMagic", 0.02)]),
    "rozdzka": ("Różdżka", 1, 14.7, 1.00, False, [("dmgElem", 0.03)]),
}
SHIELD_DEFAULT_BLOCK_RED = 0.40

# ------------------------------------------------------------------------------------------------
#  WARTOŚĆ SPRZEDAŻY I KOSZTY KOWALA (rozdz. 10.5, 12.2)
# ------------------------------------------------------------------------------------------------
SELL_BASE = {"weapon1": 35, "weapon2": 55, "offhand": 30, "helm": 20, "chest": 45, "gloves": 15, "legs": 30,
             "boots": 20, "neck": 22, "ring": 20}
SELL_ENCHANT_BONUS = 0.08           # +8% wartości za każde zaklęcie
UPGRADE_BASE_UNITS = {"weapon1": 4, "weapon2": 6, "shield": 4, "catalyst": 3, "helm": 3, "chest": 6, "gloves": 2,
                      "legs": 4, "boots": 3, "neck": 2, "ring": 1}
# KOWAL (rozdz. 12; v3.0 Beta 1.6 - rebalans, mniej grindu)
#   poziom L -> L+1: główne = ceil(u x (0.75 + 0.10 L)), pomocniczy = ceil(u x (0.15 + 0.04 L)),
#                    monety = ceil(25 x (L + 1)^1.15 x (1 + 0.20 (Q - 1))); materiały jakości przedmiotu
#                    (Beta 1.1-1.5: 1 + 0.15 L / 0.25 x (1 + 0.10 L) / 40 x (L+1)^1.30 x (1 + 0.30 (Q-1)))
#   jakość Q -> Q+1 (tylko L10): główne = ceil(u x (1.5 + 0.5 Q)), pomocniczy = max(1, ceil(u x 0.30)) - jakości Q+1,
#                    Uranit = max(1, ceil((Q + 1) / 3)), monety = ceil(220 x Q^1.25); po ulepszeniu L0, zaklęcia
#                    bez zmian (było: u x (3 + Q), ceil(u x 0.50), Q + 1 Uranitu, 500 x Q^1.5)
#   surowiec Q -> Q+1: 3 + (Q - 1) sztuk surowca (lub jego archiwalnych odpowiedników), bez Uranitu, 20 x Q monet
#                    -> 1 sztuka Q+1 (było: 5 + (Q-1), 1 Uranit, 50 x Q)
SMITH_LEVEL = dict(main_base=0.75, main_step=0.10, sup_base=0.15, sup_step=0.04, coin_base=25, coin_exp=1.15, coin_q=0.20)
SMITH_QUALITY = dict(main_base=1.5, main_q=0.5, sup=0.30, uranit_div=3, coin_base=220, coin_exp=1.25)
SMITH_MATERIAL = dict(base=3, uranit=0, coins=20)
ESSENCE_SELL = 250                 # Magiczna Esencja (zawsze Q4)
SCROLL_SELL = 100                   # Magiczny Zwój: 100 x Q(jakość źródła)
URANIT_SELL = 25                    # Uranit (zawsze Q3)
EGG_SELL = 20                       # jajko: 20 x Q(q)
ESSENCE_QUALITY, URANIT_QUALITY = 4, 3

# ------------------------------------------------------------------------------------------------
#  MONETY (rozdz. 10)
# ------------------------------------------------------------------------------------------------
COIN_XP_PER_COIN = 12.0             # 1 moneta za 12 XP z samych serii wpisu
COIN_JITTER = (0.80, 1.20)
QUEST_REWARDS = {                   # (monety, (min, max) surowców, rozkład jakości Q1..) - Beta 1.6: więcej surowców
    "daily": {1: (15, (1, 2), [1.00]), 2: (25, (2, 3), [0.75, 0.25]), 3: (40, (2, 4), [0.50, 0.40, 0.10])},
    "weekly": {1: (60, (3, 4), [0.80, 0.20]), 2: (90, (4, 5), [0.55, 0.35, 0.10]),
               3: (130, (5, 7), [0.35, 0.45, 0.20])},
}
# v3.0 Beta 1.6: surowce za zwykły wpis ćwiczenia (bez zmiany XP i monet). Oczekiwana liczba = XP serii / 250:
# część całkowita + rzut na resztę (np. 100 XP -> 40% na 1 szt.), maks. 3 z jednego wpisu - liczba zależy od pracy,
# nie od liczby zapisanych wpisów. Jakość Q1 82% / Q2 16% / Q3 2%, nigdy Q4-Q6.
EXERCISE_MAT_XP = 250.0
EXERCISE_MAT_MAX = 3                # (nagrody sprzed Bety 1.13: limit na wpis)
EXERCISE_MAT_QUALITY = [0.82, 0.16, 0.02]
# v3.0 Beta 1.13 (specyfikacja naprawcza, C1): surowce z treningów liczone z SUMY XP serii dnia - 1 szt. za każde
# 250 XP, maks. 3 dziennie, bez losowania liczby (podział sesji na wiele wpisów nic nie zmienia). Każda sztuka to
# osobna nagroda dnia ("mats:RRRR-MM-DD:k"), cofana, gdy po cofnięciu wpisu dzień przestaje na nią zasługiwać.
EXERCISE_MAT_DAILY_MAX = 3
# Beta 1.14 (decyzja użytkownika): surowce z zadań BEZ dziennego limitu (w 1.13 maks. 3 dziennie) - każde zadanie daje
# swoje surowce, nie trzeba rozkładać zadań na kilka dni
QUEST_MAX_QUALITY = 3
# v3.0 Beta 1.13 (A2, B4, C2, E4): nagrody za dungeony. Pełna nagroda (premia ukończenia + łup) maks. 5 razy dziennie
# łącznie (wbudowane + własne; Beta 1.14 - decyzja użytkownika, w 1.13 były 2), z tego maks. 1 własny. Przejście
# „do sprawdzenia” albo z niezweryfikowanym czasem - bez premii ukończenia, tylko podstawowe surowce (25% zwykłej
# liczby), bez wyposażenia, jajek, zaklęć, esencji, Uranitu i skarbów. „Technicznie niemożliwe” (invalid) - bez premii
# i łupu, a etapy bez rekordów, progresu i nagród RPG (Beta 1.14). Własny dungeon: część łupu wg czasu przejścia
# (< 10 min 25%, < 20 min 50%, < 35 min 75%).
DG_DAILY_FULL_REWARD_CAP = 5
CUSTOM_DG_DAILY_FULL_REWARD_CAP = 1
DG_REVIEW_LOOT = 0.25
CUSTOM_DG_LOOT_BY_TIME = ((10 * 60, 0.25), (20 * 60, 0.50), (35 * 60, 0.75))
# v3.0 Beta 1.13 (F3): schematy kowala - zestaw startowy 6 schematów, cel 5-7 aktywnych dni (komplet najpóźniej 7.)
SCH_CHANCE = 0.35                   # szansa przy kwalifikującym działaniu
SCH_TRIES_PER_DAY = 3               # maks. prób dziennie (licząc też cofnięte wpisy)
SCH_PITY_DAYS = 2                   # po tylu aktywnych dniach z rzędu bez schematu - pewny przy pierwszej próbie
SCH_TARGET_DAYS = 7                 # komplet startowy najpóźniej w tylu aktywnych dniach (dodatkowa gwarancja)
SCH_LATE_CHANCE = 0.05              # po komplecie: inny schemat Q1 (pierwsza próba dnia, bez gwarancji)
DUNGEON_COINS = [50, 90, 150, 240, 380, 550]        # Brąz ... Elita
DUNGEON_COIN_JITTER = (0.90, 1.10)

# ------------------------------------------------------------------------------------------------
#  ŁUP Z DUNGEONÓW (rozdz. 11, 29.3) - indeks = poziom dungeonu (0 Brąz ... 5 Elita), listy szans dla Q1..Q6
# ------------------------------------------------------------------------------------------------
# v3.0 Beta 1.6 (rebalans): Q5-Q6 tylko od Diamentu, wyższe tiery hojniejsze (Beta 1.2-1.5: Elita 15/22/28/20/12/3%)
DG_EQUIP_QUALITY = [
    [0.82, 0.18, 0, 0, 0, 0],
    [0.55, 0.35, 0.10, 0, 0, 0],
    [0.35, 0.35, 0.22, 0.08, 0, 0],
    [0.20, 0.27, 0.29, 0.17, 0.06, 0.01],
    [0.14, 0.22, 0.27, 0.21, 0.13, 0.03],
    [0.10, 0.18, 0.26, 0.23, 0.17, 0.06],
]
DG_MAT_QUALITY = [
    [0.70, 0.30, 0, 0, 0, 0],
    [0.45, 0.40, 0.15, 0, 0, 0],
    [0.30, 0.35, 0.25, 0.10, 0, 0],
    [0.20, 0.27, 0.28, 0.17, 0.07, 0.01],
    [0.12, 0.20, 0.26, 0.22, 0.15, 0.05],
    [0.08, 0.17, 0.25, 0.24, 0.18, 0.08],
]
# v3.0 Beta 1.6: szansa na wyposażenie 25-75% (Beta 1.2-1.5: 20-65%), zwykłe surowce 3-12 (było 2-10).
DG_EQUIP_CHANCE = [0.25, 0.35, 0.45, 0.55, 0.65, 0.75]
DG_MAT_COUNT = [(3, 5), (4, 6), (5, 7), (6, 9), (7, 10), (8, 12)]
DG_TREASURE_CHANCE = [0.08, 0.10, 0.12, 0.15, 0.18, 0.22]
DG_EGG_CHANCE = [0.008, 0.012, 0.018, 0.025, 0.035, 0.045]
DG_ENCHANT_CHANCE = [0.01, 0.03, 0.06, 0.10, 0.15, 0.20]
DG_URANIT_CHANCE = [0.12, 0.16, 0.20, 0.25, 0.30, 0.35]
DG_URANIT_COUNT = (1, 2)
# v3.0 Beta 1.3 (decyzja użytkownika 03.12.2026: „zwiększ jeszcze trochę szansę na esencję”): ok. 2 razy częściej
# (w Becie 1.2: 3/4/5/7/9/12%).
DG_ESSENCE_CHANCE = [0.06, 0.08, 0.11, 0.14, 0.18, 0.22]
# v3.0 Beta 1.6 - surowce do receptur (zastępuje MAT_RECIPE_SHARE = 0,75 z Bety 1.2, w którym 25% losowań szło równo
# ze wszystkich 108 surowców, także 47 nieużywanych w żadnej recepturze):
#  - każdy zwykły surowiec z łupu (dungeon, zadanie, trening, skrzynia, handlarz) to jeden z 32 AKTYWNYCH surowców,
#    ważony zapotrzebowaniem receptur AKTYWNEGO wyposażenia (archiwalne receptury nie zwiększają wag),
#  - gdy są braki (cel ulepszania, a bez celu - założone wyposażenie): 60% wagi wg receptur + 40% wg braków, ale
#    jeden surowiec najwyżej x3 względem swojej wagi bazowej (częściej, nigdy na pewno),
#  - dodatkowo w dungeonie porcja dokładnie potrzebnego surowca (cel > założone > nic) w potrzebnej jakości, ale nie
#    wyższej niż najwyższa jakość surowców danego tieru (Brąz nie da Q6 - poprawka względem Bety 1.2-1.5).
MAT_TARGET_SHARE = 0.40
MAT_TARGET_MAX_MULT = 3.0
DG_GEAR_MAT_CHANCE = [0.75, 0.80, 0.90, 0.95, 1.00, 1.00]
DG_GEAR_MAT_COUNT = [(2, 3), (2, 4), (3, 4), (3, 5), (4, 5), (4, 6)]
DG_GEAR_MAT_SPLIT_TIER = 4          # od Platyny: dwa niezależne losowania, każde połowa zakresu (w górę)
DG_GUARANTEE_ITEM = True            # rozdz. 30.6: gdy nie wypadnie ani wyposażenie, ani skarb - 1 skarb (jakość jak surowce)
EQUIP_TYPE_WEIGHTS = [("armor", 0.42), ("weapon", 0.30), ("jewelry", 0.20), ("offhand", 0.08)]
# Lista poszukiwanych (maks. 3 definicje aktywnego wyposażenia) i ukryta ochrona przed pechem - liczniki wyliczane z
# zapisanych nagród (cofnięcie dungeonu cofa jego wkład, połączenie danych liczy każdą nagrodę raz):
#  - przy udanym rzucie na wyposażenie: 25% szansy na definicję z listy, +4 pp za każdy dungeon z wyposażeniem bez
#    celu, maks. 60%; licznik celu zeruje się po jego zdobyciu albo usunięciu z listy; cel bez egzemplarza ma
#    wagę x1,25 przy wyborze spośród celów. Jakość, poziom i zaklęcia nie zależą od listy.
#  - Platyna i Elita: po 8 przedmiotach z rzędu bez Q5/Q6 +2 pp do Q5+Q6 za każdy kolejny (maks. +12 pp), zabierane
#    proporcjonalnie z Q1/Q2; zeruje się po Q5/Q6. Niższe tiery - bez ochrony. Q6 nigdy nie jest gwarantowane.
WISHLIST_MAX = 3
WISH_BASE, WISH_STEP, WISH_MAX = 0.25, 0.04, 0.60
WISH_MISSING_WEIGHT = 1.25
QPITY_TIERS = (4, 5)
QPITY_AFTER, QPITY_STEP, QPITY_MAX = 8, 0.02, 0.12

# ------------------------------------------------------------------------------------------------
#  JAJKA (rozdz. 11.8, 13) - zdobywanie i postęp wyklucia (od Bety 1.0), wyklucie peta od Bety 1.4
# ------------------------------------------------------------------------------------------------
EGG_GOALS = {   # jakość -> (powtórzenia, minuty cardio, wpisy treningowe, dungeony)
    1: (60, 15, 3, 1), 2: (120, 30, 5, 2), 3: (220, 50, 8, 3),
    4: (400, 90, 12, 5), 5: (700, 150, 18, 8), 6: (1100, 240, 25, 12),
}
EGG_GOAL_TYPES = ["reps", "cardio", "entries", "dungeons"]
EGG_GOAL_NAMES = {   # odmiana: 1 / 2-4 / 5+ i dopisek
    "reps": ("powtórzenie", "powtórzenia", "powtórzeń", " w ćwiczeniach na powtórzenia"),
    "cardio": ("minuta cardio", "minuty cardio", "minut cardio", " (sesje od 3 min)"),
    "entries": ("trening", "treningi", "treningów", " (wpisy min. 50 XP z ćwiczeń)"),
    "dungeons": ("ukończony dungeon", "ukończone dungeony", "ukończonych dungeonów", ""),
}
EGG_ENTRY_MIN_XP = 50.0
EGG_CARDIO_MIN_SESSION = 180.0      # s
QUEST_EGG_CHANCE = 0.005            # 0,5% - jeden rzut z zadań dziennie
QUEST_EGG_QUALITY = [0.70, 0.25, 0.05]

# ------------------------------------------------------------------------------------------------
#  PETY (rozdz. 13, 31.1-31.2) - od Bety 1.4
#  Gatunek losowany przy wykluciu (równo z 9) z ziarna zapisanego w jajku - zawsze ten sam wynik dla danego jajka.
#  Pet ma jakość jajka. Premia = baza x PET_QUALITY_MULT[Q] x (1 + 0.01 x poziom), potem globalne capy (rozdz. 3.5).
#  XP peta tylko dla AKTYWNEGO peta: wpis ćwiczenia floor(XP / 20), ukończony dungeon +10, zadanie +3, maks. 50
#  dziennie na profil. Awans L -> L+1 kosztuje 35 + 7 x L XP (od poziomu 0), maks. poziom 30.
# ------------------------------------------------------------------------------------------------
PET_SPECIES = ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08", "P09"]
PET_BONUS = {                       # premie bazowe (Q1, poziom 0): pp = punkty procentowe, reszta = mnożnik %
    "P01": [("dodge", 0.04), ("crit", 0.02), ("aps", 0.02)],                              # Kot - unik / krytyk
    "P02": [("hpPct", 0.05), ("armorPct", 0.03), ("resPhys", 0.02)],                      # Pies - obrona
    "P03": [("aps", 0.05), ("dodge", 0.03), ("hpPct", 0.02)],                             # Koń - mobilność
    "P04": [("aps", 0.04), ("dodge", 0.03), ("crit", 0.02)],                              # Małpa - tempo
    "P05": [("atk", 0.07), ("armorPct", 0.04), ("dodge", -0.01)],                         # Goryl - siła
    "P06": [("hpPct", 0.09), ("armorPct", 0.04), ("block", 0.03)],                        # Niedźwiedź - wytrzymałość
    "P07": [("hpPct", 0.10), ("armorPct", 0.05), ("resPoison", 0.02), ("aps", -0.02)],   # Troll - ciężka obrona
    "P08": [("atk", 0.05), ("crit", 0.03), ("critDmg", 0.03)],                            # Gryf - precyzja
    "P09": [("atk", 0.06), ("hpPct", 0.07), ("crit", 0.03), ("critDmg", 0.04), ("resFire", 0.03)],   # Smok
}
PET_QUALITY_MULT = {1: 1.00, 2: 1.20, 3: 1.45, 4: 1.75, 5: 2.10, 6: 2.50}
PET_LEVEL_STEP = 0.01               # mnożnik poziomu: 1 + 0.01 x poziom
PET_LEVEL_MAX = 30
PET_LEVEL_COST = (35, 7)            # koszt awansu L -> L+1: 35 + 7 x L XP peta
PET_XP_EXERCISE_DIV = 20            # wpis ćwiczenia: floor(XP z serii / 20)
PET_XP_DUNGEON = 10                 # ukończony dungeon (dodatkowo do wpisów etapów)
PET_XP_QUEST = 3                    # wykonane zadanie
PET_XP_DAY_CAP = 50                 # maks. XP peta dziennie na profil
PET_NAME_MAX = 20                   # znaków w imieniu
# ------------------------------------------------------------------------------------------------
#  DRZEWKO UMIEJĘTNOŚCI (rozdz. 18) - od Bety 1.5. Węzły i warunki: fitrpg_rpg_skills.py
# ------------------------------------------------------------------------------------------------
TREE_POINTS_START = 1               # punkt startowy
TREE_LEVELS_PER_POINT = 2           # +1 punkt za każde 2 poziomy postaci (Beta 1.15: z całego XP, nie od aktywacji RPG)
TREE_POINTS_MAX = 30
TREE_RESET_COST = 500               # reset nr k (k >= 2) kosztuje 500 x (k - 1) monet, pierwszy bezpłatny
TREE_CAPS = {"atk": 0.15, "hpPct": 0.15, "armorPct": 0.10, "crit": 0.08, "dodge": 0.08, "block": 0.08, "aps": 0.08,
             "resPhys": 0.08, "resFire": 0.08, "resIce": 0.08, "resPoison": 0.08, "resLight": 0.08, "resMagic": 0.08}
TREE_WEEK_GOAL = 3                  # „cel tygodniowy” = min. 3 dni treningowe w tygodniu kalendarzowym (jak odznaka Stałość)

# ------------------------------------------------------------------------------------------------
#  POJEDYNKI (rozdz. 4.6-4.8, 19) - od Bety 1.5. Silnik: fitrpg_rpg_duel.py
# ------------------------------------------------------------------------------------------------
DUEL_PROTOCOL = 3                   # 2 = Beta 1.6 (Skupienie i 4 nowe akcje); 3 = Beta 1.13 (drzewko jako lista węzłów)
DUEL_ROUNDS = 16                    # Beta 1.9 (było 8): limit, nie obowiązkowa długość - śmierć kończy walkę od razu
DUEL_ACTION_SECONDS = 20            # potem automatycznie „Obrona”
DUEL_SESSION_SECONDS = 90           # tylko zestawienie połączenia Wi-Fi (nie przerywa trwającej walki)
# Beta 1.9-1.15 (usunięte w 1.16): normalizacja trafień przy Q5-Q6 (limit 40% HP celu na cios), mniejszy wkład drugiej
# broni w pojedynku (DUEL_DUAL_DPS), premia bloku tarczy (DUEL_SHIELD_BLOCK) i mnożniki broni dwuręcznej / katalizatora
# (DUEL_2H_DMG, DUEL_CAT_DMG) - wszystko jako tabele Q1-Q6 działające tylko w pojedynku. Od 1.16 pojedynek liczy dokładnie
# statystyki postaci z panelu; przyczyną „jednostrzałowych” walk przy Q5-Q6 było HP, które prawie nie rosło z jakością,
# i pancerz nasycający się do 70% - teraz zbroja rośnie razem z bronią (ARMOR_GROWTH, ARMOR_RED_K), a statystyki
# konfiguracji (TWO_HAND_DMG, CATALYST_POWER, SHIELD_BLOCK_ADD) wyrównują dwie bronie, tarczę, broń dwuręczną
# i katalizator na każdej jakości. Kalibracja - raport Bety 1.16.
DUEL_BLOCK_RED_MAX = 0.70           # skuteczność bloku (= CAPS["blockRed"]; Mistrzowskie nitowanie może ją przekroczyć)
DUEL_MULT ={"atk": 1.00, "heavy": 1.45, "quick": 0.75, "feint": 0.55, "guard": 1.05}
# v3.0 Beta 1.6 - Skupienie (Focus): start 2, maks. 4, +1 po każdej rundzie (= na początku następnej), koszt pobierany
# przy rozstrzygnięciu; akcja za droga albo niedostępna = Obrona (saldo nigdy ujemne).
DUEL_FOCUS_START, DUEL_FOCUS_MAX, DUEL_FOCUS_REGEN = 2, 4, 1
# Symulacja 10 000+ walk (rebalans, rozdz. 7.5): przy koszcie 1 Mocny cios był „darmowy” (+1 Skupienia co rundę) -
# powtarzany wygrywał 79% walk, a Kontratak i Parowanie przegrywały z nim. Dlatego (rozdz. 7.5: „zmienić koszt lub
# mnożnik”): Mocny cios kosztuje 2, Kontratak na mocny cios -55% i kontra x0,70 (było -35%, x0,50), kontra
# Parowania x0,50 (projekt: x0,35 - przy nim Parowanie remisowało z Atakiem i przegrywało z Mocnym ciosem).
DUEL_COST = {"atk": 0, "quick": 0, "heavy": 2, "def": 0, "counter": 1, "parry": 1, "feint": 1, "guard": 2, "focus": 0,
             "pet": 2}
DUEL_PARRY_RED, DUEL_PARRY_RED_QUICK, DUEL_PARRY_HIT = 0.65, 0.30, 0.50   # Parowanie: na Atak/Mocny cios / na Szybki
DUEL_FEINT_VS_DEF, DUEL_FEINT_IGNORE = 0.90, 0.50   # Zwód na Obronę / Kontratak: x0,90 i połowa ich redukcji
DUEL_GUARD_BLOCK, DUEL_GUARD_ARMOR = 0.50, 0.25     # Przełamanie gardy: ignoruje 50% bloku i 25% pancerza
DUEL_FOCUS_GAIN = 2                 # Skupienie: +2 (do maks.) i przygotowany następny atak w ciągu 2 rund
DUEL_FOCUS_BUFF_DMG, DUEL_FOCUS_BUFF_CRIT, DUEL_FOCUS_BUFF_ROUNDS = 0.15, 0.05, 2
DUEL_HEAVY_DODGE = 0.10             # mocny cios: +10 pp uniku przeciwnika
DUEL_QUICK_CRIT = 0.10              # szybki atak: +10 pp własnego krytyka
DUEL_DEFEND = 0.45                  # obrona: -45% otrzymanych obrażeń
DUEL_COUNTER_HIT, DUEL_COUNTER_RED, DUEL_COUNTER_ELSE = 0.70, 0.55, 0.20     # Beta 1.6 (było 0.50, 0.35, 0.20)
DUEL_CRIT_MAX, DUEL_DODGE_MAX = 0.60, 0.50      # limity z premiami akcji (statystyki: 40% i 30%)
DUEL_HIT_SPREAD = (0.90, 1.10)
DUEL_REWARD = {"win": 30, "loss": 10, "draw": 15}
DUEL_REWARDED_PER_DAY = 3
DUEL_CP_WARN = 0.25
# v3.0 Beta 1.14 - EFEKTY SPECJALNE W POJEDYNKU (dotąd tylko opis): efekty kompletów zbroi 5/5 (rozdz. 5.4) i cechy
# specjalne broni, biżuterii i zaklęć (rozdz. 6.2). Działają WYŁĄCZNIE w pojedynku - statystyki postaci, Moc bojowa,
# dungeony i rekomendator bez zmian. Wartości z opisu zestawów; jeden komplet 5/5 naraz (rozdz. 5.3).
DUEL_SET_FX = {
    "lekki_krok": 0.20,              # po udanym uniku następny atak +20% obrażeń
    # Beta 1.17 (specyfikacja, rozdz. 4.3): Instynkt łowcy 10 -> 12 pp, Żarzący ślad 10 -> 12%, Postawa strażnika
    # 10 -> 12%, Runiczny rezonans 8 -> 10%, Zielona regeneracja 3 -> 1,5%, Miedziany mur 8 -> 9%, Tytanowa siła
    # 12 -> 8%, Czarna skała 15 -> 20%. Efekty zestawów archiwalnych bez zmian.
    # Beta 1.18 (druga iteracja, pomiar w walce lustrzanej - cel +3 do +8 pp): Lekki krok 8 -> 20%, Instynkt łowcy
    # 12 -> 15 pp, Postawa strażnika 12 -> 11%, Zaprawiony w boju 10 -> 30%, Runiczny rezonans 10 -> 25%, Zielona
    # regeneracja 1,5 -> 1%, Miedziany mur 9 -> 8%, Czarna skała 20 -> 35%, Żar Otchłani 2 -> 3,5%.
    "instynkt_lowcy": 0.15,         # pierwsze trafienie w pojedynku +15 pp szansy krytycznej
    "znikniecie": 0.15,              # raz na pojedynek: pierwszy otrzymany cios - 15% szansy na całkowite uniknięcie
    "prad_powietrza": 1.0,           # krytyczny Szybki atak bez kary ×0,75 (pełne obrażenia ataku)
    "zarzacy_slad": 0.12,            # Atak: 12% obrażeń fizycznych zamienia się w ogień
    "celownik_ksiezyca": 0.10,       # Mocny cios z łuku lub kuszy +10%
    "wyladowanie": (4, 0.08),        # co 4. atak + 8% obrażeń od błyskawic
    "popiol_odrodzenia": 0.08,       # raz: po spadku HP do zera odzyskuje 8% maks. HP (cios z większym zapasem zabija)
    "postawa_straznika": 0.11,       # Obrona: dodatkowe -11% otrzymanych obrażeń
    "zaprawiony": 0.30,              # po otrzymaniu krytyka następny atak +30%
    "srebrna_pieczec": 0.08,         # obrażenia żywiołów i magii przeciwnika -8%
    "runiczny_rezonans": 0.25,       # własne obrażenia ognia, lodu, błyskawic i trucizny +25%
    "serce_smoka": (3, 0.12),        # Mocny cios raz na 3 rundy: + ogień 12% obrażeń
    "krysztalowa_bariera": 0.20,     # pierwszy otrzymany cios z obrażeniami magicznymi/żywiołów -20%
    "rownowaga": 0.08,               # po Obronie następny atak +8%
    "zielona_regeneracja": (3, 0.01),  # po każdej 3. rundzie +1% maks. HP
    "miedziany_mur": 0.08,           # Obrona: dodatkowe -8% otrzymanych obrażeń
    "nieugiety": 0.20,               # pierwsze otrzymane trafienie -20%
    "tytanowa_sila": 0.08,           # Mocny cios +8%
    "czarna_skala": 0.35,            # przy Obronie krytyki przeciwnika -35%
    "koscianny_kolos": (0.30, 0.08),  # raz: poniżej 30% HP tarcza 8% maks. HP
    "aegis": (0.10, 0.20),           # raz: pierwsze trafienie za min. 10% maks. HP -20%
    "mistrzowskie_nitowanie": 0.10,  # blok tarczą zatrzymuje dodatkowe 10% obrażeń
    "zar_otchlani": 0.035,           # po krytyku +3,5% maks. HP (raz na rundę)
}
# Kalibracja efektów (bot kontra bot, identyczne wyposażenie, 3600 walk na efekt; wartość = wynik z efektem minus wynik
# tych samych walk z efektem wyłączonym obu stronom): walka lustrzana bardzo wzmacnia każdą przewagę (+1% HP to ok.
# +3-4 pp). Wartości z opisu zestawów dają od ok. 0 pp (sytuacyjne, np. Postawa strażnika tylko przy Obronie) do ok.
# +13 pp (Zielona regeneracja, Kościany kolos) - poza jednym: Popiół odrodzenia +42 pp (postać zostawała z 8% HP nawet
# po ciosie z dużym zapasem), dlatego w pojedynku działa jako jednorazowa rezerwa 8% HP (po zmianie +13 pp).
# Cechy specjalne (suma z wyposażenia, zaklęć i drzewka) - limity w pojedynku
DUEL_SPECIAL_MAX = {"dmgHeavy": 0.30, "fastDmg": 0.30, "fastCrit": 0.15, "firstAtk": 0.30, "vsHeavy": 0.30,
                    "armorPen": 0.30, "accuracy": 0.10, "dmgShield": 0.30, "regen": 0.03}

PET_ABILITY = {                     # aktywna zdolność w pojedynkach (rozdz. 13.6a)
    "P01": ("Zasadzka", "atak ×1,20 i +20 pp szansy krytycznej", 3),
    "P02": ("Wierna osłona", "o 25% mniej otrzymanych obrażeń w tej rundzie i tarcza 4% maks. HP", 3),
    "P03": ("Szarża", "atak ×1,30, przeciwnik ma −10% szybkości ataku w następnej rundzie", 3),
    "P04": ("Akrobacja", "atak ×0,80 i +20 pp uniku do następnego otrzymanego ataku", 3),   # do Bety 1.5: „Zwód”
    "P05": ("Roztrzaskanie", "atak ×1,45", 3),
    "P06": ("Ryk", "odzyskuje 5% maks. HP i zadaje 0,5× zwykłych obrażeń", 3),
    "P07": ("Twarda regeneracja", "odzyskuje 7% maks. HP, bez obrażeń", 4),
    "P08": ("Pikowanie", "atak ×1,25, ignoruje 20% pancerza przeciwnika", 3),
    "P09": ("Smoczy oddech", "atak ×1,20 i dodatkowe 12% obrażeń od ognia", 4),
}

# ------------------------------------------------------------------------------------------------
#  HANDLARZ (rozdz. 10.7)
# ------------------------------------------------------------------------------------------------
# v3.0 Beta 1.6: 3 zwykłe surowce, 1 klejnot / alchemia, 1 wyposażenie, 1 skarb, 1 specjalna, 1 dodatkowa (surowiec
# albo wyposażenie). Tylko aktywne surowce i aktywne wyposażenie. 50% szansy, że jeden slot surowca to „brakujący
# składnik” celu ulepszania (rodzaj z braków; jakość z braków, gdy to Q1-Q3, inaczej zwykła pula). Oferty dnia są
# zapamiętywane w danych RPG (rpg["merchant"]["offers"]) - nie zmieniają się w ciągu dnia, gdy zmieniają się braki.
MERCHANT_SLOTS = ["basic_mat", "basic_mat", "basic_mat", "other_mat", "equip", "treasure", "special", "extra"]
MERCHANT_PRICE_MULT = (1.8, 2.8)                    # Beta 1.0-1.5: 3,0-5,0 x wartość sprzedaży
MERCHANT_QUALITY = [0.62, 0.28, 0.10]               # zwykła pula Q1-Q3
MERCHANT_Q4_CHANCE = 0.01                           # do 1% szansy na Q4 w slocie
MERCHANT_ESSENCE_CHANCE = 0.005                     # 0,5% na Magiczną Esencję w ofercie specjalnej
MERCHANT_MAT_COUNT = (4, 8)                         # sztuk w ofercie surowca (było 3-6)
MERCHANT_MISSING_CHANCE = 0.50
MERCHANT_EXTRA_EQUIP = 0.50                         # slot dodatkowy: 50% wyposażenie, 50% surowiec

# ------------------------------------------------------------------------------------------------
#  KRYSZTAŁY I SKRZYNIE (rozdz. 15, 31.3-31.4) - od Bety 1.3
# ------------------------------------------------------------------------------------------------
# Kryształy: +5 za dzień treningowy (min. 150 XP z ćwiczeń - ten sam próg co premia za regularność w rdzeniu), gdy
# premia za regularność w tym dniu wynosi x1.20 (pełna). Raz na dzień, tylko za dni od aktywacji RPG.
CRYSTALS_PER_DAY = 5
CRYSTAL_MIN_MULT = 1.20
# v3.0 Beta 1.6: elitarna skrzynia 120 kryształów = 24 kwalifikujące się dni (było 480 = 96 dni). Zakupy z Bety 1.3-1.5
# po starych cenach zostają ważne (CHEST_PRICE_OLD - dziennik sprawdza cenę zapisaną w zdarzeniu zakupu).
CHEST_PRICE = {1: 15, 2: 25, 3: 40, 4: 60, 5: 85, 6: 120}                   # kryształów
CHEST_PRICE_OLD = [{1: 20, 2: 40, 3: 75, 4: 140, 5: 260, 6: 480}]
CHEST_MAT_COUNT = {1: (3, 5), 2: (3, 5), 3: (4, 6), 4: (5, 7), 5: (6, 8), 6: (7, 10)}
CHEST_EQUIP_CHANCE = 0.65           # dokładnie jeden przedmiot wyposażenia (L0, jakość skrzyni) albo nic (było 50%)
CHEST_ENCHANT_CHANCE = 0.08         # przedmiot ze skrzyni: 8% szansy na dokładnie jedno zaklęcie (było 5%)
CHEST_NAMES = {1: "Skrzynia Pospolita", 2: "Skrzynia Niepospolita", 3: "Skrzynia Rzadka", 4: "Skrzynia Epicka",
               5: "Skrzynia Legendarna", 6: "Skrzynia Elitarna"}

# ------------------------------------------------------------------------------------------------
#  v3.0 Beta 1.8 - REKOMENDATOR ZESTAWU I BUILDY (specyfikacja wybranych funkcji, rozdz. 3 i 6)
#  Rekomendator: najpierw zawężenie kandydatów w każdym slocie (RECO_CANDIDATES najlepszych wg wkładu + obecny,
#  ulubione i najlepsza część każdego zestawu, który da się złożyć z co najmniej 2 części), potem przeszukiwanie
#  wiązką (RECO_BEAM stanów, różnorodność zestawów) - każdy stan oceniany prawdziwym RI.char_stats (z petem i drzewkiem).
# ------------------------------------------------------------------------------------------------
RECO_CANDIDATES = 8
RECO_BEAM = 30
RECO_SET_SPREAD = 3                 # maks. stanów wiązki z tym samym układem zestawów (różnorodność)
BUILDS_MAX = 10                     # zapisanych + planowanych buildów na profil
BUILD_NAME_MAX, BUILD_NOTE_MAX = 32, 120

# ------------------------------------------------------------------------------------------------
#  v3.0 Beta 1.9 (P2) - WYTWARZANIE I ROZKŁADANIE (specyfikacja wybranych funkcji, rozdz. 5 i 10)
#  Receptura = istniejące pole "recipe" definicji (primary [(surowiec, udział)], support, units) - bez ręcznych list.
# ------------------------------------------------------------------------------------------------
CRAFT_VERSION = 1                   # wersja wzoru kosztu (zapisywana w zdarzeniu "craft")
CRAFT_MAIN, CRAFT_SUP, CRAFT_COINS = 3.0, 2.0, 120   # ceil(units x 3) głównych (wg udziałów), ceil(units x 2) pomocniczego,
CRAFT_MAT_Q = 1                     # ceil(units x 120) monet; wszystkie surowce jakości I; wynik: jakość I, poziom 0, bez zaklęć
DISMANTLE_VERSION = 1               # wersja wzoru zwrotu (zapisywana w zdarzeniu "dismantle")
DISMANTLE_MAIN, DISMANTLE_SUP = 0.30, 0.20   # floor(30% głównych i 20% pomocniczego z kosztu wytworzenia), jakość = jakość
                                    # przedmiotu; poziom i zaklęcia nic nie dodają; bez monet, kryształów, Uranitu i esencji

# ------------------------------------------------------------------------------------------------
#  v3.0 Beta 1.9 (P2) - TRANSMOG I NAGRODY KOLEKCJI (rozdz. 11 i 12) - wyłącznie wygląd
# ------------------------------------------------------------------------------------------------
TRANSMOG_SLOTS = ["helm", "chest", "gloves", "legs", "boots", "mainHand", "offHand"]   # biżuterii nie widać na postaci
HERO_BACKGROUNDS = ["Domyślne", "Kuźnia", "Las", "Zamek", "Gwiazdy"]                   # tło podglądu postaci
HERO_FRAMES = ["Bez ramki", "Srebrna", "Złota", "Elitarna"]                             # ramka podglądu postaci
# kamienie milowe: (id, rodzaj, próg, nazwa, nagroda (pole wyglądu, indeks)) - liczone z odkryć, bez zdarzeń
COLLECTION_MILESTONES = [
    ("d10", "defs", 0.10, "10% przedmiotów odkrytych", ("bg", 1)),
    ("d25", "defs", 0.25, "25% przedmiotów odkrytych", ("accent", 8)),
    ("d50", "defs", 0.50, "Połowa przedmiotów odkryta", ("hairColor", 12)),
    ("d75", "defs", 0.75, "75% przedmiotów odkrytych", ("frame", 1)),
    ("d100", "defs", 1.00, "Wszystkie przedmioty odkryte", ("frame", 3)),
    ("set1", "sets", 1, "Pierwszy pełny zestaw zbroi (5 części)", ("outfit", 8)),
    ("set6", "sets", 6, "6 pełnych zestawów zbroi", ("bg", 3)),
    ("setall", "sets", 0, "Wszystkie zestawy zbroi", ("frame", 2)),
    ("wpn1", "families", 1, "Pierwsza pełna rodzina broni", ("hairColor", 13)),
    ("wpnall", "families", 0, "Wszystkie rodziny broni", ("bg", 4)),
    ("pets", "pets", 0, "Wszystkie gatunki petów", ("bg", 2)),
    ("q25", "quality", 0.25, "25% wariantów jakości", ("accent", 9)),
    ("q50", "quality", 0.50, "Połowa wariantów jakości", ("outfit", 9)),
]                                   # próg 0 przy sets / families / pets = wszystkie

# ------------------------------------------------------------------------------------------------
#  TRYB DEVELOPERSKI (Beta 1.3, prośba użytkownika 03.12.2026) - tylko do testów w becie
# ------------------------------------------------------------------------------------------------
DEV_MAX_COUNT = 9999                # sztuk jednego przedmiotu albo surowca na jedno dodanie
DEV_MAX_COINS = 10_000_000          # monet / kryształów na jedno dodanie
DEV_MAX_DUNGEONS = 10_000           # dungeonów w jednej symulacji (można powtarzać)

# ------------------------------------------------------------------------------------------------
#  ZAKLĘCIA I ZAKLINACZ (rozdz. 14) - zaklęcia na łupie od Bety 1.0, zaklinacz od Bety 1.2
# ------------------------------------------------------------------------------------------------
ENCHANT_MAX = 3
ENCHANT_ESSENCE_MAX = 5             # 1-5 esencji na jedno pełne przelosowanie
ENCHANT_COINS = 50                  # przelosowanie: 50 x jakość przedmiotu x liczba esencji
EXTRACT_COINS = 100                 # wyciągnięcie zaklęcia do zwoju: 100 x jakość przedmiotu źródłowego (1 esencja)
APPLY_SCROLL_COINS = 100            # nałożenie zwoju: 100 x jakość przedmiotu docelowego (1 esencja)
# moc rzutu: niska / średnia / wysoka / maks. = część przedziału wartości (0-40%, 40-75%, 75-97%, 97-100%)
ENCHANT_BANDS = [(0.0, 0.40), (0.40, 0.75), (0.75, 0.97), (0.97, 1.0)]
ENCHANT_COUNT = [(0, 0.05), (1, 0.70), (2, 0.20), (3, 0.05)]
ENCHANT_QUALITY_RANGE = {1: 1.00, 2: 1.25, 3: 1.55, 4: 1.90, 5: 2.30, 6: 2.80}
ENCHANT_POSITIVE = 0.75
ENCHANT_POWER = {1: [0.45, 0.35, 0.17, 0.03], 2: [0.35, 0.35, 0.23, 0.07], 3: [0.25, 0.35, 0.29, 0.11],
                 4: [0.18, 0.32, 0.34, 0.16], 5: [0.10, 0.30, 0.40, 0.20]}       # niska / średnia / wysoka / maks.
# Rozstrzygnięcie (Beta 1.2): dodatkowe esencje podnoszą wartości zaklęć DODATNICH; zaklęcie ujemne zawsze ma rozkład
# jak przy 1 esencji (więcej esencji nie robi go silniejszym). Liczba zaklęć i szansa znaku nie zależą od esencji.
ENCHANTS = {    # id: (statystyka, (min+, max+), (min-, max-))  - zakresy Q1
    "E01": ("atk", (0.010, 0.030), (-0.010, -0.025)),
    "E02": ("armorPct", (0.020, 0.040), (-0.015, -0.030)),
    "E03": ("hpPct", (0.020, 0.040), (-0.015, -0.030)),
    "E04": ("crit", (0.005, 0.015), (-0.005, -0.012)),
    "E05": ("critDmg", (0.030, 0.070), (-0.020, -0.050)),
    "E06": ("aps", (0.010, 0.025), (-0.010, -0.020)),
    "E07": ("dodge", (0.005, 0.015), (-0.005, -0.012)),
    "E08": ("block", (0.005, 0.015), (-0.005, -0.010)),
    "E09": ("blockRed", (0.020, 0.050), (-0.020, -0.040)),
    "E10": ("resPhys", (0.010, 0.025), (-0.010, -0.020)),
    "E11": ("resFire", (0.010, 0.030), (-0.010, -0.025)),
    "E12": ("resIce", (0.010, 0.030), (-0.010, -0.025)),
    "E13": ("resPoison", (0.010, 0.030), (-0.010, -0.025)),
    "E14": ("resLight", (0.010, 0.030), (-0.010, -0.025)),
    "E15": ("resMagic", (0.010, 0.025), (-0.010, -0.020)),
    "E16": ("dmgFire", (0.010, 0.030), (-0.010, -0.020)),
    "E17": ("dmgIce", (0.010, 0.030), (-0.010, -0.020)),
    "E18": ("dmgPoison", (0.010, 0.030), (-0.010, -0.020)),
    "E19": ("dmgLight", (0.010, 0.030), (-0.010, -0.020)),
    "E20": ("lifesteal", (0.003, 0.008), (-0.003, -0.007)),
    "E21": ("regen", (0.005, 0.015), (-0.005, -0.010)),
    "E22": ("cdr", (0.010, 0.020), (-0.010, -0.015)),
    "E23": ("dmgRanged", (0.010, 0.030), (-0.010, -0.025)),
    "E24": ("dmgHeavy", (0.020, 0.040), (-0.015, -0.030)),
    "E25": ("dmgShield", (0.020, 0.040), (-0.015, -0.030)),
}
_ALL_E = sorted(ENCHANTS)
ENCHANT_POOLS = {   # rozdz. 14.7
    "weapon": ["E01", "E04", "E05", "E06", "E16", "E17", "E18", "E19", "E20", "E23", "E24", "E25"],
    "helm": ["E03", "E04", "E10", "E11", "E12", "E13", "E14", "E15", "E22"],
    "chest": ["E02", "E03", "E10", "E11", "E12", "E13", "E14", "E15", "E21"],
    "gloves": ["E01", "E04", "E06", "E09", "E24"],
    "legs": ["E02", "E03", "E07", "E10", "E11", "E12", "E13", "E14", "E15"],
    "boots": ["E03", "E06", "E07", "E10", "E11", "E12", "E13", "E14", "E15"],
    "shield": ["E02", "E08", "E09", "E10", "E11", "E12", "E13", "E14", "E15", "E25"],
    "catalyst": ["E01", "E04", "E05", "E16", "E17", "E18", "E19", "E20", "E21", "E22"],
    "neck": [e for e in _ALL_E if e not in ("E08", "E09", "E25")],
    "ring": ["E01", "E03", "E04", "E05", "E06", "E07"] + ["E%02d" % i for i in range(10, 25)],
}

# ------------------------------------------------------------------------------------------------
#  WYGLĄD POSTACI (rozdz. 20.4) - bez wpływu na statystyki
# ------------------------------------------------------------------------------------------------
SKIN_TONES = ["#f6d7c3", "#eec4a6", "#e0ac86", "#c98e66", "#a8714c", "#8a5a3b", "#6b4430", "#4a2f22"]
HAIR_COLORS = ["#1d1a19", "#3b2a20", "#5a3a22", "#7b4a26", "#a0662f", "#c9934b", "#e1c07a", "#efe3c2",
               "#9a9a9a", "#b33a2a", "#3d5f9e", "#6b3f8f",
               "#e4e6ef", "#ff6a2a"]                         # Beta 1.9: z Kolekcji (srebrzysty, ognisty)
HAIR_STYLES = ["Krótkie", "Jeżyk", "Grzywka", "Na bok", "Kucyk", "Długie", "Warkocz", "Kok", "Irokez",
               "Łysy", "Loki", "Kitka wojownika"]
OUTFITS = ["Lniana tunika", "Kaftan podróżny", "Koszula wojownika", "Strój łowcy", "Szata ucznia", "Kurtka kowala",
           "Strój zwiadowcy", "Odzież pielgrzyma",
           "Strój kolekcjonera", "Strój mistrza"]           # Beta 1.9: z Kolekcji
ACCENTS = ["#c0392b", "#2e86de", "#27ae60", "#8e44ad", "#d68910", "#16a085", "#7f8c8d", "#2c3e50",
           "#e7b53e", "#5ccfee"]                             # Beta 1.9: z Kolekcji (złoty, lodowy)
COSMETIC_DEFAULT = dict(skin=2, hairColor=2, hair=0, outfit=0, accent=0)
COSMETIC_EXTRA = dict(bg=0, frame=0)     # Beta 1.9: tło i ramka podglądu postaci (nie są częścią danych pojedynku)

# v3.0 Beta 1.13 (specyfikacja naprawcza, rozdz. E): WŁASNE DUNGEONY - nowa ocena trudności względem profilu
# (fitrpg_rpg_dungeons.py). Stary wzór z Bety 1.11 (XP x sqrt(5 / etapy)) nie jest używany.
CDG_VERSION = 2                     # 2 = Beta 1.13 (walidacja E1, ocena E2/E3); szablony v1 - „wymagają ponownej oceny”
CDG_MAX = 100                       # aktywnych szablonów na profil (usunięte = tombstone do synchronizacji)
CDG_EDITS_PER_DAY = 3               # nowych albo zmienionych szablonów dziennie
CDG_STAGES = (2, 8)                 # etapów w szablonie
CDG_SETS = (1, 5)                   # serii na etap (cardio minutowe i dystans - zawsze 1 odcinek)
CDG_SAME_EX = 2                     # maks. etapów z tym samym ćwiczeniem
CDG_NAME_MAX, CDG_DESC_MAX = 40, 160
CDG_CATS = ["Siła", "Góra", "Nogi", "Core", "Cardio", "Całe ciało", "Mieszany"]
CDG_AMOUNT = {"R": (1, 200, 10, 3), "H": (5, 600, 30, 3), "C": (1, 180, 20, 1), "Ekm": (0.1, 100.0, 3.0, 1),
              "Em": (50, 50000, 1000, 1), "D": (5, 2000, 20, 3)}
CDG_IMPORT_MAX = 8000               # maks. długość kodu / pliku importu (znaki)
# ocena (wartości startowe do kalibracji - nie obniżać bramek bez raportu)
CDG_RECORD_DAYS = 180               # rekordy z tylu ostatnich dni (bez wpisów do weryfikacji)
CDG_SET_W = [1.0, 0.65, 0.45, 0.30, 0.20]        # malejące korzyści kolejnych serii
CDG_GROUP_FATIGUE = [1.0, 0.85, 0.70, 0.60]      # kolejne etapy na tę samą partię (dalej 0,60)
CDG_W = (0.55, 0.30, 0.15)          # objętość, intensywność, czas
CDG_VOLUME_REF = 10.0               # suma obciążeń etapów = 100 pkt objętości
CDG_DURATION_REF_MIN = 60.0         # czas = 100 pkt przy 60 min (z katalogu ćwiczeń, nie z pola twórcy)
CDG_EST_PENALTY = 0.25              # final = raw x (1 - 0,25 x udział etapów szacowanych)
CDG_EST_CAPACITY = 1.5              # brak danych: wzorzec profilu x 1,5 (ostrożnie - dungeon wygląda na łatwiejszy)
CDG_WORK_LOAD = 0.70                # ćwiczenia z ciężarem: założone obciążenie robocze = 70% szacowanego 1RM
CDG_TIER_MIN = [0, 20, 35, 50, 78, 88]          # Brąz, Srebro, Złoto, Diament, Platyna, Elita
CDG_GATE = {4: dict(min=35, stages=4, ex=3, est=0.25, groups=2, share=1.0),
            5: dict(min=50, stages=5, ex=4, est=0.10, groups=3, share=0.50)}
CDG_CAP_BY_MIN = ((20, 2), (35, 3), (50, 4))    # < 20 min maks. Złoto, < 35 Diament, < 50 Platyna
CDG_XP_FULL_MIN = 35.0              # premia XP x min(1, czas / 35 min)
