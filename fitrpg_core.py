#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FitRPG - RDZEŃ LOGIKI (fitrpg_core.py), wersja 1.2 TEST.

Cała logika gry BEZ interfejsu: lista ćwiczeń (nazwy, opisy, reguły trudności, partie mięśni), silnik XP v6, rekordy,
drabina progresu, regularność, zadania, odznaki, dungeony, statystyki, kalendarz, regeneracja mięśni, cofanie wpisów,
migracje danych. Nie importuje Tkintera - ten sam moduł ma działać w aplikacji na komputer (fitrpg.py) i w przyszłej
aplikacji na Androida, a synchronizacja (fitrpg_sync.py) łączy dane obu urządzeń tym samym silnikiem.

Logika jest identyczna jak w wersji 1.1 (poprzednio jeden plik fitrpg.py) - opis systemu XP: patrz niżej i XPC.
"""

# --- opis systemu XP z wersji 1.1 ---
# FitRPG v1.1 - zamień swoje treningi w grę RPG.
#
# Wersja 1.1: krótkie, czytelne nazwy ćwiczeń z opisem wykonania (EXERCISE_INFO - logika liczona dalej z pełnych nazw),
# lepsze wyszukiwanie i sortowanie, klik w zadanie prowadzi do ćwiczenia, licznik zadań, zielona gwiazdka ulubionych,
# wyraźniejsza odznaka platynowa.
# Wersja 1.0 (oficjalna): pełne cofanie wpisów - dowolny wpis z historii (lista lub kalendarz) znika z zapisu bez śladu:
# XP i bonusy za niego, rekordy, progi progresu, odznaki i zadania zaliczone dzięki niemu, ukończenie dungeonu, dzienne
# XP, kalendarz, statystyki i zmęczenie mięśni (Engine.undo_entry).
#
# Interfejs: boczny panel z kartą postaci i nawigacją, karty, paskowane tabele, ciemny motyw (poprzedni wygląd z
# górnym paskiem zakładek: kopia_stary_wyglad/fitrpg.py - ta sama logika i ten sam format danych).
#
# Uruchomienie:   python fitrpg.py
# Wymagania:      Python 3.8+ ze standardowym Tkinterem (Linux: sudo apt install python3-tk).
# Dane:           plik fitrpg_dane.json zapisywany obok programu.
#
# JAK LICZONE JEST XP (skrót, system XP v6 - cztery osobne źródła; parametry w klasie XPC)
#   1. SERIA - realna praca. Możliwości (ile powtórzeń / sekund zrobisz do upadku przy danym ciężarze) szacuje wzorzec
#     dla Twojej płci, wieku, WAGI (masa^0,67, opcjonalnie % tłuszczu i mięśni), połączony z Twoją historią z 90 dni
#     (75. percentyl, pojedynczy wpis ma ograniczony wpływ) i transferem z podobnych ćwiczeń. Poniżej wzorca liczy się
#     wzorzec (niski rekord nie podbija wartości serii), powyżej - Twoje możliwości i premia siły (C/C0)^2.
#     Seria do granicy możliwości jest warta podobnie niezależnie od zakresu powtórzeń; kolejne powtórzenia w serii są
#     warte coraz więcej (SCHODY wg profilu ćwiczenia S/M/H), ponad prognozą rosną wolniej, po 2x prognozy przestają
#     rosnąć. Wartość powtórzenia nigdy nie spada, a jedna seria zawsze daje więcej XP niż ta sama praca rozbita.
#   2. PROGRES - jednorazowe nagrody za kolejne progi możliwości co 5% (drabina 1,05^k, zapisana na zawsze). Pierwsze
#     treningi ćwiczenia ustalają punkt odniesienia; maks. 2 progi dziennie, reszta po potwierdzeniu.
#   3. REKORD - bonus rośnie szybciej niż wielkość poprawy (jedno duże pobicie > kilka małych do tego samego wyniku);
#     mikro-poprawy się nie liczą (ale się sumują), powiązane rekordy jednej serii płacą częściowo (100/35/20/10%).
#   4. CARDIO / CZAS / DYSTANS - osobne modele: kolejne minuty / sekundy bez przerwy są cenniejsze, bardzo długie
#     sesje mają malejącą korzyść; tempo to ograniczona korekta (0,7 + 0,3 x intensywność).
#   * Nowe ćwiczenie nie daje bonusu za odkrycie. Pozostałe: zadania, dungeony, premia za regularność (maks. +20%;
#     dzień treningowy to min. 150 XP z ćwiczeń, do 3 dni regeneracji w tygodniu nie przerywa serii).
#   * Poziom N -> N+1 wymaga 80 x N^1.5 XP, czyli każdy kolejny jest cięższy; pierwsze poziomy wpadają w kilka dni.
#   * XP dzieli się między partie mięśni wg zaangażowania (np. podciąganie: plecy, biceps, przedramiona, barki).
#   * Zakładki: Zadania (dzienne/tygodniowe), Dungeony, Odznaki (brąz-elita), Statystyki, Rekordy, Historia.

import copy
import hashlib
import importlib.util
import json
import logging
import math
import os
import random
import re
import shutil
import sys
import time
import unicodedata
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

APP_VERSION = "3.0"
APP_VERSION_NAME = "3.0"   # nazwa wersji w tytule okna, panelu bocznym i w aplikacji na telefon
MAX_PROFILES = 3                   # v2.2: limit profili (telefon i komputer) - przygotowanie pod wersję Pro
NOTES_MAX = 20000                  # v2.2: maks. długość notatnika profilu (znaki)
GREEN = "#4fd88a"            # kolor komunikatu o wykonanym zadaniu (paleta interfejsu: fitrpg.py)
APP_TITLE = f"FitRPG v{APP_VERSION_NAME} - trening jako gra RPG (telefon + komputer)"
BASE_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "fitrpg_dane.json"
RES_DIR = Path(getattr(sys, "_MEIPASS", BASE_DIR))      # zasoby (ikona) - w pliku .exe rozpakowane do _MEIPASS
ICON_ICO, ICON_PNG = RES_DIR / "fitrpg.ico", RES_DIR / "fitrpg_ikona.png"

# --------------------------------------------------------------------------------------
#  LISTA ĆWICZEŃ
# --------------------------------------------------------------------------------------
EXERCISE_TEXT = r'''
### Klatka piersiowa (Siłownia / Wolne ciężary / Maszyny)
1. Wyciskanie sztangi na ławce płaskiej
2. Wyciskanie sztangi na ławce dodatniej
3. Wyciskanie sztangi na ławce ujemnej
4. Wyciskanie sztangi wąskim chwytem
5. Wyciskanie sztangi na suwnicy Smitha (ławka płaska)
6. Wyciskanie sztangi na suwnicy Smitha (ławka dodatnia)
7. Wyciskanie hantli na ławce płaskiej
8. Wyciskanie hantli na ławce dodatniej
9. Wyciskanie hantli na ławce ujemnej
10. Wyciskanie hantli chwytem neutralnym (młotkowym) na ławce
11. Wyciskanie hantli jednorącz na ławce płaskiej
12. Wyciskanie hantli na podłodze (Floor Press)
13. Wyciskanie sztangi na podłodze (Floor Press)
14. Wyciskanie gilotynowe sztangą
15. Rozpiętki z hantlami na ławce płaskiej
16. Rozpiętki z hantlami na ławce dodatniej
17. Rozpiętki na maszynie (Butterfly / Pec Deck)
18. Rozpiętki na bramie z linkami wyciągu górnego
19. Rozpiętki na bramie z linkami wyciągu dolnego
20. Wyciskanie na maszynie siedząc (Chest Press)
21. Wyciskanie na maszynie typu Hammer Strength (ławka dodatnia)
22. Wyciskanie półsztangi (Landmine Press) oburącz stojąc
23. Wyciskanie półsztangi (Landmine Press) jednorącz klęcząc
24. Przenoszenie hantla za głowę leżąc na ławce (Pullover)
25. Svend Press (ściskanie talerza przed sobą stojąc)

### Klatka piersiowa (Dom / Park / Kalistenika)
26. Pompki klasyczne (opcjonalnie z obciążeniem)
27. Pompki szerokie
28. Pompki wąskie (diamentowe)
29. Pompki z nogami na podwyższeniu (Decline Push-ups)
30. Pompki z rękami na podwyższeniu (Incline Push-ups)
31. Pompki na poręczach (Dipy, opcjonalnie z obciążeniem)
33. Pompki na kółkach gimnastycznych
34. Rozpiętki na kółkach gimnastycznych
35. Pompki łucznicze (Archer Push-ups)
36. Pompki na jednej ręce
37. Pompki z klaśnięciem (eksplozywne)
38. Pompki typu Pseudo Planche
39. Pompki hinduskie (Dive Bombers)
40. Pompki z gumą oporową na plecach
41. Pompki na uchwytach (Push-up bars) dla głębszego zejścia
42. Pompki z pauzą na dole (2-3 sekundy)
43. Pompki wolne ekscentryczne (negatywy)
44. Pompki na pięściach

### Plecy (Siłownia / Wolne ciężary / Maszyny)
46. Martwy ciąg klasyczny
47. Martwy ciąg sumo
48. Martwy ciąg z deficytu (stojąc na podwyższeniu)
49. Martwy ciąg z podwyższenia (Rack Pulls)
50. Martwy ciąg z użyciem Trap Bara (sztangi heksagonalnej)
51. Wiosłowanie sztangą w opadzie tułowia (nachwyt)
52. Wiosłowanie sztangą w opadzie tułowia (podchwyt - Yates Row)
53. Wiosłowanie sztangą Pendlay (z odkładaniem na podłogę)
54. Wiosłowanie półsztangą (T-Bar Row)
55. Wiosłowanie hantlem w oparciu o ławkę (jednorącz)
56. Wiosłowanie dwoma hantlami w opadzie tułowia
57. Wiosłowanie hantlami leżąc na ławce dodatniej (Seal Row)
58. Wiosłowanie sztangą leżąc na wysokiej ławce (Seal Row)
59. Ściąganie drążka wyciągu górnego do klatki (szeroki nachwyt)
60. Ściąganie drążka wyciągu górnego (wąski podchwyt)
61. Ściąganie drążka wyciągu górnego (chwyt neutralny - trójkąt)
62. Ściąganie drążka wyciągu górnego jednorącz
63. Narciarz (ściąganie linki wyciągu górnego na prostych rękach)
64. Przyciąganie linki wyciągu dolnego siedząc (chwyt neutralny)
65. Przyciąganie linki wyciągu dolnego siedząc (szeroki drążek)
66. Wiosłowanie na maszynie typu Hammer Strength
67. Wiosłowanie na maszynie siedząc z oparciem na klatkę piersiową
68. Szrugsy ze sztangą z przodu
69. Szrugsy ze sztangą z tyłu
70. Szrugsy z hantlami stojąc
71. Szrugsy z hantlami siedząc
72. Dzień dobry ze sztangą (Good Mornings)
73. Wyprosty tułowia na ławce rzymskiej (Hyperextensions)
74. Wyprosty tułowia na ławce rzymskiej z talerzem

### Plecy (Dom / Park / Kalistenika)
75. Podciąganie na drążku (klasyczny nachwyt, opcjonalnie z obciążeniem)
76. Podciąganie na drążku (szeroki nachwyt)
77. Podciąganie na drążku (podchwyt - Chin-ups)
78. Podciąganie na drążku (wąski podchwyt)
79. Podciąganie na drążku (chwyt neutralny)
80. Podciąganie na drążku chwytem mieszanym
82. Podciąganie z gumą oporową
83. Podciąganie negatywne (wolne opuszczanie)
84. Podciąganie izometryczne (trzymanie brody nad drążkiem na czas)
85. Podciąganie łucznicze (Archer Pull-ups)
86. Podciąganie do mostka (Chest-to-bar)
87. Podciąganie L-sit (z nogami w kącie prostym)
88. Podciąganie australijskie (wiosłowanie pod niskim drążkiem / stołem)
89. Podciąganie australijskie podchwytem
90. Podciąganie australijskie z nogami na podwyższeniu
91. Wiosłowanie na kółkach gimnastycznych
92. Podciąganie na kółkach gimnastycznych
93. Podciąganie na ręczniku przewieszonym przez drążek
94. Superman (unoszenie tułowia i nóg leżąc na brzuchu)
95. Wiosłowanie z gumą oporową siedząc
96. Ściąganie gumy oporowej zaczepionej wysoko (imitacja wyciągu)
97. Wejście siłowe na drążek (Muscle-up)
98. Wejście siłowe na kółkach gimnastycznych (Ring Muscle-up)

### Barki (Siłownia / Wolne ciężary / Maszyny)
99. Wyciskanie żołnierskie sztangą stojąc (OHP)
100. Wyciskanie sztangi siedząc
101. Wyciskanie sztangi zza karku
102. Push Press (wyciskanie sztangi z wybiciem z nóg)
103. Wyciskanie hantli stojąc
104. Wyciskanie hantli siedząc
105. Wyciskanie hantli jednorącz stojąc
106. Arnoldki (wyciskanie hantli z rotacją nadgarstków)
107. Wyciskanie na maszynie siedząc (Shoulder Press)
108. Wyciskanie na suwnicy Smitha siedząc
109. Wznosy hantli bokiem stojąc
110. Wznosy hantli bokiem siedząc
111. Wznosy hantla bokiem jednorącz w oparciu o ławkę skośną
112. Wznosy linki wyciągu dolnego bokiem jednorącz
113. Wznosy ramion bokiem na maszynie (Lateral Raise Machine)
114. Wznosy hantli w przód stojąc (naprzemiennie)
115. Wznosy sztangi w przód stojąc
116. Wznosy talerza w przód (kierownica)
117. Wznosy linki wyciągu dolnego w przód
118. Podciąganie sztangi wzdłuż tułowia (szeroki chwyt)
119. Podciąganie hantli wzdłuż tułowia
120. Odwrotne rozpiętki z hantlami w opadzie tułowia (tył barku)
121. Odwrotne rozpiętki leżąc przodem na ławce dodatniej
122. Odwrotne rozpiętki na maszynie (Reverse Pec Deck)
123. Przyciąganie linki wyciągu górnego do twarzy (Face Pull)
124. Krzyżowanie linek wyciągu górnego w tył stojąc
125. Wyciskanie kettlebella jednorącz (Military Press)
126. Wyciskanie kettlebella do góry dnem (Bottoms-up Press)

### Barki (Dom / Park / Kalistenika)
127. Pompki w pozycji psa z głową w dół (Pike Push-ups)
128. Pompki Pike z nogami na podwyższeniu (krzesło / ławka)
129. Pompki w staniu na rękach przy ścianie (Wall Handstand Push-ups)
130. Pompki w staniu na rękach wolnostojące (HSPU)
131. Negatywy pompek w staniu na rękach przy ścianie
132. Stanie na rękach przy ścianie na czas (Wall Handstand Hold)
133. Wchodzenie po ścianie do stania na rękach (Wall Walks)
134. Wznosy bokiem z gumą oporową
135. Wznosy w przód z gumą oporową
136. Wyciskanie gumy oporowej nad głowę stojąc
137. Face Pull z gumą oporową
138. Odwrotne rozpiętki na kółkach gimnastycznych (Ring Face Pulls / Y-flies)
139. Pompki szczupakowe na poręczach

### Biceps (Siłownia / Wolne ciężary / Maszyny)
141. Uginanie ramion ze sztangą prostą stojąc
142. Uginanie ramion ze sztangą łamaną (EZ) stojąc
143. Uginanie ramion ze sztangą na modlitewniku
144. Uginanie ramion ze sztangą w oparciu plecami o ścianę (Strict Curl)
145. Uginanie ramion z hantlami stojąc (z supinacją)
146. Uginanie ramion z hantlami siedząc na ławce skośnej
147. Uginanie ramion z hantlami chwytem młotkowym (Hammer Curls)
148. Uginanie ramion z hantlami chwytem młotkowym w poprzek tułowia (Cross-body)
149. Uginanie ramienia z hantlem w oparciu o udo (Concentration Curl)
150. Uginanie ramion z hantlami leżąc przodem na ławce dodatniej (Spider Curls)
151. Uginanie ramion z drążkiem wyciągu dolnego stojąc
152. Uginanie ramion ze sznurem wyciągu dolnego (chwyt młotkowy)
153. Uginanie ramienia na wyciągu dolnym stojąc tyłem do maszyny (Bayesian Curl)
154. Uginanie ramion z linkami wyciągu górnego stojąc na środku bramy (podwójny biceps)
155. Uginanie ramion na maszynie (Bicep Curl Machine)
156. Uginanie ramion ze sztangą nachwytem (Reverse Curls)
157. Uginanie ramion z hantlami (Zottman Curls)

### Biceps (Dom / Park / Kalistenika)
158. Podciąganie podchwytem z koncentracją na biceps (wąsko)
159. Uginanie ramion na kółkach gimnastycznych (Ring Bicep Curls)
160. Uginanie ramion na niskim drążku (Pelican Curls / Body Curls)
161. Uginanie ramion z gumą oporową stojąc
162. Uginanie ramion z gumą oporową chwytem młotkowym
164. Uginanie izometryczne z ręcznikiem (opór własny)

### Triceps (Siłownia / Wolne ciężary / Maszyny)
165. Wyciskanie francuskie sztangą łamaną leżąc na ławce
166. Wyciskanie francuskie sztangą prostą leżąc za głowę
167. Wyciskanie francuskie hantlami leżąc na ławce (chwyt neutralny)
168. Wyciskanie francuskie hantlem oburącz siedząc
169. Wyciskanie francuskie hantlem jednorącz siedząc
170. Prostowanie ramion ze sznurem wyciągu górnego stojąc
171. Prostowanie ramion z drążkiem prostym wyciągu górnego stojąc
172. Prostowanie ramion z drążkiem łamanym (V-bar) wyciągu górnego
173. Prostowanie ramion na wyciągu górnym podchwytem
174. Prostowanie ramienia na wyciągu górnym jednorącz (bez uchwytu)
175. Prostowanie ramienia z linką wyciągu górnego nad głową
176. Prostowanie ramienia z hantlem w opadzie tułowia (Kickbacks)
177. Prostowanie ramienia z linką wyciągu dolnego w opadzie tułowia
178. Wyciskanie w dół na maszynie siedząc (Dip Machine)
179. JM Press (hybryda wyciskania wąskiego i francuskiego ze sztangą)
180. Tate Press (wyciskanie hantli do środka klatki leżąc)

### Triceps (Dom / Park / Kalistenika)
181. Pompki wąskie (ręce na szerokość barków, łokcie przy ciele)
184. Pompki na ławce / krześle tyłem (Bench Dips)
185. Pompki na ławce tyłem z nogami na podwyższeniu
186. Prostowanie ramion z oparciem o ścianę lub niski drążek (Bodyweight Skullcrushers)
187. Prostowanie ramion na kółkach gimnastycznych (Ring Skullcrushers)
188. Pompki tygrysie (Tiger Bend Push-ups - przejście z przedramion do podporu)
189. Prostowanie ramion z gumą oporową zaczepioną o drążek
190. Prostowanie ramion z gumą oporową za głową

### Przedramiona i chwyt (Siłownia / Dom / Park)
191. Uginanie nadgarstków ze sztangą podchwytem siedząc
192. Uginanie nadgarstków ze sztangą nachwytem siedząc
193. Uginanie nadgarstków z hantlem jednorącz
194. Spacer farmera z hantlami lub kettlebellami (na czas / dystans)
195. Spacer farmera z talerzami trzymanymi szczypcowo (Pinch Grip)
196. Zwis na drążku oburącz na czas (Dead Hang)
197. Zwis na drążku jednorącz na czas
198. Zwis na drążku na grubym uchwycie (Fat Gripz)
199. Nawijanie ciężarka na drążek (Wrist Roller)
200. Ściskanie ściskaczy do dłoni (Hand Grippers)

### Nogi – Czworogłowe i Pośladki (Siłownia / Wolne ciężary / Maszyny)
201. Przysiad ze sztangą na plecach (High Bar)
202. Przysiad ze sztangą na plecach (Low Bar)
203. Przysiad przedni ze sztangą (Front Squat)
204. Przysiad ze sztangą do skrzyni / ławki (Box Squat)
205. Przysiad ze sztangą z pauzą na dole
206. Przysiad kielichowy z hantlem lub kettlebellem (Goblet Squat)
207. Przysiad na suwnicy Smitha
208. Przysiad na maszynie Hack Squat
209. Przysiad na maszynie Pendulum Squat
210. Wypychanie nóg na suwnicy (Leg Press) – stopy nisko
211. Wypychanie nóg na suwnicy (Leg Press) – stopy wysoko i szeroko
212. Wypychanie nóg na suwnicy jednonóż
213. Wyprosty nóg na maszynie siedząc (Leg Extensions)
214. Wyprosty nóg na maszynie jednonóż
215. Wykroki chodzone ze sztangą
216. Wykroki chodzone z hantlami
217. Zakroki ze sztangą w miejscu
220. Przysiad bułgarski ze sztangą
221. Przysiad bułgarski na suwnicy Smitha
223. Hip Thrust ze sztangą na ławce
224. Hip Thrust na maszynie
225. Odwodzenie nogi w tył na wyciągu dolnym (Cable Kickbacks)
226. Odwodzenie nóg na maszynie siedząc (Abductor)
227. Przywodzenie nóg na maszynie siedząc (Adductor)
228. Przysiad Sissy na maszynie (Sissy Squat Machine)

### Nogi – Dwugłowe uda (Siłownia / Wolne ciężary / Maszyny)
229. Rumuński martwy ciąg ze sztangą (RDL)
230. Rumuński martwy ciąg z hantlami
231. Rumuński martwy ciąg jednonóż z hantlem (Single-leg RDL)
232. Martwy ciąg na prostych nogach (Stiff-Legged Deadlift)
233. Uginanie nóg leżąc na maszynie (Lying Leg Curls)
234. Uginanie nóg siedząc na maszynie (Seated Leg Curls)
235. Uginanie nogi stojąc na maszynie (Standing Leg Curls)
236. Uginanie nóg z hantlem trzymanym między stopami leżąc na ławce
237. Glute-Ham Raise (GHR) na dedykowanej ławce

### Nogi (Dom / Park / Kalistenika)
238. Przysiady klasyczne (Air Squats, opcjonalnie z obciążeniem)
239. Przysiady z wyskokiem (Jump Squats)
240. Przysiady sumo (szeroki rozstaw stóp)
241. Przysiady wąskie
242. Przysiady z pauzą na dole
243. Przysiady na jednej nodze (Pistol Squats)
244. Przysiady na jednej nodze do krzesła / ławki
245. Przysiady krewetkowe (Shrimp Squats)
246. Przysiady kozackie (Cossack Squats)
247. Przysiad Sissy bez maszyny (Sissy Squats)
248. Krzesełko przy ścianie na czas (Wall Sit)
249. Wykroki w miejscu (z hantlami lub bez)
250. Wykroki z przeskokiem (Jumping Lunges)
251. Zakroki w miejscu (z hantlami lub bez)
252. Przysiad bułgarski (z hantlami lub bez)
253. Wskoki na skrzynię / ławkę (Box Jumps)
254. Wchodzenie na skrzynię / ławkę (Step-ups, z hantlami lub bez)
255. Mostek biodrowy na podłodze (Glute Bridge)
256. Mostek biodrowy na jednej nodze (Single-leg Glute Bridge)
257. Mostek biodrowy z nogami na podwyższeniu
258. Opady nordyckie (Nordic Hamstring Curls)
259. Przyciąganie pięt do pośladków leżąc na śliskiej podłodze (Slider Leg Curls)

### Łydki (Siłownia / Dom / Park)
261. Wspięcia na palce stojąc na maszynie
262. Wspięcia na palce stojąc ze sztangą
263. Wspięcia na palce stojąc na suwnicy Smitha
264. Wspięcia na palce siedząc na maszynie
265. Wspięcia na palce na suwnicy do wypychania nóg (Calf Press)
266. Wspięcia na palce na podwyższeniu (schodek / krawężnik) obunóż
267. Wspięcia na palce na jednej nodze na podwyższeniu (z hantlem lub bez)
268. Wspięcia na palce typu "ośle wspięcia" (Donkey Calf Raises)
269. Podnoszenie palców stóp do góry (Tibialis Raises - mięsień piszczelowy przedni)

### Brzuch i Core (Siłownia / Wolne ciężary / Maszyny)
270. Allachy (skłony tułowia ze sznurem wyciągu górnego klęcząc)
271. Skłony tułowia na maszynie siedząc (Ab Crunch Machine)
272. Unoszenie nóg w zwisie na drążku (do poziomu)
273. Unoszenie nóg w zwisie na drążku do samego drążka (Toes-to-bar)
274. Unoszenie kolan w zwisie na drążku
275. Unoszenie nóg w podporze na poręczach (Kapitan Morgan)
276. Kółko gimnastyczne (Ab Wheel Rollouts) z kolan
277. Kółko gimnastyczne (Ab Wheel Rollouts) ze stóp
278. Pallof Press (wypychanie linki wyciągu przed klatkę stojąc bokiem)
279. Drwal na wyciągu górnym (Cable Woodchoppers)
280. Skłony boczne z hantlem stojąc (Side Bends)
281. Skłony boczne na ławce rzymskiej
282. Brzuszki na ławce skośnej w dół
283. Brzuszki z talerzem trzymanym na klatce piersiowej lub za głową
284. Wyciskanie sztangi jednorącz z rotacją (Landmine 180s / Russian Twist ze sztangą)

### Brzuch i Core (Dom / Park / Kalistenika)
285. Deska klasyczna na przedramionach (Plank) na czas
286. Deska w podporze na dłoniach (High Plank) na czas
287. Deska bokiem (Side Plank) na czas
288. Deska z naprzemiennym unoszeniem rąk i nóg
289. Deska RKC (maksymalne spięcie wszystkich mięśni)
290. Sylwetka gimnastyczna (Hollow Body Hold) na czas
291. Kołyska w pozycji Hollow Body (Hollow Body Rocks)
292. L-sit na podłodze / paraletkach na czas
293. L-sit w zwisie na drążku na czas
294. Wycieraczki w zwisie na drążku (Windshield Wipers)
295. Wycieraczki leżąc na plecach
296. Smocza flaga (Dragon Flag)
297. Brzuszki klasyczne (Crunches)
298. Pełne brzuszki (Sit-ups)
299. Scyzoryki (V-ups)
300. Scyzoryki naprzemienne (jedna ręka do przeciwnej nogi)
301. Rowerek (Bicycle Crunches)
302. Skręty rosyjskie (Russian Twists) bez obciążenia lub z ciężarem
303. Nożyce pionowe leżąc na plecach
304. Nożyce poziome leżąc na plecach
305. Martwy robak (Dead Bug)
306. Ptaszek-piesek (Bird Dog)
307. Wspinaczka górska (Mountain Climbers)
308. Wspinaczka górska po skosie (kolano do przeciwnego łokcia)
309. Próżnia brzuszna (Stomach Vacuum) na czas
310. Spacer farmera z jednym hantlem / walizką (Suitcase Carry)

### Całe ciało / Dynamiczne / Kondycyjne (Siłownia / Dom / Park)
311. Padnij-powstań (Burpees)
312. Burpees z pompką i wyskokiem
313. Burpees z przeskakiwaniem nad sztangą / skrzynią
314. Thrusters (przysiad przedni + wyciśnięcie sztangi nad głowę)
315. Thrusters z hantlami lub kettlebellami
316. Zarzut sztangi (Power Clean)
317. Zarzut i podrzut sztangi (Clean and Jerk)
318. Rwanie sztangi (Snatch)
319. Wymachy kettlebellem oburącz (Kettlebell Swing)
320. Wymachy kettlebellem jednorącz
321. Tureckie wstawanie z kettlebellem lub hantlem (Turkish Get-up)
322. Man Makers (pompka na hantlach + wiosłowanie + zarzut + wyciśnięcie)
323. Uderzenia linami treningowymi (Battle Ropes) na czas
324. Rzuty piłką lekarską o ziemię (Medicine Ball Slams)
325. Rzuty piłką lekarską o ścianę (Wall Balls)
326. Pchanie sanek treningowych (Sled Push) na dystans / czas
327. Ciągnięcie sanek treningowych (Sled Pull) na dystans / czas
328. Przerzucanie opony (Tire Flips)
329. Uderzenia młotem w oponę
330. Skakanie na skakance (na czas / liczbę skoków)
331. Podwójne skoki na skakance (Double Unders)
332. Pajacyki (Jumping Jacks)
333. Bieg w miejscu z wysokim unoszeniem kolan (High Knees)
334. Niedźwiedzi chód (Bear Crawl) na dystans / czas
335. Chód kraba (Crab Walk) na dystans / czas
336. Sprinty na 50m / 100m / 200m (mierzone czasem)
337. Wbiegnięcia po schodach / pod górkę (mierzone czasem / seriami)
338. Ergometr wioślarski (dystans w metrach / czas)
339. Rower powietrzny (Air Bike / Assault Bike – kalorie / czas)
340. Narciarz (SkiErg – dystans w metrach / czas)

### Kondycja – bieganie, rower, pływanie i inne (Dom / Park / Siłownia)
341. Bieganie (dystans i czas)
342. Bieg interwałowy / HIIT na bieżni lub w terenie (dystans i czas)
343. Bieg terenowy / trail running (dystans i czas)
344. Bieżnia mechaniczna (dystans i czas)
345. Marsz / szybki marsz (dystans i czas)
346. Nordic walking (dystans i czas)
347. Wędrówka górska / hiking (dystans i czas)
348. Jazda na rowerze szosowym / miejskim (dystans i czas)
349. Jazda na rowerze górskim MTB (dystans i czas)
350. Rower stacjonarny / spinning (dystans i czas)
351. Pływanie (dystans i czas)
352. Orbitrek (dystans i czas)
353. Rolki / łyżworolki (dystans i czas)
354. Maszyna schodowa (Stepper / StairMaster) na czas
355. Trening interwałowy Tabata / HIIT na czas
356. Aerobik / taniec na czas
357. Gra zespołowa (piłka nożna, koszykówka, siatkówka) na czas
358. Boks / sztuki walki - trening na worku na czas
'''

# --------------------------------------------------------------------------------------
#  REGUŁY TRUDNOŚCI ĆWICZEŃ  (pierwsza pasująca reguła wygrywa)
#   L(wzorzec, r, D, poziom)         ciężar zewnętrzny; r = wzorcowe 1RM / masa ciała (ref. 80 kg, mężczyzna,
#                                    "średnio zaawansowany"; dla hantli = na jedną hantlę)
#   B(wzorzec, f, Rref, D, poziom)   własna masa; f = ułamek masy ciała w ruchu, Rref = ile powt. w jednej
#                                    serii do upadku robi średnio zaawansowany mężczyzna
#   H(wzorzec, T, D, poziom, bwe)    utrzymanie; T = wzorcowy czas [s]; bwe = jak mocno czas zależy od masy ciała
#                                    (1 = zwis: 2x cięższy trzyma ~2x krócej, 0 = nie zależy)
#   Dd(wzorzec, dref, wref, D, poz, vref)  dystans; dref [m], wref = wzorcowy ciężar jako ułamek masy ciała
#                                    (0 = bez ciężaru), vref = wzorcowe tempo [m/s] (0 = ignoruj czas)
#   C(wzorzec, cw, D, poziom)        cardio na czas; cw = intensywność na minutę
#   D = trudność techniczna / zaangażowanie mięśni / układu nerwowego
# --------------------------------------------------------------------------------------
REP_JOIN, REP_POW = 15.0, 2.5   # do 15 powt. krzywa Epleya, dalej potęgowa (wytrzymałość nie przekłada się 1:1 na siłę)


def reps_at(I):
    """Ile powtórzeń do upadku przy ciężarze I (ułamek maksymalnego ciężaru na 1 powtórzenie)."""
    I, ij = max(I, 1e-3), 30.0 / (30.0 + REP_JOIN)
    return max(0.0, 30.0 * (1.0 / I - 1.0)) if I >= ij else REP_JOIN * (ij / I) ** REP_POW


def rep_intensity(R):
    """Odwrotność reps_at: przy jakim ułamku 1RM wykonasz R powtórzeń do upadku."""
    R = max(R, 0.0)
    return 30.0 / (30.0 + R) if R <= REP_JOIN else 30.0 / (30.0 + REP_JOIN) * (REP_JOIN / R) ** (1.0 / REP_POW)


def L(p, r, D, lvl=2):
    return dict(pat=re.compile(p), mode="R", f=0.0, r=r, rref=0, D=D, lvl=lvl)


def B(p, f, rref, D, lvl=2):
    return dict(pat=re.compile(p), mode="R", f=f, r=f / rep_intensity(rref), rref=rref, D=D, lvl=lvl)


def H(p, T, D, lvl=2, bwe=.3):
    return dict(pat=re.compile(p), mode="H", tref=T, D=D, lvl=lvl, bwe=bwe)


def Dd(p, dref, wref, D, lvl=2, vref=0.0):
    return dict(pat=re.compile(p), mode="D", dref=dref, wref=wref, vref=vref, D=D, lvl=lvl)


def C(p, cw, D, lvl=2):
    return dict(pat=re.compile(p), mode="C", cw=cw, D=D, lvl=lvl)


def E(p, cw, vref, D, lvl=2, dunit="km", stds=()):
    """Wytrzymałość: czas + dystans. cw = intensywność/min, vref = wzorcowe tempo [m/s]."""
    return dict(pat=re.compile(p), mode="E", cw=cw, vref=vref, D=D, lvl=lvl, dunit=dunit, stds=stds)


RULES = [
    # ---- kondycja z dystansem i czasem (na początku, aby nie kolidowały z regułami ogólnymi)
    E(r"bieg interwałowy", 1.8, 3.3, 1.1, 3), E(r"trail running", 1.6, 2.5, 1.1, 3),
    E(r"bieżnia mechaniczna", 1.4, 2.8, 1.0, 2, "km", (1000, 3000, 5000, 10000, 21097, 42195)),
    E(r"^bieganie", 1.5, 2.8, 1.0, 2, "km", (1000, 3000, 5000, 10000, 21097, 42195)),
    E(r"marsz", .6, 1.5, .8, 1), E(r"nordic walking", .75, 1.6, .8, 1), E(r"wędrówka górska", .8, 1.2, .9, 2),
    E(r"rowerze szosowym", 1.0, 7.0, .9, 2, "km", (10000, 20000, 40000, 100000)),
    E(r"rowerze górskim", 1.2, 5.0, 1.0, 2), E(r"rower stacjonarny", 1.0, 6.5, .9, 1),
    E(r"pływanie", 1.7, .6, 1.1, 2, "m", (100, 200, 400, 800, 1500)),
    E(r"orbitrek", 1.1, 2.5, .9, 1), E(r"rolki", 1.0, 5.0, .9, 2),
    C(r"maszyna schodowa", 1.7, 1.0, 2), C(r"tabata", 2.0, 1.1, 3), C(r"aerobik", 1.2, .9, 1),
    C(r"gra zespołowa", 1.4, 1.0, 2), C(r"worku", 1.8, 1.0, 2),
    # ---- reguły szczegółowe, które muszą wyprzedzać ogólne
    B(r"odwrotne rozpiętki na kółkach", .5, 15, 1.0), L(r"odwrotne rozpiętki z hantlami", .12, 0.95),
    L(r"reverse pec deck", .5, 0.95, 1), L(r"cable kickbacks", .25, .85, 1), B(r"bicycle", .35, 40, .8, 1),
    # ---- gumy oporowe (przed regułami ogólnymi)
    B(r"face pull z gumą", .3, 20, .85, 1), B(r"wznosy.*z gumą", .2, 20, .75, 1),
    B(r"gumy oporowej nad głowę", .3, 20, .85, 1), B(r"uginanie ramion z gumą", .2, 20, .75, 1),
    B(r"prostowanie ramion z gumą", .2, 20, .75, 1), B(r"wiosłowanie z gumą", .3, 20, .8, 1),
    B(r"ściąganie gumy", .3, 20, .8, 1), B(r"podciąganie z gumą", .7, 12, 1.1, 2),
    # ---- klatka: sztanga / hantle / maszyny
    L(r"smitha.*płask", 1.15, 1.15), L(r"smitha.*dodatni", .95, 1.1), L(r"gilotyn", .55, 1.2, 3),
    L(r"sztangi wąskim chwytem", 1.05, 1.2), L(r"sztangi na podłodze", 1.0, 1.2),
    L(r"sztangi na ławce dodatniej", 1.0, 1.25), L(r"sztangi na ławce ujemnej", 1.3, 1.25, 3),
    L(r"sztangi na ławce płaskiej", 1.25, 1.35), L(r"hantli na podłodze", .4, 1.1),
    L(r"hantli jednorącz na ławce", .45, 1.15), L(r"hantli.*dodatniej", .4, 1.15),
    L(r"hantli.*ujemnej", .45, 1.15), L(r"hantli chwytem neutralnym", .42, 1.15),
    L(r"hantli na ławce płaskiej", .45, 1.2),
    L(r"rozpiętki z hantlami na ławce dodatniej", .17, .8), L(r"rozpiętki z hantlami", .19, .8),
    L(r"pec deck", .7, .8, 1), L(r"rozpiętki na bramie", .3, .8),
    L(r"hammer strength \(ławka", 1.1, .95, 1), L(r"chest press", 1.0, .9, 1),
    L(r"landmine 180", .3, 1.1), L(r"landmine press\) jednorącz", .3, 1.0),
    L(r"landmine press", .6, 1.1), L(r"pullover", .45, .9), L(r"svend", .15, 0.95, 1),
    # ---- klatka: kalistenika
    B(r"jednej ręce", .9, 3, 1.9, 4), B(r"szczupakowe", .8, 8, 1.5, 3), B(r"klaśnięciem", .64, 20, 1.3, 3),
    B(r"archer push", .75, 12, 1.4, 3), B(r"pseudo planche", .7, 15, 1.3, 3), B(r"hinduskie", .64 * .94, 20, 1.1),
    B(r"rozpiętki na kółkach", .6, 8, 1.4, 3), B(r"pompki na kółkach", .64, 20, 1.15),
    B(r"pompki z gumą", .64, 25, 1.05), B(r"push-up bars", .64, 25, 1.0, 1),
    B(r"pompki z pauzą", .64, 20, 1.1), B(r"pompki wolne ekscentryczne", .64, 14, 1.1),
    B(r"na pięściach", .64, 28, 1.0),
   B(r"pompki na poręczach", .95, 15, 1.2),
    B(r"decline push", .72, 24, 1.05), B(r"incline push", .5, 40, .9, 1), B(r"diamentowe", .64, 22, 1.05),
    B(r"pompki wąskie", .64, 26, 1.0, 1), B(r"pompki szerokie", .64, 26, 1.0, 1),
    B(r"pompki klasyczne", .64, 30, 1.0, 1),
    # ---- plecy: sztanga / maszyny
    L(r"rumuński martwy ciąg jednonóż", .35, 1.15, 3), L(r"rumuński martwy ciąg z hantlami", .55, 1.15),
    L(r"rumuński martwy ciąg ze sztangą", 1.4, 1.3), L(r"na prostych nogach", 1.3, 1.25, 3),
    L(r"martwy ciąg sumo", 1.9, 1.45, 3), L(r"martwy ciąg z deficytu", 1.6, 1.45, 3),
    L(r"rack pulls", 2.1, 1.3), L(r"trap bar", 1.9, 1.35), L(r"martwy ciąg klasyczny", 1.75, 1.5, 3),
    L(r"yates", 1.05, 1.25, 3), L(r"pendlay", 1.0, 1.25, 3), L(r"sztangą w opadzie tułowia", 1.1, 1.25, 3),
    L(r"t-bar", 1.0, 1.15), L(r"hantlem w oparciu o ławkę", .55, 1.1), L(r"dwoma hantlami w opadzie", .5, 1.15),
    L(r"hantlami leżąc na ławce dodatniej \(seal", .4, 1.05), L(r"sztangą leżąc na wysokiej", .95, 1.1),
    L(r"ściąganie drążka wyciągu górnego do klatki", .95, 1.0, 1), L(r"wyciągu górnego \(wąski podchwyt", 1.0, 1.0, 1),
    L(r"trójkąt", 1.0, 1.0, 1), L(r"wyciągu górnego jednorącz", .5, .95), L(r"narciarz \(ściąganie", .45, .85, 1),
    L(r"wyciągu dolnego siedząc", 1.0, 1.0, 1), L(r"wiosłowanie na maszynie", 1.0, 1.0, 1),
    L(r"szrugsy ze sztangą", 1.5, .85, 1), L(r"szrugsy z hantlami", .7, .85, 1), L(r"dzień dobry", .8, 1.15, 3),
    B(r"rzymskiej z talerzem", .4, 20, .95), B(r"wyprosty tułowia na ławce rzymskiej", .4, 25, .9, 1),
    # ---- plecy: kalistenika
    B(r"ring muscle-up", 1.0, 1, 2.6, 4), B(r"muscle-up", 1.0, 2, 2.4, 4),
    B(r"łucznicze \(archer pull", 1.0, 4, 1.7, 4), B(r"do mostka", 1.0, 5, 1.5, 3),
    B(r"podciąganie l-sit", 1.0, 5, 1.6, 3), B(r"na ręczniku", 1.0, 5, 1.5, 3),
    B(r"podciąganie na kółkach", 1.0, 8, 1.3, 3), B(r"wiosłowanie na kółkach", .65, 18, 1.05),
    B(r"australijskie z nogami", .7, 20, 1.0), B(r"australijskie", .6, 25, .95, 1),
   H(r"podciąganie izometryczne", 30, 1.2, 3, .8),
    B(r"podciąganie negatywne", 1.0, 8, 1.1), B(r"podciąganie na drążku \(szeroki", 1.0, 8, 1.15, 3),
    B(r"podciąganie na drążku \(podchwyt", 1.0, 12, 1.1), B(r"podciąganie na drążku \(wąski", 1.0, 11, 1.1),
    B(r"podciąganie na drążku \(chwyt neutralny", 1.0, 11, 1.1), B(r"chwytem mieszanym", 1.0, 10, 1.15),
    B(r"podciąganie na drążku \(klasyczny", 1.0, 10, 1.15), B(r"podciąganie podchwytem z koncentracją", 1.0, 10, 1.2),
    B(r"superman", .3, 25, .8, 1),
    # ---- barki
    L(r"żołnierskie", .8, 1.3), L(r"sztangi siedząc", .75, 1.2), L(r"zza karku", .6, 1.2, 3),
    L(r"push press", 1.0, 1.4, 3), L(r"hantli jednorącz stojąc", .35, 1.15), L(r"hantli stojąc", .33, 1.15),
    L(r"hantli siedząc", .35, 1.1), L(r"arnold", .28, 1.1), L(r"suwnicy smitha siedząc", .75, 1.0),
    L(r"maszynie siedząc \(shoulder", .8, .9, 1), L(r"wznosy hantli bokiem", .1, 0.95, 1),
    L(r"wznosy hantla bokiem", .1, 0.95, 1), L(r"wznosy linki wyciągu dolnego bokiem", .12, 0.95),
    L(r"lateral raise machine", .4, 0.95, 1), L(r"wznosy hantli w przód", .12, 0.95, 1),
    L(r"wznosy sztangi w przód", .35, 0.95, 1), L(r"wznosy talerza", .25, 0.95, 1),
    L(r"wznosy linki wyciągu dolnego w przód", .18, 0.95, 1), L(r"podciąganie sztangi wzdłuż", .6, 1.0),
    L(r"podciąganie hantli wzdłuż", .25, 1.0),
    L(r"odwrotne rozpiętki leżąc przodem", .1, 0.95),
    L(r"face pull", .4, 0.95), L(r"krzyżowanie linek", .2, 0.95),
    L(r"kettlebella jednorącz", .3, 1.15), L(r"do góry dnem", .2, 1.35, 3),
    B(r"pike z nogami", .75, 12, 1.25, 3), B(r"pike push", .6, 20, 1.1), B(r"hspu", 1.0, 3, 1.9, 4),
    B(r"negatywy pompek w staniu", .9, 8, 1.4, 3), B(r"wall handstand push", .9, 8, 1.5, 3),
    H(r"wall handstand hold", 45, 1.4, 3, .8), B(r"wall walks", .6, 10, 1.2, 3),
    # ---- biceps
    L(r"sztangą prostą stojąc", .6, 1.0), L(r"łamaną \(ez\) stojąc", .55, 1.0), L(r"modlitewniku", .5, .95),
    L(r"strict curl", .5, 1.05, 3), L(r"nachwytem \(reverse", .4, .9), L(r"zottman", .2, 1.0),
    L(r"w poprzek tułowia", .24, .95), L(r"chwytem młotkowym \(hammer", .25, .95, 1),
    L(r"hantlami stojąc \(z supinacją", .22, .95, 1), L(r"hantlami siedząc na ławce skośnej", .2, .95),
    L(r"concentration", .22, .9, 1), L(r"spider", .18, .95), L(r"bayesian", .25, .9),
    L(r"drążkiem wyciągu dolnego stojąc", .55, .9, 1), L(r"sznurem wyciągu dolnego", .5, .9, 1),
    L(r"linkami wyciągu górnego stojąc na środku", .3, .9, 1), L(r"bicep curl machine", .55, .85, 1),
    B(r"ring bicep", .45, 15, 1.0), B(r"pelican", .55, 12, 1.0),
    H(r"izometryczne z ręcznikiem", 30, .8, 1, 0),
    # ---- triceps
    L(r"francuskie sztangą łamaną", .5, 1.0), L(r"francuskie sztangą prostą", .45, 1.0),
    L(r"francuskie hantlami leżąc", .18, .95), L(r"hantlem oburącz siedząc", .35, .95),
    L(r"hantlem jednorącz siedząc", .2, .9), L(r"sznurem wyciągu górnego stojąc", .5, .85, 1),
    L(r"drążkiem prostym wyciągu górnego", .6, .85, 1), L(r"v-bar", .6, .85, 1),
    L(r"wyciągu górnym podchwytem", .45, .85, 1), L(r"jednorącz \(bez uchwytu", .25, .85, 1),
    L(r"linką wyciągu górnego nad głową", .3, .85), L(r"kickbacks\)", .1, 0.95, 1),
    L(r"linką wyciągu dolnego w opadzie", .12, 0.95, 1), L(r"dip machine", .9, .9, 1),
    L(r"jm press", .7, 1.2, 3), L(r"tate press", .2, 1.0),
    B(r"ławce tyłem z nogami na podwyższeniu", .7, 20, 1.1), B(r"bench dips", .6, 20, .95, 1),
    B(r"oparciem o ścianę lub niski drążek", .5, 15, 1.1), B(r"ring skullcrushers", .6, 10, 1.3, 3),
    B(r"tygrysie", .6, 10, 1.3, 3),
    # ---- przedramiona / chwyt
    L(r"nadgarstków ze sztangą podchwytem", .3, 0.95, 1), L(r"nadgarstków ze sztangą nachwytem", .22, 0.95, 1),
    L(r"nadgarstków z hantlem", .12, 0.95, 1), Dd(r"pinch grip", 30, .3, 1.1, 3),
    Dd(r"spacer farmera z hantlami", 40, .6, 1.1), Dd(r"suitcase", 40, .35, 1.0),
    H(r"jednorącz na czas", 25, 1.3, 3, 1.0), H(r"fat gripz", 45, 1.0, 2, 1.0), H(r"dead hang", 60, .9, 1, 1.0),
    L(r"wrist roller", .1, 0.95, 1), L(r"grippers", .65, .8),
    # ---- nogi: siłownia
    L(r"low bar", 1.7, 1.4, 3), L(r"high bar", 1.5, 1.4, 3), L(r"front squat", 1.2, 1.4, 3),
    L(r"box squat", 1.4, 1.3, 3), L(r"przysiad ze sztangą z pauzą", 1.25, 1.4, 3), L(r"goblet", .4, 1.0, 1),
    L(r"przysiad na suwnicy smitha", 1.3, 1.15), L(r"hack squat", 1.6, 1.1), L(r"pendulum", 1.4, 1.1),
    L(r"stopy nisko", 2.6, 1.0, 1), L(r"stopy wysoko", 2.9, 1.0, 1), L(r"wypychanie nóg na suwnicy jednonóż", 1.5, 1.0),
    L(r"wyprosty nóg na maszynie jednonóż", .45, .8, 1), L(r"leg extensions", .9, .8, 1),
    L(r"wykroki chodzone ze sztangą", .8, 1.2), L(r"wykroki chodzone z hantlami", .3, 1.1),
    L(r"zakroki ze sztangą", .8, 1.2),
   L(r"bułgarski ze sztangą", .85, 1.3, 3),
    L(r"bułgarski na suwnicy", .8, 1.2, 3), B(r"step-ups", .8, 25, .95, 1),
    L(r"hip thrust ze sztangą", 1.6, 1.25), L(r"hip thrust na maszynie", 1.6, 1.05, 1),
    L(r"abductor", .9, .75, 1), L(r"adductor", .9, .75, 1),
    B(r"sissy squat machine", .55, 18, 1.1, 3), B(r"sissy squats", .6, 12, 1.3, 3),
    L(r"lying leg curls", .75, .85, 1), L(r"seated leg curls", .8, .85, 1), L(r"standing leg curls", .35, .8, 1),
    L(r"hantlem trzymanym między stopami", .12, .9), B(r"glute-ham raise", .7, 8, 1.4, 3),
    # ---- nogi: kalistenika
    B(r"air squats", .75, 40, .9, 1), B(r"jump squats", .75, 25, 1.1), B(r"przysiady sumo", .75, 40, .9, 1),
    B(r"przysiady wąskie", .75, 40, .9, 1), B(r"przysiady z pauzą na dole", .75, 30, 1.0, 1),
    B(r"pistol squats", .85, 6, 1.7, 4), B(r"jednej nodze do krzesła", .85, 10, 1.3, 3),
    B(r"shrimp", .85, 4, 1.9, 4), B(r"cossack", .8, 12, 1.2, 3), H(r"wall sit", 90, 1.0, 2, .5),
    B(r"wykroki z przeskokiem", .6, 30, 1.15), B(r"wykroki w miejscu", .6, 30, .9, 1),
    B(r"zakroki w miejscu", .6, 30, .95, 1), B(r"bułgarski \(z hantlami lub bez", .85, 14, 1.2),
    B(r"box jumps", .8, 15, 1.2),
    B(r"mostek biodrowy na jednej nodze", .6, 20, 1.05), B(r"mostek biodrowy z nogami", .6, 25, .95, 1),
    B(r"glute bridge", .55, 35, .85, 1), B(r"nordic hamstring", .7, 5, 1.7, 4), B(r"slider leg curls", .6, 12, 1.2, 3),
   
    # ---- łydki
    L(r"wspięcia na palce stojąc na maszynie", 1.4, .8, 1), L(r"wspięcia na palce stojąc ze sztangą", 1.2, .85, 1),
    L(r"wspięcia.*smitha", 1.2, .85, 1), L(r"wspięcia na palce siedząc", .8, .8, 1), L(r"calf press", 2.0, .8, 1),
    B(r"jednej nodze na podwyższeniu", 1.0, 25, .85), B(r"obunóż", 1.0, 40, .7, 1),
    B(r"donkey", .6, 25, .9), B(r"tibialis", .4, 30, .7, 1),
    # ---- brzuch / core
    L(r"allachy", .5, .85, 1), L(r"ab crunch machine", .6, .8, 1), B(r"toes-to-bar", .55, 8, 1.3, 3),
    B(r"do poziomu", .5, 15, 1.0), B(r"unoszenie kolan w zwisie", .4, 20, .9, 1),
    B(r"kapitan morgan", .45, 18, .95, 1), B(r"ab wheel.*z kolan", .5, 12, 1.1), B(r"ab wheel.*ze stóp", .6, 5, 1.5, 4),
    L(r"pallof", .15, .8, 1), L(r"woodchoppers", .25, .85, 1), L(r"skłony boczne z hantlem", .35, .8, 1),
    B(r"skłony boczne na ławce rzymskiej", .4, 25, .85, 1), B(r"brzuszki na ławce skośnej", .35, 25, .85, 1),
    B(r"brzuszki z talerzem", .35, 22, .9, 1), H(r"deska klasyczna", 90, .9, 1), H(r"high plank", 90, .9, 1),
    H(r"side plank", 60, .95, 2, .4), H(r"deska z naprzemiennym", 60, 1.0), H(r"deska rkc", 30, 1.15, 3, .2),
    H(r"hollow body hold", 45, 1.0), B(r"hollow body rocks", .4, 30, .95), H(r"l-sit w zwisie", 15, 1.6, 4, .8),
    H(r"l-sit na podłodze", 25, 1.4, 3, .8), B(r"wycieraczki w zwisie", .55, 6, 1.5, 4),
    B(r"wycieraczki leżąc", .4, 20, 1.0), B(r"dragon flag", .7, 3, 1.9, 4), B(r"crunches", .3, 40, .75, 1),
    B(r"sit-ups", .45, 35, .8, 1), B(r"scyzoryki naprzemienne", .45, 24, 1.0), B(r"v-ups", .5, 25, 1.0),
    B(r"russian twists", .3, 40, .85, 1), B(r"nożyce", .35, 40, .8, 1),
    B(r"dead bug", .3, 30, .8, 1), B(r"bird dog", .25, 30, .7, 1), B(r"wspinaczka górska", .5, 60, .85, 1),
    H(r"stomach vacuum", 30, .7, 1, 0),
    # ---- całe ciało / kondycja
    B(r"burpees z przeskakiwaniem", .6, 15, 1.5, 3), B(r"burpees z pompką", .65, 18, 1.4, 3),
    B(r"padnij-powstań", .55, 25, 1.25), L(r"thrusters z hantlami", .3, 1.5, 3), L(r"thrusters \(przysiad", .8, 1.6, 3),
    L(r"power clean", 1.0, 1.7, 4), L(r"clean and jerk", .95, 1.8, 4), L(r"snatch", .65, 1.8, 4),
    L(r"kettlebell swing", .4, 1.2), L(r"wymachy kettlebellem jednorącz", .3, 1.2),
    L(r"turkish get-up", .25, 1.5, 3), L(r"man makers", .2, 1.7, 3), C(r"battle ropes", 1.8, 1.1),
    L(r"medicine ball slams", .15, 1.0, 1), L(r"wall balls", .11, 1.1), Dd(r"sled push", 20, 1.0, 1.2),
    Dd(r"sled pull", 20, 1.0, 1.2), L(r"tire flips", 1.6, 1.5, 3), L(r"młotem w oponę", .1, 1.0),
    C(r"skakance \(na czas", 1.5, 1.0, 1), B(r"double unders", .45, 50, 1.0, 3), C(r"pajacyki", 1.0, .9, 1),
    C(r"high knees", 1.3, 1.0, 1), Dd(r"niedźwiedzi chód", 20, 0, 1.1), Dd(r"chód kraba", 20, 0, 1.1),
    Dd(r"sprinty", 100, 0, 1.3, 3, 6.0), C(r"wbiegnięcia", 1.8, 1.1, 3),
    Dd(r"ergometr wioślarski", 500, 0, 1.2, 2, 3.3), C(r"air bike", 1.8, 1.0), Dd(r"skierg", 500, 0, 1.2, 2, 3.2),
]

# --------------------------------------------------------------------------------------
#  TAGI / KATEGORIE
# --------------------------------------------------------------------------------------
UPPER = {"Klatka", "Plecy", "Barki", "Biceps", "Triceps", "Przedramiona"}
LOWER = {"Czworogłowe", "Dwugłowe", "Pośladki", "Łydki"}
PARTIE = ["Klatka", "Plecy", "Barki", "Biceps", "Triceps", "Przedramiona", "Nogi", "Czworogłowe",
          "Dwugłowe", "Pośladki", "Łydki", "Brzuch / Core"]
GATUNKI = ["Siłowe", "Kalistenika", "Izometria", "Wytrzymałość", "Eksplozywne", "Olimpijskie",
           "Strongman / Funkcjonalne", "Całe ciało", "Wielostawowe", "Izolowane"]
SPRZET = ["Sztanga", "Hantle", "Kettlebell", "Maszyna", "Suwnica Smitha", "Wyciąg / linki", "Własny ciężar",
          "Bez sprzętu", "Drążek", "Poręcze", "Kółka gimnastyczne", "Guma oporowa", "Talerz", "Piłka lekarska", "Liny",
          "Sanki", "Opona", "Skakanka", "Ergometr", "Rower", "Kółko do brzucha", "Podwyższenie / skrzynia",
          "Plecak / kamizelka"]
OBCIAZENIE = ["Wymaga obciążenia", "Własny ciężar", "Własny ciężar + dodatkowe", "Bez obciążenia (czas / dystans)"]
POZIOMY = {1: "Początkujący", 2: "Średni", 3: "Zaawansowany", 4: "Elita"}
MIEJSCA = ["Siłownia", "Dom / Park"]
EX_SORTS = ["Domyślnie (wg partii)", "Nazwa A–Z", "Najczęściej wykonywane", "Ostatnio wykonywane"]
# v2.0: filtry wyszukiwania używają poprawionych tagów ex.ftags (patrz filter_tags) - SPRZET / GATUNKI wyżej to tagi
# silnika XP (ex.tags), których nie zmieniamy.
F_SPRZET = ["Bez sprzętu", "Sztanga", "Hantle", "Kettlebell", "Maszyna", "Suwnica Smitha", "Wyciąg / linki", "Drążek",
            "Poręcze", "Kółka gimnastyczne", "Guma oporowa", "Ławka", "Podwyższenie / skrzynia", "Talerz",
            "Piłka lekarska", "Skakanka", "Liny", "Sanki", "Opona", "Kółko do brzucha", "Ergometr", "Rower",
            "Plecak / kamizelka", "Przyrządy do chwytu", "Uchwyty do pompek", "Kijki", "Basen", "Rolki / łyżwy",
            "Piłka do gry", "Worek bokserski"]
F_GATUNKI = GATUNKI + ["Cardio"]
FILTERS = [("Partia ciała", "partia", PARTIE), ("Sprzęt", "sprzet", F_SPRZET), ("Gatunek", "gatunek", F_GATUNKI),
           ("Poziom", "poziom", list(POZIOMY.values())), ("Miejsce", "miejsce", MIEJSCA),
           ("Obciążenie", "obc", OBCIAZENIE)]

EQUIP_RULES = [
    (r"smitha", "Suwnica Smitha"), (r"sztang|trap bar|landmine", "Sztanga"), (r"hantl", "Hantle"),
    (r"kettlebell", "Kettlebell"),
    (r"maszyn|suwnic|hack squat|pendulum|leg press|pec deck|hammer strength|calf press", "Maszyna"),
    (r"wyciąg|link|sznur|bramie|face pull|allachy|drwal|pallof|bayesian", "Wyciąg / linki"),
    (r"gum", "Guma oporowa"), (r"kółkach gimnastycznych|ring ", "Kółka gimnastyczne"),
    (r"ab wheel", "Kółko do brzucha"), (r"talerz", "Talerz"), (r"piłką", "Piłka lekarska"),
    (r"liny|linami", "Liny"), (r"sanek|sled", "Sanki"), (r"opon", "Opona"), (r"skakank", "Skakanka"),
    (r"ergometr|air bike|skierg|orbitrek|bieżni|maszyna schodowa", "Ergometr"), (r"rowerze|rower stacjonarny", "Rower"),
    (r"skrzyni|skrzynię|schody|krzesł|podwyższeni|ławkę /", "Podwyższenie / skrzynia"),
    (r"plecak|kamizelk", "Plecak / kamizelka"),
]
REAL_EQ = {"Sztanga", "Hantle", "Kettlebell", "Maszyna", "Suwnica Smitha", "Wyciąg / linki", "Guma oporowa",
           "Kółka gimnastyczne", "Piłka lekarska", "Liny", "Sanki", "Opona", "Ergometr", "Kółko do brzucha", "Rower"}
ISOLATION = re.compile(r"uginanie|rozpiętki|wznosy|prostowanie ram|wyprosty nóg|wspięcia|szrugsy|odwodzenie|"
                       r"przywodzenie|nadgarstków|pullover|face pull|krzyżowanie|przyciąganie pięt|svend|"
                       r"podnoszenie palców|wyprosty tułowia|allachy|kickbacks|skłony|podciąganie sztangi wzdłuż")
EXPLOSIVE = re.compile(r"wyskok|skok|klaśnięciem|power clean|clean and jerk|snatch|push press|swing|slams|wall balls|"
                       r"burpees|padnij|sprint|jumping|wskoki|pajacyki|zarzut|rwanie|uderzenia młotem|wymachy|hinduskie")
OLYMPIC = re.compile(r"power clean|clean and jerk|snatch|zarzut|rwanie")
STRONG = re.compile(r"sanek|sled|opon|farmera|suitcase|młotem|niedźwiedzi|kraba|pinch|walizk")


def norm(s):
    s = s.lower().replace("ł", "l")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


class InputError(ValueError):
    pass


class Exercise:
    def __init__(self, **kw):
        self.__dict__.update(kw)


LEG = {"Czworogłowe", "Dwugłowe", "Pośladki", "Łydki"}
MUSCLE_CODES = {"K": "Klatka", "P": "Plecy", "B": "Barki", "I": "Biceps", "T": "Triceps", "F": "Przedramiona",
                "Q": "Czworogłowe", "H": "Dwugłowe", "G": "Pośladki", "L": "Łydki", "C": "Brzuch / Core"}


def M(p, spec):
    """Reguła zaangażowania mięśni: litery partii + udział (np. 'P.6 I.25 F.1 B.05'), normalizowane do 1."""
    w = {MUSCLE_CODES[c]: float(v) for c, v in re.findall(r"([KPBITFQHGLC])([0-9.]+)", spec)}
    s = sum(w.values())
    return re.compile(p), {k: v / s for k, v in w.items()}


# Pierwsza pasująca reguła wygrywa. Udziały = jak XP z ćwiczenia dzieli się między partie.
MUSCLE_RULES = [
    # v2.3.1: poprawki - ćwiczenia, które wcześniej wpadały w regułę innego ćwiczenia (np. „nadgarstków” w opisie
    # Arnoldek dawało same przedramiona). Region (góra / dół / core / całe ciało) każdego zostaje ten sam.
    M(r"^arnoldki", "B.6 T.3 C.1"),
    M(r"deska z naprzemiennym unoszeniem", "C.7 B.15 G.15"),
    M(r"w podporze na poręczach", "C.8 B.1 T.1"),
    M(r"l-sit w zwisie", "C.5 F.2 P.15 B.15"),
    M(r"podciąganie l-sit", "P.5 I.2 C.15 F.1 B.05"),
    M(r"dragon flag", "C.9 P.1"),
    M(r"pseudo planche", "B.4 K.3 T.2 C.1"),
    M(r"dive bombers", "B.35 K.3 T.25 C.1"),
    M(r"przysiady sumo", "Q.4 G.45 H.05 C.1"),
    M(r"nordic walking", "Q.25 G.2 H.15 L.15 P.1 T.1 C.05"),
    M(r"pinch", "F.7 P.15 C.15"), M(r"farmera|suitcase", "F.4 P.2 C.2 G.1 B.1"),
    M(r"wrist roller|grippers|nadgarstków", "F1"), M(r"wall handstand hold", "B.5 T.15 C.25 F.1"),
    M(r"^l-sit", "C.5 T.2 B.15 F.15"), M(r"dead hang|zwis na drążku", "F.55 P.25 B.2"),
    M(r"szrugsy", "P.7 F.2 B.1"),
    # martwe ciągi i tylna taśma
    M(r"rack pulls", "P.4 G.2 H.15 F.15 C.1"), M(r"martwy ciąg sumo", "G.25 Q.2 H.15 P.2 F.1 C.1"),
    M(r"trap bar", "Q.25 G.25 H.15 P.15 F.1 C.1"), M(r"rumuński|na prostych nogach", "H.4 G.3 P.15 F.1 C.05"),
    M(r"dzień dobry", "H.3 G.25 P.3 C.15"), M(r"martwy ciąg", "P.3 G.2 H.2 Q.1 F.1 C.1"),
    M(r"glute-ham|nordic hamstring", "H.85 G.1 L.05"), M(r"uginanie nóg|uginanie nogi|slider leg", "H.9 L.1"),
    M(r"hip thrust|mostek biodrowy", "G.65 H.2 Q.1 C.05"), M(r"cable kickbacks|odwodzenie|przywodzenie", "G1"),
    M(r"leg extensions|wyprosty nóg", "Q1"), M(r"sissy", "Q.9 C.1"),
    M(r"wspięcia|donkey|tibialis|podnoszenie palców", "L1"),
    M(r"leg press|wypychanie nóg", "Q.55 G.3 H.1 L.05"), M(r"hack squat|pendulum", "Q.6 G.25 H.1 L.05"),
    M(r"bułgarski|wykroki|zakroki|step-ups|pistol|shrimp|cossack", "Q.45 G.35 H.1 C.1"),
    M(r"box jumps|wskoki|jump squats|z wyskokiem", "Q.35 G.3 L.2 H.1 C.05"),
    M(r"wall sit|krzesełko", "Q.8 G.15 L.05"),
    # całościowe / dynamiczne
    M(r"thrusters", "Q.3 G.2 B.25 T.1 C.15"), M(r"power clean|clean and jerk|snatch", "G.2 Q.2 H.1 P.2 B.15 F.15"),
    M(r"swing|wymachy", "G.35 H.25 P.15 C.1 F.1 B.05"), M(r"turkish", "B.3 C.3 G.15 Q.15 T.1"),
    M(r"man makers", "K.15 P.2 B.2 T.1 Q.15 C.1 F.1"), M(r"burpees|padnij", "K.2 T.15 B.15 Q.2 G.1 C.2"),
    M(r"sled push", "Q.4 G.25 L.15 H.1 C.1"), M(r"sled pull", "P.2 Q.25 G.2 F.15 H.1 C.1"),
    M(r"tire flips", "G.2 Q.2 P.2 B.1 H.1 F.1 K.1"), M(r"slams", "B.25 C.3 P.2 T.1 K.1 F.05"),
    M(r"wall balls", "Q.3 G.2 B.25 T.1 C.15"), M(r"młotem w oponę", "B.25 C.25 P.2 T.1 F.1 K.1"),
    M(r"battle ropes", "B.35 P.2 F.15 C.15 I.1 T.05"), M(r"skakance|double unders", "L.45 Q.2 F.1 B.1 C.15"),
    M(r"pajacyki", "L.25 Q.25 G.15 B.15 C.2"), M(r"high knees", "Q.3 L.25 G.15 C.2 H.1"),
    M(r"niedźwiedzi", "B.3 C.3 Q.2 T.1 K.1"), M(r"kraba", "T.3 B.2 G.25 C.25"),
    M(r"wspinaczka górska", "C.45 B.25 Q.15 G.15"), M(r"sprinty", "Q.3 H.25 G.25 L.15 C.05"),
    M(r"wbiegnięcia|stepper|maszyna schodowa", "Q.35 G.3 L.2 H.1 C.05"),
    M(r"ergometr wioślarski", "P.3 Q.25 G.15 H.1 I.1 C.1"), M(r"skierg", "P.25 C.2 T.15 B.15 Q.15 I.1"),
    M(r"air bike", "Q.3 G.15 B.15 T.1 I.1 P.1 H.1"), M(r"rowerze|rower stacjonarny", "Q.45 G.25 H.15 L.15"),
    M(r"pływanie", "P.25 B.2 K.1 T.1 I.1 C.15 Q.1"), M(r"orbitrek", "Q.35 G.25 H.15 L.1 B.05 P.05 I.05"),
    M(r"rolki|łyżw", "Q.35 G.35 H.1 L.1 C.1"),
    M(r"tabata|aerobik|taniec|gra zespołowa|sztuki walki|worek", "Q.2 G.15 L.15 B.15 C.2 K.05 P.05 T.05"),
    M(r"\bbieg|marsz|nordic walking|wędrówka|bieżni", "Q.3 G.25 H.2 L.2 C.05"),
    M(r"przysiad", "Q.5 G.3 H.05 C.1 P.05"),
    # core
    M(r"superman", "P.5 G.3 H.2"),
    M(r"unoszenie|toes-to-bar|wycieraczki w zwisie", "C.75 F.2 B.05"), M(r"^deska|plank", "C.7 B.15 G.1 T.05"),
    M(r"kółko gimnastyczne \(ab", "C.75 B.15 P.1"), M(r"landmine 180", "C.4 B.2 P.15 K.1 G.15"),
    M(r"allachy|ab crunch|brzuszki|crunch|sit-ups|v-ups|scyzoryki|bicycle|nożyce|dead bug|bird dog|skręty|skłony|"
      r"woodchop|pallof|wycieraczki|dragon|hollow|próżnia|vacuum", "C1"),
    M(r"wyprosty tułowia", "P.45 G.3 H.25"),
    # triceps / klatka
    M(r"diamentowe", "T.4 K.4 B.2"), M(r"wąskim chwytem|pompki wąskie", "T.45 K.35 B.2"),
    M(r"jm press|tate press", "T.8 K.1 B.1"),
    M(r"wyciskanie francuskie|prostowanie ram|bench dips|skullcrushers|tygrysie|kickbacks|ławce tyłem", "T.9 B.1"),
    M(r"pike|hspu|handstand|wall walks|szczupak|w staniu na rękach", "B.65 T.25 C.1"),
    M(r"poręczach|dipy|dip machine", "K.4 T.4 B.2"),
    M(r"odwrotne rozpiętki|face pull|krzyżowanie linek", "B.65 P.3 I.05"),
    M(r"pullover", "K.5 P.35 T.15"), M(r"svend", "K.7 B.2 T.1"), M(r"gilotyn", "K.8 B.1 T.1"),
    M(r"rozpiętki|pec deck", "K.9 B.1"), M(r"landmine press", "K.3 B.4 T.2 C.1"),
    M(r"wyciskanie.*dodatni", "K.5 B.3 T.2"), M(r"wyciskanie.*(ławc|ławk|podłodze|chest press|hammer)", "K.55 T.25 B.2"),
    M(r"pompki", "K.5 T.25 B.2 C.05"),
    # barki
    M(r"push press", "B.45 T.25 Q.15 C.15"),
    M(r"żołnierskie|zza karku|wyciskanie sztangi siedząc|wyciskanie hantli (stojąc|siedząc|jednorącz stojąc)|arnold|"
      r"shoulder press|smitha siedząc|kettlebella|gumy oporowej nad głowę", "B.6 T.3 C.1"),
    M(r"wznosy", "B.95 F.05"), M(r"podciąganie sztangi wzdłuż|podciąganie hantli wzdłuż", "B.65 P.2 I.1 F.05"),
    # biceps / plecy
    M(r"młotkowym|zottman|reverse curls|nachwytem \(reverse", "I.6 F.4"), M(r"uginanie|curl|pelican", "I.8 F.2"),
    M(r"muscle-up", "P.35 T.2 K.1 B.1 I.15 F.1"), M(r"narciarz \(ściąganie", "P.8 T.1 B.1"),
    M(r"podciąganie podchwytem z koncentracją", "I.4 P.4 F.2"),
    M(r"podciąganie na drążku \((podchwyt|wąski podchwyt)", "P.5 I.3 F.15 B.05"),
    M(r"podciąganie|wiosłowanie|ściąganie|przyciąganie linki wyciągu dolnego", "P.6 I.25 F.1 B.05"),
]


def section_group(title):
    t = title.lower()
    for key, g in [("klatka", "Klatka"), ("plecy", "Plecy"), ("barki", "Barki"), ("biceps", "Biceps"),
                   ("triceps", "Triceps"), ("przedramiona", "Przedramiona"), ("czworogłowe", "Czworogłowe"),
                   ("dwugłowe", "Dwugłowe"), ("łydki", "Łydki"), ("brzuch", "Brzuch / Core"), ("nogi", "Czworogłowe")]:
        if key in t:
            return g
    return None


def fallback_weights(sg):
    return {sg: 1.0} if sg else {"Czworogłowe": .3, "Pośladki": .2, "Barki": .2, "Brzuch / Core": .3}


FULLBODY = re.compile(r"thrusters|clean|snatch|swing|wymachy|turkish|man makers|burpees|padnij|tire flips|"
                      r"martwy ciąg|battle ropes|sled|wall balls|slams")
# cardio, w którym niesiesz własną masę: cięższa osoba przy tym samym tempie / czasie wkłada więcej wysiłku
WEIGHT_BEARING = re.compile(r"bieg|marsz|nordic walking|wędrówka|bieżni|trail|sprint|schod|skakan|pajacyki|"
                            r"high knees|aerobik|gra zespołowa|tabata|niedźwiedzi|kraba|worku")


def build_exercise(num, name, header):
    title, _, ctx = header.partition("(")
    title, ctx = title.strip(), ctx.rstrip(")")
    ln = name.lower()
    rule = next((r for r in RULES if r["pat"].search(ln)), None)
    matched = rule is not None
    if rule is None:
        rule = L("", .5, 1.0, 2) if ("Siłownia" in ctx and "Dom" not in ctx) else B("", .6, 20, 1.0, 2)
    gw = next((w for p, w in MUSCLE_RULES if p.search(ln)), None) or fallback_weights(section_group(title))
    order = sorted(gw.items(), key=lambda kv: -kv[1])
    groups = [g for g, w in order if w >= .095] or [order[0][0]]
    u = sum(w for g, w in gw.items() if g in UPPER)
    lo = sum(w for g, w in gw.items() if g in LOWER)
    c = gw.get("Brzuch / Core", 0)
    region = "core" if c >= .6 else "lower" if lo >= .65 else "upper" if u >= .65 else "full"
    mode = rule["mode"]
    f = rule.get("f", 0.0)
    eq = [lab for pat, lab in EQUIP_RULES if re.search(pat, ln)]
    if re.search(r"drążk|podciąganie|zwis|muscle-up|toes-to-bar|w zwisie", ln) and "wyciąg" not in ln \
            and "Kółka gimnastyczne" not in eq:
        eq.append("Drążek")
    if re.search(r"poręcz|dipy", ln):
        eq.append("Poręcze")
    eq = list(dict.fromkeys(eq))
    if not (set(eq) & REAL_EQ):
        eq.append("Własny ciężar" if mode in ("R", "H") else "Bez sprzętu")
    kinds = []
    if mode == "R" and f == 0:
        kinds.append("Siłowe")
    if mode == "R" and f > 0:
        kinds.append("Kalistenika")
        if rule["rref"] <= 8:
            kinds.append("Siłowe")
        if rule["rref"] >= 30:
            kinds.append("Wytrzymałość")
    if mode == "H":
        kinds += ["Izometria", "Wytrzymałość"]
    if mode in ("C", "D", "E"):
        kinds.append("Wytrzymałość")
    if EXPLOSIVE.search(ln):
        kinds.append("Eksplozywne")
    if OLYMPIC.search(ln):
        kinds.append("Olimpijskie")
    if STRONG.search(ln):
        kinds.append("Strongman / Funkcjonalne")
    if FULLBODY.search(ln):
        kinds.append("Całe ciało")
    if mode == "R":
        kinds.append("Izolowane" if ISOLATION.search(ln) else "Wielostawowe")
    if mode == "R" and f == 0 or (mode == "D" and rule["wref"] > 0):
        load = "Wymaga obciążenia"
    elif mode == "R":
        load = "Własny ciężar + dodatkowe" if re.search(r"obciąż|hantl|kettlebell|talerz|gumą", ln) \
            else "Własny ciężar"
    elif mode == "H":
        load = "Własny ciężar"
    else:
        load = "Bez obciążenia (czas / dystans)"
    place = []
    if "Siłownia" in ctx:
        place.append("Siłownia")
    if "Dom" in ctx or "Park" in ctx:
        place.append("Dom / Park")
    dunit = rule.get("dunit", "m")
    if mode == "D":
        wl = "Ciężar na rękę (kg)" if "farmera" in ln or "suitcase" in ln else "Ciężar / obciążenie (kg)"
    elif mode == "H":
        wl = "Dodatkowe obciążenie (kg, opcjonalnie)"
    elif f > 0:
        wl = "Dodatkowe obciążenie (kg, 0 = bez)"
    elif re.search(r"hantl|kettlebell", ln):
        wl = "Ciężar jednej hantli / kettlebella (kg)"
    elif "Sztanga" in eq:
        wl = "Ciężar na sztandze (kg, z gryfem)"
    elif {"Maszyna", "Wyciąg / linki"} & set(eq):
        wl = "Obciążenie maszyny / stosu (kg)"
    else:
        wl = "Ciężar (kg)"
    hints = {"R": "Podaj powtórzenia i ciężar. Możesz dodać kilka jednakowych serii naraz.",
             "H": "Podaj czas utrzymania pozycji (sekundy lub m:ss) oraz opcjonalny ciężar dodatkowy.",
             "D": "Podaj przebyty dystans w metrach. Czas (opcjonalnie) wlicza tempo do XP.",
             "C": "Podaj czas trwania (minuty lub m:ss). Dystans jest opcjonalny (do rekordów).",
             "E": f"Podaj czas (minuty lub m:ss) i dystans ({dunit}). Tempo wpływa na XP i rekordy."}
    if mode == "R" and f > 0:
        hints["R"] = "Własna masa ciała. Dodatkowe obciążenie (plecak, kamizelka, pas) wpisz w polu kg - daje bonus XP."
    pt = list(groups) + (["Nogi"] if any(g in LEG for g in groups) else [])
    tags = {"partia": pt, "gatunek": list(dict.fromkeys(kinds)), "sprzet": eq, "obc": [load],
            "poziom": [POZIOMY[rule["lvl"]]], "miejsce": place or MIEJSCA}
    ex = Exercise(id=num, name=name, header=header, groups=groups, gw=gw, primary=groups[0], region=region,
                  mode=mode, f=f, r=rule.get("r", 0.0), rref=rule.get("rref", 0), tref=rule.get("tref", 0),
                  dref=rule.get("dref", 0), wref=rule.get("wref", 0), vref=rule.get("vref", 0),
                  cw=rule.get("cw", 0), dunit=dunit, stds=rule.get("stds", ()), D=rule["D"], lvl=rule["lvl"],
                  bwe=rule.get("bwe", .3), wb=mode in ("C", "D", "E") and bool(WEIGHT_BEARING.search(ln)),
                  tags=tags, wlabel=wl, hint=hints[mode], matched=matched)
    ex.search = norm(name + " " + " ".join(sum(tags.values(), [])))
    return ex


def parse_exercises(text):
    out, header = [], ""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("###"):
            header = line.lstrip("# ").strip()
            continue
        m = re.match(r"^(\d+)\.\s+(.*)$", line)
        if m:
            out.append(build_exercise(int(m.group(1)), m.group(2).strip(), header))
    return out


EXERCISES = parse_exercises(EXERCISE_TEXT)
EX_BY_ID = {e.id: e for e in EXERCISES}

# --------------------------------------------------------------------------------------
#  SILNIK GRY: poziomy, XP, rekordy
# --------------------------------------------------------------------------------------
DATA_VERSION = 6    # 6 = cztery źródła XP (seria / progres / rekord / cardio), odporny model możliwości, drabina progów
#                     5 = schody per ćwiczenie, możliwości wg Twoich rekordów, regularność z dniami regeneracji
REF_BW = 80.0       # masa ciała, dla której zdefiniowano wzorce
XP_UNIT = 10.0      # skala XP
SET_XP = 12.0       # seria dokładnie do granicy możliwości (D = 1, ~10 powt.) = SET_XP x XP_UNIT
FAIL_EXP = .12      # seria do upadku na R powt. jest warta (R/10)^0.12 - ciężki singiel 0,76, seria na 30 powt. 1,14
STAIR_Q = 1.5       # kształt schodów: pierwsze powtórzenia podobne, bliżej granicy możliwości coraz większe skoki
STAIR_XMAX = 2.0    # przy 2x możliwości wartość powtórzenia przestaje rosnąć (skrajnie długa seria)
STAIR_STEP = .75    # 75% wzrostu przychodzi skokami co schodek, 25% płynnie - każde kolejne powtórzenie jest cenniejsze
OVER_K = 2.0        # tempo wzrostu schodów ponad granicą możliwości (wg tego, o ile przebijasz swój szacowany maks.)
OVER_CAP = 10.0     # bezpiecznik na wartości absurdalne: seria, która wielokrotnie przebija znane możliwości (np. pierwszy
#                     zapis osoby 2-3x silniejszej od wzorca), jest warta maks. 10 x serię do upadku o tej samej długości
STRONG_EXP = 2.0    # premia siły (wariant D z raportu balansu): (Twoje możliwości / wzorzec)^2 - patrz XPC.STRENGTH_EXP
LEVEL_EXP = .8      # (system v5, nieużywane) pierwszy zapis: wzorzec x (przewaga w innych ćwiczeniach)^0.8
STRONG_EXP_T = STRONG_EXP / REP_POW   # to samo dla czasu utrzymania (czas rośnie z siłą jak liczba powtórzeń)
CARDIO_XP = 50.0    # 30 min cardio we wzorcowym tempie (intensywność 1, D = 1) = CARDIO_XP x XP_UNIT
CARDIO_T = 1800.0   # wzorcowy czas cardio [s]; schodki co minutę, po 4 x 30 min wartość minuty już nie rośnie
CARDIO_XMAX = 4.0
REC_B, REC_P = 5.0, 1.2       # bonus za rekord = REC_B x (wielkość poprawy)^1.2 x wartość serii do upadku:
#   +1 powt. przy 10 lub +2,5 kg przy 100 kg ~ 13% serii, +5 powt. przy 10 ~ 90%, podwojenie ~ 2,5 x serii
REC_AMP = {"weight": 2.0, "e1rm": 2.0, "reps": 2.0, "time": .5, "dist": .4, "tbest": 3.0}
DG_REC_Z0 = 2.0 * math.log(1 / .9)    # poprawa czasu dungeonu o 10% = dawny bonus 4% x (poziom + 1)
XP_BASE, XP_EXP = 80, 1.5
REG_MIN_XP, REG_STEP, REG_MAX, REG_REST = 150, .04, .20, 3   # dzień treningowy: min. 150 XP z ćwiczeń; +4% za
#   każdy dzień treningowy w serii (maks. +20%); seria trwa, dopóki w 7 kolejnych dniach są maks. 3 dni regeneracji
TITLES = [(1, "Rekrut", "#9aa3b5"), (5, "Adept", "#6bd6a0"), (10, "Wojownik", "#4cc9f0"),
          (15, "Weteran", "#7aa2ff"), (20, "Gladiator", "#b388ff"), (30, "Mistrz Żelaza", "#ff9f5a"),
          (40, "Tytan", "#ff6b6b"), (50, "Półbóg", "#f4b73f"), (70, "Legenda", "#ffd86b"),
          (100, "Mityczny Bohater", "#ffffff")]
SEX_F = {"M": dict(upper=1, lower=1, core=1, full=1, cardio=1),
         "K": dict(upper=.62, lower=.78, core=.85, full=.72, cardio=.88)}

XP_LOG = logging.getLogger("fitrpg.xp")


class XPC:
    """Centralna konfiguracja systemu XP (wersja danych 6) - WSZYSTKIE parametry do kalibracji są tutaj.
    Wartości startowe wg specyfikacji przebudowy XP (rozdz. 14); zmiany względem specyfikacji opisane przy parametrze."""
    # ---- XP za serię (rozdz. 5)
    F0 = SET_XP * XP_UNIT          # 120 XP = seria do granicy możliwości przy D = 1, ~10 powt., poziom wzorca
    FAIL_EXP = .12                 # (R/10)^0.12 - niewielka korekta długiej vs krótkiej serii
    D_HIGH_SLOPE = .6              # D_eff = 1 + 0.6 (D - 1) dla D > 1
    STRENGTH_EXP = 2.0             # premia siły (C / C0)^2, tylko powyżej wzorca (C / C0 >= 1)
    REP_STEP_EXP = 1.5             # kształt schodków g(x) = 1 + s x^1.5
    REP_STEP_SCALE = 1.15          # s = clamp(1.15 (10 / R_ref)^0.22, 0.65, 1.55)
    REP_STEP_EXPONENT = .22
    REP_STEP_MIN = .65
    REP_STEP_MAX = 1.55
    REP_SATURATION_X = 2.0         # po 2x prognozy marginalna wartość powtórzenia już nie rośnie
    STAIR_STEP = .75               # 75% wzrostu skokami (schodki), 25% płynnie - każde kolejne powtórzenie cenniejsze
    SET_XP_CAP = 10.0              # bezpiecznik awaryjny: XP serii <= 10 x F (z logiem diagnostycznym)
    RHO_MAX = 3.0                  # bezpiecznik premii siły: wskaźnik C / C0 liczony maks. do 3x wzorca
    # ---- model możliwości (rozdz. 4)
    CAP_W_PROFILE = .35            # wagi średniej geometrycznej: wzorzec / historia / transfer (przy 1 obserwacji);
    CAP_W_HIST = .45               # waga historii rośnie z liczbą wiarygodnych treningów (0.45 x n) - pojedynczy
    CAP_W_TRANSFER = .20           # wpis ma ograniczony wpływ, dojrzała historia dominuje nad wzorcem
    HIST_DAYS = 90                 # okno historii
    HIST_Q = .75                   # 75. percentyl dziennych najlepszych wyników
    HIST_MIN_OBS = 3               # min. liczba treningów (dni), od której historia jest "potwierdzona"
    HIST_CONFIRM_LAST = 3          # szybciej w górę: mediana 3 ostatnich treningów (wzrost potwierdzony 2 z 3)
    RATIO_MAX = 4.0                # wynik > 4x wzorca = oczywista anomalia, nie jest obserwacją możliwości
    HIST_TRUST_N = 1               # historia wyższa od średniej z wzorcem liczy się wprost od 1. treningu (w górę
    #                                szybko; zawyżenie możliwości i tak nie podnosi XP serii, a drabina ma rozgrzewkę)
    GENERAL_MIN_EX = 1             # pierwszy wpis: możliwości >= (ogólny poziom w tej okolicy ciała i tym samym rodzaju
    GENERAL_SHRINK = .85           # obciążenia)^0.85 - ochrona przed zawyżeniem XP nowych ćwiczeń u silnych osób
    FIRST_ENTRY_R_FLOOR = .5       # pierwszy wpis bez danych: ciężar > wzorcowe 1RM => prognoza min. 0.5 x R_ref powt.
    #                                (zamiast 1) - chroni przed zawyżeniem XP pierwszego wpisu; zależy tylko od ciężaru,
    #                                więc nie łamie zasady "jedna seria > rozbicie" (kalibracja z samego wpisu łamała)
    TRANSFER_VARIANT = .8          # ten sam ruch, wariant (np. pompki klasyczne <-> diamentowe)
    TRANSFER_IMPLEMENT = .5        # hantle <-> sztanga w tym samym wzorcu
    TRANSFER_CALISTHENICS = .5     # podobna kalistenika (pompki <-> dipy)
    TRANSFER_WEAK = .3             # ten sam wzorzec, własna masa <-> ciężar zewnętrzny
    # ---- osobny system progresu - drabina progów (rozdz. 7)
    PROGRESS_STEP = 1.05           # progi r_k = 1.05^k
    PROGRESS_BEGINNER_Q = 1.0      # do poziomu wzorca: B_k = F0 x D_eff x q
    PROGRESS_ADVANCED_COEFF = .5   # powyżej: B_k = max(F0 D_eff q, 0.5 F r_k^2) - max() zapewnia ciągłość na wzorcu
    PROGRESS_MARGIN = .005         # histereza: próg zaliczony dopiero przy r >= r_k x 1.005 (szum pomiarowy)
    PROGRESS_COMBO = 0.0           # opcjonalny bonus combo za >= 2 progi naraz (rozdz. 7.4) - domyślnie WYŁĄCZONY
    MAX_PROGRESS_STEPS_PER_DAY = 2
    PROGRESS_KEEP_DAYS = 30
    # ---- rekordy (rozdz. 8)
    PR_BETA = 4.0
    PR_EXPONENT = 1.2
    PR_LEVEL_FACTOR = .15          # m(u) = 1 + 0.15 ln(1 + u)
    PR_GROUP_WEIGHTS = (1.0, .35, .20, .10)
    PR_Z_CAP = 1.0                 # większy skok = podejrzany: premia liczona do z = 1, wpis oznaczony do potwierdzenia
    PR_MIN = {"weight": (1.0, .025), "e1rm": (1.0, .025), "reps": (1.0, .03), "time": (2.0, .03),
              "dist": (5.0, .02), "tbest": (1.0, .01)}        # min. poprawa (bezwzględna, względna)
    # ---- cardio (rozdz. 10)
    CARDIO_INTENSITY_BASE = .7     # XP = XP_base x (0.7 + 0.3 I), I w [0.5, 1.8]
    CARDIO_INTENSITY_SLOPE = .3
    CARDIO_I_MIN = .5
    CARDIO_I_MAX = 1.8
    CARDIO_X2 = 3.0                # minuta: 1 -> 2 do 30 min, łagodnie do 2.33 przy 90 min, potem malejąco
    CARDIO_SLOPE2 = 1.0 / 6.0
    CARDIO_TAU = 3.0               # zanik wartości minuty po 90 min (w jednostkach 30 min) - XP ograniczone z góry
    # ---- pozostałe
    DISCOVERY_FRAC = 0.0           # bonus za nowe ćwiczenie: brak (pierwszy wpis = punkt odniesienia)
    UNILATERAL_SET_MULT = 1.0      # ćwiczenia jednostronne: powtórzenia NA STRONĘ, seria = obie strony
    ECCENTRIC_MULT = 1.0           # negatywy: osobne ćwiczenie i rodzina pracy (bez transferu); mnożnik do kalibracji
    HEIGHT_FAMILIES = {"push_h", "push_v", "pull_v", "pull_h", "squat", "lunge", "hinge", "hip_ext"}


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def xp_need(n, scale=1.0):
    v = XP_BASE * scale * n ** XP_EXP
    step = 5 if v < 200 else 10 if v < 3000 else 50
    return max(5, int(round(v / step) * step))


def level_info(total, scale=1.0):
    lvl, rem = 1, float(total)
    while rem >= xp_need(lvl, scale):
        rem -= xp_need(lvl, scale)
        lvl += 1
    return lvl, rem, xp_need(lvl, scale)


def title_for(level):
    t = TITLES[0]
    for x in TITLES:
        if level >= x[0]:
            t = x
    return t[1], t[2]


def age_factor(age):
    if age < 18:
        return clamp(0.75 + 0.25 * (age - 12) / 6.0, 0.7, 1.0)
    if age <= 35:
        return 1.0
    if age <= 60:
        return 1.0 - 0.006 * (age - 35)
    return max(0.55, 0.85 - 0.01 * (age - 60))


def height_factor(h):
    return clamp((h / 175.0) ** 0.6, 0.85, 1.15)


def typical_bodyfat(sex, age):
    return clamp((14 if sex == "M" else 24) + .25 * (age - 20), 10 if sex == "M" else 18, 28 if sex == "M" else 36)


def typical_muscle(sex, age):
    return (40.0 if sex == "M" else 31.0) - .1 * max(0.0, age - 30)


def parse_opt(s, lo, hi):
    s = s.strip().replace(",", ".")
    if not s:
        return None
    v = float(s)
    if not lo <= v <= hi:
        raise ValueError("zakres")
    return v


# ---------- schody wartości powtórzeń / sekund
def d_eff(D):
    """Trudność ćwiczenia: D_eff = D dla D <= 1, 1 + 0.6 (D - 1) powyżej (spłaszczenie bardzo wysokiej trudności)."""
    return D if D <= 1.0 else 1.0 + XPC.D_HIGH_SLOPE * (D - 1.0)


def fail_scale(R):
    """(R/10)^0.12 - wartość serii do granicy możliwości przy R powtórzeniach względem serii na 10."""
    return (max(R, 1.0) / 10.0) ** XPC.FAIL_EXP


def stair_s(r_ref):
    """Wysokość schodków ćwiczenia z jego TYPOWEGO zakresu powtórzeń R_ref (profil S/M/H, rozdz. 5.3 / 6):
    ćwiczenia na kilka powtórzeń mają wysokie schody, na kilkadziesiąt - niższe i gęstsze."""
    return clamp(XPC.REP_STEP_SCALE * (10.0 / max(r_ref, 1.0)) ** XPC.REP_STEP_EXPONENT,
                 XPC.REP_STEP_MIN, XPC.REP_STEP_MAX)


def stair_height(R):
    """Zgodność wsteczna (v5 liczyło wysokość schodków z prognozy serii) - teraz ze wzoru rozdz. 5.3."""
    return stair_s(R)


def rep_step(R):
    """Szerokość schodka w powtórzeniach (~10 schodków do granicy możliwości, przy małej liczbie - co powtórzenie)."""
    return 1 if R <= 12 else max(1, int(round(R / 10.0)))


def stair_curve(x, s):
    """g(x) - wartość względna powtórzenia / sekundy na pozycji x = i / R (rozdz. 5.3):
    0 < x <= 1: 1 + s x^1.5  (kolejne powtórzenia coraz cenniejsze),
    1 < x < 2:  1 + s + s (x - 1)  (ponad prognozą wolniej),  x >= 2: 1 + 2 s (nasycenie). Nigdy nie maleje."""
    if x <= 1.0:
        return 1.0 + s * max(x, 0.0) ** XPC.REP_STEP_EXP
    return 1.0 + s + s * (min(x, XPC.REP_SATURATION_X) - 1.0)


def stair_mult(x, xs, s):
    """Mnożnik powtórzenia / sekundy: 75% skokowo (koniec schodka xs) + 25% płynnie (x) - g jest niemalejąca, a xs >= x
    i xs nie maleje, więc mnożnik nie maleje; część płynna sprawia, że w strefie schodków (x < 2) rośnie ściśle."""
    return XPC.STAIR_STEP * stair_curve(xs, s) + (1.0 - XPC.STAIR_STEP) * stair_curve(x, s)


def rep_positions(n, R):
    """Pozycje (płynna x = i / R, schodek xs) każdego z n powtórzeń: do prognozy R schodkami co rep_step(R),
    ponad nią każde powtórzenie jest osobnym schodkiem (x = i / R, rozdz. 5.3)."""
    k, out = rep_step(R), []
    for i in range(1, n + 1):
        x = i / R
        out.append((x, min(k * math.ceil(i / k - 1e-9), R) / R) if i <= R + 1e-9 else (x, x))
    return out


def rep_mults(n, R, s):
    return [stair_mult(x, xs, s) for x, xs in rep_positions(n, R)]


def rep_sum(n, R, s=None):
    """Suma mnożników n powtórzeń przy prognozie R (licznik wzoru XP serii)."""
    s = stair_s(R) if s is None else s
    return sum(rep_mults(n, R, s))


def stair_sum(R, s=None):
    """S(R) - suma mnożników serii dokładnie do granicy możliwości (normalizacja: seria do upadku = F)."""
    s = stair_s(R) if s is None else s
    n = int(math.floor(R + 1e-9))
    return rep_sum(n, R, s) + (R - n) * stair_curve(1.0, s)


def nice_step(v, choices=(1, 2, 3, 5, 10, 15, 20, 30, 60, 120, 300)):
    return min(choices, key=lambda c: abs(math.log(c / max(v, .5))))


def hold_integral(t, T, s):
    """Wartość utrzymania przez t sekund przy możliwościach T sekund: schodki co ~10% możliwości, w ich obrębie
    każda sekunda nieco cenniejsza (całka liczona co sekundę)."""
    k = nice_step(T / 10.0)
    tot, a, sat = 0.0, 0.0, XPC.REP_SATURATION_X * T
    while a < t - 1e-9:
        if a >= sat - 1e-9:                       # strefa nasycenia: każda sekunda ma już stałą wartość
            tot += (t - a) * stair_mult(XPC.REP_SATURATION_X, XPC.REP_SATURATION_X, s)
            break
        b = min(math.floor(a + 1.0 + 1e-9), t)
        if a < T - 1e-9 < b:
            b = T
        xm = (a + b) / 2.0 / T
        xs = min((math.floor(a / k + 1e-9) + 1) * k, T) / T if a < T - 1e-9 else xm
        tot += (b - a) * stair_mult(xm, xs, s)
        a = b
    return tot


def cardio_mult(x):
    """Cardio / dystans: wartość minuty (odcinka) na pozycji x = czas / wzorzec (30 min) - bez skoków na granicach:
    do wzorca 1 -> 2 (kolejne minuty coraz cenniejsze), do 3x wzorca łagodnie do 2.33, dalej MALEJE wykładniczo,
    więc bardzo długa sesja ma malejącą korzyść krańcową, a łączne XP jest ograniczone z góry (rozdz. 10.1)."""
    if x <= 1.0:
        return 1.0 + max(x, 0.0)
    if x <= XPC.CARDIO_X2:
        return 2.0 + (x - 1.0) * XPC.CARDIO_SLOPE2
    m2 = 2.0 + (XPC.CARDIO_X2 - 1.0) * XPC.CARDIO_SLOPE2
    return m2 * math.exp(-(x - XPC.CARDIO_X2) / XPC.CARDIO_TAU)


def cardio_integral(x_end, step):
    """Całka wartości minut: do 3x wzorca schodkami (wartość na końcu schodka), dalej zanik liczony analitycznie."""
    x2 = XPC.CARDIO_X2
    tot, a, lim = 0.0, 0.0, min(x_end, x2)
    while a < lim - 1e-12:
        b = min((math.floor(a / step + 1e-9) + 1) * step, lim)
        tot += (b - a) * cardio_mult(b)
        a = b
    if x_end > x2:
        tot += cardio_mult(x2) * XPC.CARDIO_TAU * (1.0 - math.exp(-(x_end - x2) / XPC.CARDIO_TAU))
    return tot


def intensity_factor(I):
    """Ograniczona korekta intensywności cardio: 0.7 + 0.3 I, I = tempo względne w [0.5, 1.8] (rozdz. 10.2)."""
    return XPC.CARDIO_INTENSITY_BASE + XPC.CARDIO_INTENSITY_SLOPE * clamp(I, XPC.CARDIO_I_MIN, XPC.CARDIO_I_MAX)


def quantile(vals, q):
    v = sorted(vals)
    if not v:
        return None
    pos = q * (len(v) - 1)
    i = int(math.floor(pos))
    return v[i] if i + 1 >= len(v) else v[i] + (v[i + 1] - v[i]) * (pos - i)


def rec_z(ex, key, old, new):
    """Wielkość poprawy rekordu w skali logarytmicznej (dzięki temu poprawy się sumują: 10->15 = 10->12 + 12->15)."""
    base = key.split("@")[0]
    if old <= 0 or new <= 0:
        return 1.0
    if base == "reps":
        r = rep_intensity(old) / rep_intensity(new)       # zmiana możliwości, nie samej liczby powtórzeń
    elif base == "tbest":
        r = old / new
    else:
        r = new / old
    amp = .4 if base == "time" and ex.mode in ("C", "E") else REC_AMP[base]
    return amp * math.log(max(r, 1.0))


def rec_curve(z):
    """Wypukła krzywa bonusu: jedno duże pobicie jest warte więcej niż kilka małych do tego samego wyniku."""
    z = max(z, 0.0)
    return z ** REC_P if z <= .5 else .5 ** REC_P + REC_P * .5 ** (REC_P - 1) * (z - .5)


def pr_raw(z, u):
    """Bonus za rekord w jednostkach wartości referencyjnej serii (rozdz. 8.1): beta x z^1.2 x m(u),
    m(u) = 1 + 0.15 ln(1 + u) - łagodna korekta poziomu osiągnięcia (u = wynik / wzorzec). z obcięte do PR_Z_CAP."""
    z = clamp(z, 0.0, XPC.PR_Z_CAP)
    return XPC.PR_BETA * z ** XPC.PR_EXPONENT * (1.0 + XPC.PR_LEVEL_FACTOR * math.log1p(max(u, 0.0)))


def pr_group(ex, key):
    """Rekordy jednej grupy opisują w dużej mierze ten sam wyczyn (ciężar + e1RM + powtórzenia tej samej serii;
    najdłuższy czas + dystans tego samego biegu) - w grupie płaci się 100% / 35% / 20% / 10%. Najlepszy czas na
    danym dystansie jest osobnym celem."""
    base = key.split("@")[0]
    if base == "tbest":
        return key
    return {"R": "strength", "H": "hold"}.get(ex.mode, "endurance")


def make_eid(day, ex_id, sets, ts, extra=None):
    """Identyfikator zdarzenia (wpisu) - ten sam wpis przetworzony ponownie nie wypłaci XP drugi raz."""
    raw = json.dumps([str(day), ex_id, sets, ts or "", extra or {}], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


# ---------- metadane XP ćwiczeń (rozdz. 6): profile powtórzeń, rodziny ruchu, semantyka obciążenia
# Szablony + wyjątki zamiast ręcznego strojenia 300+ ćwiczeń. Profil wynika najpierw z metadanych reguły
# (Rref ćwiczeń z masą ciała, tryb, rodzaj), a dopiero potem z nazwy.
STRENGTH_LIFT = re.compile(r"martwy ciąg (klasyczny|sumo|z deficytu|z użyciem)|rack pulls|przysiad ze sztangą|"
                           r"przysiad przedni|wyciskanie sztangi (na ławce|wąskim|na podłodze)|gilotyn|żołnierskie|"
                           r"wyciskanie sztangi siedząc|zza karku|push press|power clean|clean and jerk|snatch|tire flips")
HIGH_REP_ISO = re.compile(r"wspięcia|nadgarstków|wrist roller|grippers|tibialis|skłony boczne|allachy|ab crunch|pallof|"
                          r"woodchop|face pull|odwrotne rozpiętki|krzyżowanie linek|kickbacks|wznosy|medicine ball|"
                          r"wall balls|młotem")
BARBELL_NAME = re.compile(r"martwy ciąg|rack pulls|dzień dobry|power clean|clean and jerk|snatch|jm press|tire flips")
NEGATIVE = re.compile(r"negatyw|ekscentryczn")
PAUSED = re.compile(r"z pauzą|pauzą na dole")
PER_SIDE = re.compile(r"jednorącz|jednonóż|na jednej nodze|na jednej ręce|single-leg|łucznicze|archer|bułgarski|"
                      r"step-ups|pistol|shrimp|cossack|side plank|concentration")
ALTERNATING = re.compile(r"naprzemienn|wykroki|zakroki|rowerek|bicycle|wspinaczka górska|nożyce|bird dog|"
                         r"dead bug|high knees")
# (wzorzec, rodzina ruchu, wariant | None = wariant wg sprzętu) - pierwsza pasująca reguła; brak = brak transferu
FAMILY_RULES = [
    (r"w staniu na rękach|pike|szczupakowe", "push_v", "hspu"),
    (r"ławce / krześle tyłem|ławce tyłem|tygrysie|skullcrushers|oparciem o ścianę lub niski drążek", "tri_ext", "bw_tri"),
    (r"archer push|jednej ręce|pseudo planche|klaśnięciem", "push_h", "pushup_adv"),
    (r"pompki na poręczach", "push_h", "dip"),
    (r"^pompki", "push_h", "pushup"),
    (r"wyciskanie sztangi (na ławce|wąskim|na podłodze)|gilotyn", "push_h", "bb_bench"),
    (r"wyciskanie hantli (na ławce|jednorącz na ławce|chwytem neutralnym|na podłodze)", "push_h", "db_bench"),
    (r"smitha.*ławk|chest press|hammer strength \(ławka", "push_h", None),
    (r"żołnierskie|wyciskanie sztangi siedząc|zza karku|push press", "push_v", "bb_ohp"),
    (r"wyciskanie hantli (stojąc|siedząc|jednorącz stojąc)|arnold|kettlebella", "push_v", "db_ohp"),
    (r"shoulder press|smitha siedząc|gumy oporowej nad głowę", "push_v", None),
    (r"muscle-up", "pull_v", "muscleup"),
    (r"podciąganie izometryczne|podciąganie (sztangi|hantli) wzdłuż", None, None),
    (r"podciąganie australijskie|wiosłowanie na kółkach", "pull_h", "bw_row"),
    (r"łucznicze \(archer pull", "pull_v", "pullup_adv"),
    (r"podciąganie", "pull_v", "pullup"),
    (r"ściąganie drążka|wyciągu górnego jednorącz|ściąganie gumy", "pull_v", None),
    (r"wiosłowanie (sztangą|półsztangą)|pendlay|yates", "pull_h", "bb_row"),
    (r"wiosłowanie (hantlem|dwoma hantlami|hantlami)", "pull_h", "db_row"),
    (r"wiosłowanie|przyciąganie linki wyciągu dolnego", "pull_h", None),
    (r"przysiad ze sztangą|przysiad przedni", "squat", "bb_squat"),
    (r"goblet", "squat", "db_squat"),
    (r"przysiad na suwnicy|hack squat|pendulum|wypychanie nóg", "squat", None),
    (r"pistol|jednej nodze do krzesła|shrimp", "squat", "bw_squat_adv"),
    (r"^przysiady (klasyczne|sumo|wąskie|z pauzą)", "squat", "bw_squat"),
    (r"bułgarski|^wykroki (chodzone|w miejscu)|^zakroki|step-ups|cossack", "lunge", None),
    (r"martwy ciąg (klasyczny|sumo|z deficytu|z użyciem)|rack pulls", "hinge", "bb_dl"),
    (r"rumuński martwy ciąg ze sztangą|na prostych nogach|dzień dobry", "hinge", "bb_rdl"),
    (r"rumuński martwy ciąg (z hantlami|jednonóż)", "hinge", "db_rdl"),
    (r"hip thrust", "hip_ext", None),
    (r"mostek biodrowy", "hip_ext", "bridge"),
    (r"uginanie ramion|uginanie ramienia", "curl", None),
    (r"francuskie|jm press|tate press|kickbacks\)|prostowanie ram", "tri_ext", None),
    (r"wspięcia", "calf", None),
    (r"wznosy.*bokiem|lateral raise", "raise", None),
    (r"^deska|plank", "plank", "plank"),
    (r"hollow body hold", "plank", "hollow"),
    (r"dead hang|zwis na drążku", "hang", "hang"),
    (r"unoszenie (nóg|kolan)|toes-to-bar|kapitan morgan", "leg_raise", "leg_raise"),
    (r"brzuszki|crunches|sit-ups|v-ups|scyzoryki", "crunch", "crunch"),
]
FAMILY_RULES = [(re.compile(p), f, s) for p, f, s in FAMILY_RULES]
XP_PROFILE_OVERRIDES = {}      # id ćwiczenia -> (profil S/M/H, R_ref) dla wyjątków od szablonów


def implement_of(ex):
    eq = set(ex.tags["sprzet"])
    ln = ex.name.lower()
    if ex.mode == "H":
        return "bw"
    if ex.f > 0:
        return "band" if "gum" in ln else "bw"
    if {"Maszyna", "Wyciąg / linki", "Suwnica Smitha"} & eq:
        return "machine"
    if "Guma oporowa" in eq:
        return "band"
    if {"Hantle", "Kettlebell"} & eq:
        return "db"
    if "Sztanga" in eq or BARBELL_NAME.search(ln):       # tagi sprzętu nie rozpoznają np. "martwy ciąg" jako sztangi
        return "bb"
    return "other"


def assign_xp_meta(ex):
    """Uzupełnia ćwiczenie o metadane nowego systemu XP: rep_profile (S/M/H, T = czas, C = cardio), r_ref, stair_s,
    movement_family / variant, implement, unilateral, load_semantics, quality_flags, effort_model, height_rom."""
    ln = ex.name.lower()
    kinds = ex.tags["gatunek"]
    if ex.mode == "H":
        prof, r_ref = "T", max(ex.tref / 3.0, 1.0)
    elif ex.mode != "R":
        prof, r_ref = "C", 0.0
    elif ex.f > 0:
        prof, r_ref = ("S" if ex.rref <= 8 else "M" if ex.rref <= 15 else "H"), float(ex.rref)
    elif STRENGTH_LIFT.search(ln):
        prof, r_ref = "S", 5.0
    elif HIGH_REP_ISO.search(ln):
        prof, r_ref = "H", 15.0
    else:
        prof, r_ref = "M", 12.0 if "Izolowane" in kinds else 10.0
    prof, r_ref = XP_PROFILE_OVERRIDES.get(ex.id, (prof, r_ref))
    impl = implement_of(ex)
    fam, var = None, None
    for pat, f, v in FAMILY_RULES:
        if pat.search(ln):
            fam, var = f, v
            break
    if fam and var is None:
        var = f"{fam}_{impl}"
    flags = []
    if NEGATIVE.search(ln):
        flags.append("negative")
    if PAUSED.search(ln):
        flags.append("pause")
    if EXPLOSIVE.search(ln):
        flags.append("explosive")
    if ex.mode == "H":
        flags.append("isometric")
    uni = "per_side" if PER_SIDE.search(ln) else "alternating" if ALTERNATING.search(ln) else None
    if ex.mode in ("C", "E"):
        load_sem = "time"
    elif ex.mode == "D":
        load_sem = "per_hand" if ("farmera" in ln or "suitcase" in ln) else "distance"
    elif impl == "band":
        load_sem = "band"
    elif ex.f > 0 or ex.mode == "H":
        load_sem = "bodyweight+added"
    elif impl == "db":
        load_sem = "per_hand"
    elif impl == "bb":
        load_sem = "barbell_total"
    elif impl == "machine":
        load_sem = "machine_stack"
    else:
        load_sem = "external"
    ex.rep_profile, ex.r_ref, ex.stair_s = prof, r_ref, stair_s(r_ref) if r_ref > 0 else 1.0
    ex.family, ex.variant, ex.implement = fam, var, impl
    ex.unilateral, ex.load_semantics, ex.quality_flags = uni, load_sem, flags
    ex.effort_model = {"R": "reps_to_failure", "H": "hold_time", "D": "distance", "C": "cardio_time",
                       "E": "cardio_time_pace"}[ex.mode]
    ex.height_rom = ex.mode == "R" and (fam in XPC.HEIGHT_FAMILIES or ("Wielostawowe" in kinds and ex.region != "core"))
    ex.set_mult = (XPC.UNILATERAL_SET_MULT if uni == "per_side" else 1.0) * \
        (XPC.ECCENTRIC_MULT if "negative" in flags else 1.0)
    # podpowiedzi w interfejsie: jawna konwencja liczenia i znaczenia ciężaru
    if uni == "per_side":
        ex.hint += " Powtórzenia / czas podawaj NA JEDNĄ STRONĘ (seria obejmuje obie strony)."
    elif uni == "alternating":
        ex.hint += " Ruch naprzemienny: licz każdą stronę jako osobne powtórzenie (lewa + prawa = 2)."
    if load_sem == "band":
        ex.wlabel = "Opór gumy (kg, opcjonalnie - nie wpływa na XP)"
        ex.hint = "Ćwiczenie z gumą: liczą się powtórzenia; opór gumy zależy od rozciągnięcia, więc nie jest " \
                  "traktowany jak stały ciężar." + (" Powtórzenia podawaj na jedną stronę." if uni == "per_side" else "")
    return ex


def transfer_tau(a, b):
    """Siła transferu możliwości między ćwiczeniami (rozdz. 4.3): wariant tego samego ruchu 0.8, hantle <-> sztanga 0.5,
    podobna kalistenika 0.5, własna masa <-> ciężar 0.3; inne wzorce, maszyny / wyciągi, gumy i negatywy: 0."""
    if a.id == b.id or not a.family or a.family != b.family or a.mode != b.mode:
        return 0.0
    if {"machine", "band", "other"} & {a.implement, b.implement}:
        return 0.0
    if "negative" in a.quality_flags or "negative" in b.quality_flags:
        return 0.0
    if a.variant == b.variant:
        return XPC.TRANSFER_VARIANT if ("pause" in a.quality_flags) == ("pause" in b.quality_flags) \
            else XPC.TRANSFER_CALISTHENICS
    if a.implement == b.implement == "bw":
        return XPC.TRANSFER_CALISTHENICS
    if {a.implement, b.implement} == {"bb", "db"} or a.implement == b.implement:
        return XPC.TRANSFER_IMPLEMENT
    return XPC.TRANSFER_WEAK


for _ex in EXERCISES:
    assign_xp_meta(_ex)
RELATED = {}
for _a in EXERCISES:
    RELATED[_a.id] = [(_b.id, t) for _b in EXERCISES for t in (transfer_tau(_a, _b),) if t > 0]


# --------------------------------------------------------------------------------------
#  NAZWY WYŚWIETLANE I OPISY ĆWICZEŃ (v1.1)
#  Krótkie, konkretne nazwy w interfejsie + jedno-, dwuzdaniowy opis wykonania. Cała logika (reguły trudności,
#  partie, sprzęt, rodziny ruchu, profil XP) jest liczona wcześniej z PEŁNYCH nazw z EXERCISE_TEXT - zmiana nazwy
#  wyświetlanej niczego w niej nie zmienia (ex.full_name = pełna nazwa, ex.name = nazwa wyświetlana, ex.desc = opis).
# --------------------------------------------------------------------------------------
EXERCISE_INFO = r'''
1 | Wyciskanie sztangi leżąc | Ławka płaska: opuść sztangę do dolnej części klatki i wypchnij w górę. Klasyczny bench press.
2 | Wyciskanie sztangi – skos dodatni | Ławka ustawiona głową w górę (30-45°). Mocniej pracuje górna część klatki i przód barków.
3 | Wyciskanie sztangi – skos ujemny | Ławka głową w dół. Akcent na dolną część klatki, mniejszy udział barków.
4 | Wyciskanie sztangi wąsko | Dłonie na szerokość barków, łokcie blisko tułowia. Więcej pracy tricepsów (close-grip bench press).
5 | Wyciskanie leżąc na suwnicy Smitha | Ławka płaska, sztanga prowadzona w szynach suwnicy - stały, bezpieczny tor ruchu.
6 | Wyciskanie na Smithie – skos dodatni | Ławka skośna głową w górę, sztanga prowadzona w szynach suwnicy Smitha.
7 | Wyciskanie hantli leżąc | Ławka płaska: hantle z boków klatki wypychasz w górę. Większy zakres ruchu niż ze sztangą.
8 | Wyciskanie hantli – skos dodatni | Ławka głową w górę (30-45°). Akcent na górną część klatki.
9 | Wyciskanie hantli – skos ujemny | Ławka głową w dół. Akcent na dolną część klatki.
10 | Wyciskanie hantli chwytem neutralnym | Ławka płaska, dłonie zwrócone do siebie (chwyt młotkowy). Łagodniejsze dla barków.
11 | Wyciskanie hantla jednorącz leżąc | Jedna hantla na ławce płaskiej, druga ręka wolna. Dodatkowo mocno pracuje brzuch.
12 | Wyciskanie hantli z podłogi | Leżąc na podłodze (floor press): łokcie zatrzymują się na podłodze - krótszy zakres, mocne domknięcie.
13 | Wyciskanie sztangi z podłogi | Leżąc na podłodze (floor press): sztanga startuje, gdy łokcie dotykają podłogi.
14 | Wyciskanie gilotynowe | Sztanga opuszczana w stronę górnej klatki z szeroko rozłożonymi łokciami. Tylko lekki ciężar i z asekuracją.
15 | Rozpiętki z hantlami leżąc | Ławka płaska, ręce lekko ugięte: rozkładasz hantle szeroko na boki i łączysz nad klatką (flyes).
16 | Rozpiętki z hantlami – skos dodatni | Rozpiętki na ławce ustawionej głową w górę - akcent na górną część klatki.
17 | Rozpiętki na maszynie | Maszyna butterfly (pec deck): siedząc łączysz ramiona przed sobą.
18 | Rozpiętki na bramie – linki z góry | Linki z górnych bloczków bramy ściągasz łukiem w dół i do środka.
19 | Rozpiętki na bramie – linki z dołu | Linki z dolnych bloczków prowadzisz łukiem w górę do środka - akcent na górną część klatki.
20 | Wyciskanie na maszynie siedząc | Maszyna chest press: siedząc z oparciem wypychasz uchwyty przed siebie.
21 | Wyciskanie na maszynie Hammer – skos | Maszyna dźwigniowa Hammer Strength, wyciskanie po skosie w górę.
22 | Wyciskanie landmine oburącz | Półsztanga z jednym końcem w podłodze: stojąc wypychasz drugi koniec przed siebie i w górę.
23 | Wyciskanie landmine jednorącz | Klęcząc, jedną ręką wypychasz koniec półsztangi w górę i w przód.
24 | Pullover z hantlem | Leżąc w poprzek lub wzdłuż ławki, przenosisz hantlę trzymaną oburącz za głowę i z powrotem nad klatkę.
25 | Svend press | Stojąc ściskasz talerz między dłońmi i wypychasz go przed siebie. Akcent na środek klatki.
26 | Pompki | Klasyczne pompki w podporze przodem (push-ups), ciało w linii prostej. Dodatkowy ciężar (plecak, kamizelka) wpisz w polu kg.
27 | Pompki szerokie | Dłonie wyraźnie szerzej niż barki - więcej pracy klatki, mniej tricepsów.
28 | Pompki diamentowe | Dłonie złączone pod klatką (kciuki i palce wskazujące tworzą romb). Mocno pracuje triceps.
29 | Pompki z nogami w górze | Stopy na ławce lub krześle (decline push-ups). Trudniejsze, akcent na górną klatkę i barki.
30 | Pompki z rękami w górze | Dłonie na ławce, stole lub parapecie (incline push-ups). Łatwiejsza wersja pompek.
31 | Dipy na poręczach | W podporze na poręczach uginasz łokcie, opuszczając się, i wypychasz w górę (dips). Dodatkowy ciężar wpisz w polu kg.
33 | Pompki na kółkach gimnastycznych | Dłonie na niestabilnych kółkach - dużo więcej stabilizacji niż w zwykłych pompkach.
34 | Rozpiętki na kółkach | W podporze na kółkach rozsuwasz ręce na boki i ściągasz z powrotem. Bardzo trudne - zacznij z kolan.
35 | Pompki łucznicze | Szeroki rozstaw: schodzisz nad jedną rękę, druga pozostaje prosta w bok (archer push-ups).
36 | Pompki na jednej ręce | Pełna pompka na jednej ręce, nogi rozstawione szeroko dla równowagi.
37 | Pompki z klaśnięciem | Eksplozywne wybicie z podłogi i klaśnięcie w dłonie w powietrzu.
38 | Pompki pseudo planche | Dłonie przy biodrach, palce na boki lub w tył, ciało mocno pochylone w przód. Mocno obciąża barki.
39 | Pompki hinduskie | Z pozycji "psa z głową w dół" nurkujesz klatką nisko w przód i unosisz ją w górę (dive bombers).
40 | Pompki z gumą | Guma oporowa przełożona przez plecy, końce pod dłońmi - opór rośnie przy wyprostowaniu rąk.
41 | Pompki na uchwytach | Na uchwytach do pompek (push-up bars) - głębsze zejście i proste nadgarstki.
42 | Pompki z pauzą | W każdym powtórzeniu zatrzymaj się na 2-3 sekundy tuż nad podłogą.
43 | Pompki negatywowe | Bardzo wolne opuszczanie (3-5 s), powrót do góry dowolnie, np. z kolan. Dla początkujących.
44 | Pompki na pięściach | Podpór na zaciśniętych pięściach zamiast na dłoniach - wzmacnia nadgarstki.
46 | Martwy ciąg | Klasyczny martwy ciąg (deadlift) ze sztangą z podłogi, stopy na szerokość bioder, plecy proste.
47 | Martwy ciąg sumo | Bardzo szeroki rozstaw stóp, chwyt między kolanami. Więcej pracy bioder i ud, mniej pleców.
48 | Martwy ciąg z deficytu | Stoisz na podwyższeniu (talerz, platforma) - dłuższy zakres ruchu od podłogi.
49 | Martwy ciąg z podwyższenia | Rack pull: sztanga startuje z podpórek na wysokości kolan - krótszy ruch, większy ciężar.
50 | Martwy ciąg z trap barem | Sztanga heksagonalna: stoisz w środku, chwyt neutralny po bokach. Łagodniejszy dla dolnego odcinka pleców.
51 | Wiosłowanie sztangą | W opadzie tułowia przyciągasz sztangę nachwytem do brzucha, plecy proste (barbell row).
52 | Wiosłowanie sztangą podchwytem | Jak wiosłowanie w opadzie, ale podchwytem i z tułowiem nieco wyżej (Yates row). Więcej bicepsa.
53 | Wiosłowanie Pendlay | Z poziomego opadu dynamicznie przyciągasz sztangę z podłogi i odkładasz ją po każdym powtórzeniu.
54 | Wiosłowanie T-bar | Półsztanga z uchwytem między nogami, przyciągana w opadzie tułowia do klatki.
55 | Wiosłowanie hantlem jednorącz | Kolano i dłoń oparte o ławkę, drugą ręką przyciągasz hantlę do biodra.
56 | Wiosłowanie hantlami w opadzie | Dwie hantle przyciągane jednocześnie w opadzie tułowia.
57 | Wiosłowanie hantlami leżąc na skosie | Leżąc przodem na ławce skośnej przyciągasz hantle - bez obciążania lędźwi.
58 | Wiosłowanie sztangą leżąc (seal row) | Leżąc przodem na wysokiej ławce przyciągasz sztangę spod ławki do jej spodu.
59 | Ściąganie drążka szeroko | Wyciąg górny, szeroki nachwyt: ściągasz drążek do górnej części klatki (lat pulldown).
60 | Ściąganie drążka podchwytem | Wyciąg górny, wąski podchwyt - więcej pracy bicepsa.
61 | Ściąganie wyciągu – uchwyt V | Wyciąg górny z uchwytem trójkątnym (chwyt neutralny), ściąganie do klatki.
62 | Ściąganie wyciągu jednorącz | Wyciąg górny, jedna ręka z pojedynczym uchwytem - lepsze czucie mięśnia.
63 | Ściąganie linki na prostych rękach | Wyciąg górny: prostymi rękami prowadzisz linkę łukiem od głowy do bioder ("narciarz", straight-arm pulldown).
64 | Wiosłowanie siedząc – uchwyt V | Wyciąg dolny z uchwytem trójkątnym: siedząc przyciągasz go do brzucha (seated cable row).
65 | Wiosłowanie siedząc – szeroki drążek | Wyciąg dolny z szerokim drążkiem - akcent na górę pleców.
66 | Wiosłowanie na maszynie Hammer | Maszyna dźwigniowa Hammer Strength: siedząc przyciągasz uchwyty.
67 | Wiosłowanie na maszynie z oparciem | Siedząc z klatką opartą o poduszkę przyciągasz uchwyty maszyny - bez obciążania lędźwi.
68 | Szrugsy ze sztangą | Sztanga przed udami: unosisz barki prosto w górę do uszu (shrugs, mięsień czworoboczny).
69 | Szrugsy ze sztangą za plecami | Sztanga trzymana za pośladkami, unoszenie barków w górę.
70 | Szrugsy z hantlami | Hantle w opuszczonych rękach, stojąc unosisz barki w górę.
71 | Szrugsy z hantlami siedząc | Jak szrugsy z hantlami, w siadzie na ławce - bez pomocy nóg.
72 | Skłony ze sztangą (good morning) | Sztanga na plecach: pochylasz tułów z prostymi plecami i lekko ugiętymi kolanami, wracasz biodrami.
73 | Wyprosty na ławce rzymskiej | Biodra na poduszce ławki rzymskiej: opuszczasz tułów i prostujesz do linii ciała (hyperextensions).
74 | Wyprosty na ławce rzymskiej z talerzem | Jak wyprosty na ławce rzymskiej, z talerzem trzymanym przy klatce. Ciężar talerza wpisz w kg.
75 | Podciąganie nachwytem | Klasyczne podciąganie na drążku (pull-ups), dłonie nieco szerzej niż barki. Dodatkowy ciężar wpisz w polu kg.
76 | Podciąganie szerokim nachwytem | Dłonie wyraźnie szerzej niż barki - akcent na najszersze mięśnie grzbietu.
77 | Podciąganie podchwytem | Dłonie skierowane do siebie (chin-ups) - więcej pracy bicepsa.
78 | Podciąganie wąskim podchwytem | Dłonie blisko siebie, podchwyt.
79 | Podciąganie chwytem neutralnym | Dłonie zwrócone do siebie na równoległych uchwytach.
80 | Podciąganie chwytem mieszanym | Jedna dłoń nachwytem, druga podchwytem; zmieniaj strony między seriami.
82 | Podciąganie z gumą | Guma oporowa pod stopą lub kolanem pomaga wyciągnąć ciało. Wersja dla początkujących.
83 | Podciąganie negatywowe | Wskakujesz brodą nad drążek i opuszczasz się jak najwolniej (3-5 s).
84 | Zwis z brodą nad drążkiem | Izometria: utrzymujesz górną pozycję podciągnięcia na czas.
85 | Podciąganie łucznicze | Podciągasz się w stronę jednej ręki, druga prosta wzdłuż drążka (archer pull-ups).
86 | Podciąganie do mostka | Podciągasz się wyżej, aż klatka dotknie drążka (chest-to-bar).
87 | Podciąganie z nogami w L | Proste nogi trzymane poziomo przed sobą przez całe podciąganie (L-sit pull-ups).
88 | Wiosłowanie australijskie | Pod niskim drążkiem lub stołem, ciało proste: przyciągasz klatkę do drążka (australian pull-ups).
89 | Wiosłowanie australijskie podchwytem | Jak wiosłowanie australijskie, dłonie podchwytem - więcej bicepsa.
90 | Wiosłowanie australijskie – nogi w górze | Stopy na podwyższeniu, ciało poziomo - trudniejsza wersja.
91 | Wiosłowanie na kółkach | Wiosłowanie odwrotne pod kółkami gimnastycznymi; im bardziej poziomo, tym trudniej.
92 | Podciąganie na kółkach | Podciąganie na kółkach gimnastycznych - dłonie mogą się swobodnie obracać.
93 | Podciąganie na ręcznikach | Chwyt za ręczniki przewieszone przez drążek - bardzo mocno pracuje chwyt.
94 | Superman | Leżąc na brzuchu unosisz jednocześnie ręce, klatkę i nogi. Wzmacnia mięśnie wzdłuż kręgosłupa.
95 | Wiosłowanie z gumą | Siedząc z gumą zaczepioną o stopy lub punkt przed sobą przyciągasz ją do brzucha.
96 | Ściąganie gumy z góry | Guma zaczepiona wysoko: ściągasz ją do klatki jak drążek wyciągu górnego.
97 | Muscle-up na drążku | Wejście siłowe: z dynamicznego podciągnięcia przechodzisz nad drążek do podporu na prostych rękach.
98 | Muscle-up na kółkach | Wejście siłowe na kółkach gimnastycznych (ring muscle-up), wymaga chwytu "false grip".
99 | Wyciskanie żołnierskie (OHP) | Stojąc wyciskasz sztangę od obojczyków nad głowę; pośladki i brzuch napięte.
100 | Wyciskanie sztangi nad głowę siedząc | Jak wyciskanie żołnierskie, ale w siadzie z oparciem - bez pomocy nóg.
101 | Wyciskanie sztangi zza karku | Sztanga opuszczana za głowę do wysokości uszu. Wymaga dobrej mobilności barków.
102 | Push press | Wyciskanie sztangi nad głowę z krótkim ugięciem i wybiciem z nóg - pozwala użyć większego ciężaru.
103 | Wyciskanie hantli stojąc | Hantle od wysokości barków wyciskane nad głowę w pozycji stojącej.
104 | Wyciskanie hantli siedząc | Na ławce z oparciem wyciskasz hantle nad głowę.
105 | Wyciskanie hantla jednorącz stojąc | Jedna hantla nad głowę; brzuch pracuje, żeby tułów nie przechylał się w bok.
106 | Arnoldki | Hantle zaczynają przed twarzą (dłonie do siebie) i obracają się podczas wyciskania nad głowę.
107 | Wyciskanie nad głowę na maszynie | Maszyna shoulder press: siedząc wypychasz uchwyty w górę.
108 | Wyciskanie nad głowę na Smithie | Siedząc na ławce wyciskasz sztangę suwnicy Smitha nad głowę.
109 | Wznosy hantli bokiem | Stojąc unosisz hantle bokiem do wysokości barków, łokcie lekko ugięte (lateral raises - środkowa część barków).
110 | Wznosy hantli bokiem siedząc | Wznosy bokiem w siadzie - trudniej pomagać sobie bujaniem.
111 | Wznosy bokiem leżąc na skosie | Leżąc bokiem na ławce skośnej unosisz hantlę jedną ręką - stałe napięcie barku.
112 | Wznosy bokiem na wyciągu | Linka z dolnego bloczka, unosisz ją jedną ręką bokiem do wysokości barku.
113 | Wznosy bokiem na maszynie | Maszyna do wznosów bokiem (lateral raise machine).
114 | Wznosy hantli w przód | Na przemian unosisz hantle przed sobą do wysokości barków (przednia część barków).
115 | Wznosy sztangi w przód | Sztanga trzymana nachwytem, unoszona prostymi rękami przed siebie.
116 | Wznosy talerza w przód | Talerz trzymany jak kierownica, unoszony przed siebie do wysokości oczu.
117 | Wznosy w przód na wyciągu | Linka z dolnego bloczka unoszona prostą ręką przed siebie.
118 | Podciąganie sztangi do brody | Szeroki chwyt: sztanga prowadzona blisko tułowia do wysokości klatki, łokcie wysoko (upright row).
119 | Podciąganie hantli do brody | Hantle prowadzone wzdłuż tułowia w górę, łokcie wysoko (upright row).
120 | Odwrotne rozpiętki z hantlami | W opadzie tułowia rozkładasz hantle na boki - tylna część barków.
121 | Odwrotne rozpiętki na skosie | Leżąc przodem na ławce skośnej rozkładasz hantle na boki.
122 | Odwrotne rozpiętki na maszynie | Maszyna reverse pec deck: siedząc przodem do oparcia rozkładasz ramiona na boki.
123 | Face pull na wyciągu | Linkę z górnego bloczka przyciągasz do twarzy, łokcie wysoko i na boki.
124 | Krzyżowanie linek w tył | Stojąc w bramie, skrzyżowane linki z górnych bloczków rozciągasz na boki i w tył - tył barków.
125 | Wyciskanie kettlebella jednorącz | Stojąc wyciskasz kettlebell od barku nad głowę.
126 | Wyciskanie kettlebella dnem do góry | Kettlebell trzymany dnem do góry (bottoms-up) - mocna praca chwytu i stabilizacji barku.
127 | Pompki pike | Biodra wysoko (odwrócone V), opuszczasz głowę między dłonie - pompki na barki.
128 | Pompki pike – nogi w górze | Stopy na krześle lub ławce, biodra wysoko - krok bliżej do pompek w staniu na rękach.
129 | Pompki w staniu na rękach przy ścianie | Stanie na rękach z oparciem o ścianę: opuszczasz głowę do podłogi i wypychasz się w górę.
130 | Pompki w staniu na rękach | Wolnostojące pompki w staniu na rękach (HSPU), bez ściany. Poziom elitarny.
131 | Negatywy pompek w staniu na rękach | Przy ścianie powoli opuszczasz się z wyprostu do głowy przy podłodze.
132 | Stanie na rękach przy ścianie | Utrzymanie stania na rękach z oparciem o ścianę - na czas.
133 | Wejścia po ścianie | Z podporu przodem wchodzisz stopami po ścianie do stania na rękach i schodzisz (wall walks).
134 | Wznosy bokiem z gumą | Guma pod stopami, unosisz ręce bokiem do wysokości barków.
135 | Wznosy w przód z gumą | Guma pod stopami, unosisz ręce przed siebie do wysokości barków.
136 | Wyciskanie gumy nad głowę | Guma pod stopami, stojąc wypychasz uchwyty nad głowę.
137 | Face pull z gumą | Guma zaczepiona na wysokości twarzy: przyciągasz ją do twarzy z łokciami wysoko.
138 | Odwrotne rozpiętki na kółkach | Odchylony w tył na kółkach rozkładasz ręce na boki lub w literę Y.
139 | Pompki pike na poręczach | Pompki z biodrami wysoko i dłońmi na poręczach lub paraletkach - głębsze zejście głową.
141 | Uginanie ramion ze sztangą | Stojąc uginasz ręce (barbell curl) ze sztangą prostą trzymaną podchwytem, łokcie przy tułowiu.
142 | Uginanie ramion ze sztangą łamaną | Uginanie ze sztangą łamaną (EZ) - wygodniejsze dla nadgarstków.
143 | Uginanie ramion na modlitewniku | Ramiona oparte na pulpicie modlitewnika - bez bujania, izolacja bicepsa.
144 | Uginanie ze sztangą przy ścianie | Plecy i łokcie oparte o ścianę - ścisła technika bez bujania (strict curl).
145 | Uginanie ramion z hantlami | Stojąc uginasz hantle, obracając dłonie wnętrzem do góry (supinacja).
146 | Uginanie hantli na ławce skośnej | Siedząc odchylony na ławce skośnej, ręce za tułowiem - mocne rozciągnięcie bicepsa.
147 | Uginanie młotkowe | Hantle chwytem neutralnym, kciuki w górę (hammer curls) - biceps i przedramię.
148 | Uginanie młotkowe w poprzek tułowia | Hantla prowadzona chwytem młotkowym w stronę przeciwnego barku (cross-body).
149 | Uginanie w oparciu o udo | Siedząc, łokieć oparty o wewnętrzną stronę uda - uginasz jedną ręką (concentration curl).
150 | Uginanie hantli leżąc na skosie | Leżąc przodem na ławce skośnej, ręce zwisają pionowo w dół (spider curls).
151 | Uginanie na wyciągu – drążek | Prosty drążek na dolnym bloczku wyciągu, uginanie stojąc.
152 | Uginanie na wyciągu – sznur | Sznur na dolnym bloczku wyciągu, uginanie chwytem młotkowym.
153 | Uginanie na wyciągu tyłem (Bayesian) | Stojąc tyłem do wyciągu, ręka za tułowiem - mocne rozciągnięcie bicepsa.
154 | Uginanie na bramie z góry | Stojąc w środku bramy uginasz obie ręce w stronę głowy z górnych bloczków.
155 | Uginanie na maszynie | Maszyna do uginania ramion (biceps curl machine).
156 | Uginanie sztangi nachwytem | Uginanie ze sztangą trzymaną nachwytem (reverse curls) - biceps i przedramię.
157 | Uginanie Zottman | Hantle w górę podchwytem, na górze obrót dłoni i powolne opuszczanie nachwytem.
158 | Podciąganie podchwytem na biceps | Wąski podchwyt, łokcie lekko w przód - ruch skupiony na bicepsach.
159 | Uginanie na kółkach | Odchylony w tył na kółkach uginasz ręce, przyciągając dłonie do czoła.
160 | Uginanie pod niskim drążkiem | Ciało ukośnie pod niskim drążkiem: przyciągasz się samym uginaniem łokci (body curls).
161 | Uginanie z gumą | Guma pod stopami, uginanie ramion stojąc.
162 | Uginanie młotkowe z gumą | Guma pod stopami, uginanie chwytem neutralnym (kciuki w górę).
164 | Uginanie izometryczne z ręcznikiem | Ręcznik przytrzymany stopą: ręka ciągnie go w zgięciu z maksymalną siłą - opór stawiasz sam.
165 | Wyciskanie francuskie – sztanga łamana | Leżąc na ławce opuszczasz sztangę łamaną do czoła, zginając tylko łokcie (skull crushers).
166 | Wyciskanie francuskie za głowę | Leżąc opuszczasz prostą sztangę za głowę i prostujesz ręce.
167 | Wyciskanie francuskie hantlami | Leżąc opuszczasz hantle chwytem neutralnym obok głowy i prostujesz ręce.
168 | Wyciskanie francuskie hantla siedząc | Siedząc, jedna hantla trzymana oburącz za głową - prostujesz ręce w górę.
169 | Wyciskanie francuskie jednorącz | Siedząc, jedną ręką prostujesz hantlę zza głowy w górę.
170 | Prostowanie ramion na wyciągu – sznur | Wyciąg górny ze sznurem (pushdown): prostujesz ręce w dół i rozchylasz końce sznura.
171 | Prostowanie ramion na wyciągu – drążek | Wyciąg górny z prostym drążkiem trzymanym nachwytem.
172 | Prostowanie ramion na wyciągu – drążek V | Wyciąg górny z drążkiem łamanym w kształcie V.
173 | Prostowanie na wyciągu podchwytem | Wyciąg górny, drążek trzymany podchwytem.
174 | Prostowanie ramienia na wyciągu jednorącz | Wyciąg górny, jedna ręka - linka bez uchwytu lub z pojedynczym uchwytem.
175 | Prostowanie ramienia nad głową na wyciągu | Tyłem do wyciągu prostujesz rękę z linką nad głową - długa głowa tricepsa.
176 | Kickbacks z hantlem | W opadzie tułowia prostujesz rękę z hantlem w tył, łokieć nieruchomo przy tułowiu.
177 | Kickbacks na wyciągu | Jak kickbacks z hantlem, ale z linką dolnego wyciągu - stałe napięcie.
178 | Dipy na maszynie | Maszyna dip machine: siedząc wypychasz uchwyty w dół.
179 | JM press | Hybryda wyciskania wąskiego i francuskiego: sztanga opuszczana w stronę brody, łokcie skierowane w przód.
180 | Tate press | Leżąc z hantlami nad klatką: łokcie na boki, hantle opadają do klatki i wracają siłą tricepsów.
181 | Pompki wąskie | Dłonie na szerokość barków, łokcie prowadzone blisko tułowia - akcent na triceps.
184 | Dipy na ławce | Dłonie za sobą na ławce lub krześle: opuszczasz biodra, zginając łokcie (bench dips).
185 | Dipy na ławce – nogi w górze | Dipy na ławce ze stopami na drugim podwyższeniu - trudniejsza wersja.
186 | Prostowanie ramion z ciężarem ciała | Dłonie na niskim drążku lub blacie: opuszczasz czoło pod drążek i prostujesz łokcie.
187 | Prostowanie ramion na kółkach | Jak prostowanie z ciężarem ciała, ale z dłońmi na kółkach gimnastycznych.
188 | Pompki tygrysie | Z podporu na przedramionach przechodzisz do podporu na dłoniach, prostując łokcie (tiger bend).
189 | Prostowanie ramion z gumą w dół | Guma zaczepiona o drążek lub drzwi: prostujesz ręce w dół jak na wyciągu.
190 | Prostowanie ramion z gumą za głową | Guma pod stopą lub za plecami: prostujesz ręce nad głową.
191 | Uginanie nadgarstków podchwytem | Siedząc, przedramiona na udach, sztanga podchwytem: zginasz nadgarstki w górę.
192 | Uginanie nadgarstków nachwytem | Jak wyżej, sztanga nachwytem - prostowniki przedramion.
193 | Uginanie nadgarstka z hantlem | Jedna ręka, przedramię oparte - ruch tylko w nadgarstku.
194 | Spacer farmera | Idziesz z ciężkimi hantlami lub kettlebellami w opuszczonych rękach. Wpisz dystans i ciężar na rękę.
195 | Spacer z talerzami w szczypcach | Talerze trzymane chwytem szczypcowym (pinch grip) w opuszczonych rękach - na dystans.
196 | Zwis na drążku | Swobodny zwis na prostych rękach (dead hang) - na czas.
197 | Zwis na drążku jednorącz | Zwis na jednej ręce - na czas.
198 | Zwis na grubym uchwycie | Zwis na pogrubionym drążku lub z nakładkami (fat grips) - na czas.
199 | Nawijanie ciężarka (wrist roller) | Obracając drążek nadgarstkami nawijasz linkę z ciężarkiem i ją odwijasz.
200 | Ściskacz do dłoni | Ściskanie sprężynowego ściskacza (hand gripper) do pełnego zamknięcia.
201 | Przysiad ze sztangą | Sztanga wysoko na plecach (back squat, high bar), przysiad co najmniej do równoległej ud z podłogą.
202 | Przysiad ze sztangą – low bar | Sztanga niżej na plecach, tułów bardziej pochylony - więcej pracy bioder (styl trójbojowy).
203 | Przysiad przedni | Sztanga z przodu na barkach (front squat), tułów pionowo - akcent na czworogłowe.
204 | Przysiad do skrzyni | Siadasz na skrzynię lub ławkę za sobą i wstajesz (box squat).
205 | Przysiad ze sztangą z pauzą | W każdym powtórzeniu pauza 2-3 s w dolnej pozycji.
206 | Przysiad kielichowy (goblet) | Hantla lub kettlebell trzymany przy klatce, przysiad z pionowym tułowiem.
207 | Przysiad na suwnicy Smitha | Przysiad ze sztangą prowadzoną w szynach suwnicy.
208 | Przysiad na maszynie hack | Maszyna hack squat: plecy oparte, przysiad po skosie.
209 | Przysiad na maszynie pendulum | Maszyna wahadłowa - przysiad z ruchem po łuku.
210 | Suwnica (leg press) – stopy nisko | Wypychanie platformy nogami; stopy nisko - więcej pracy czworogłowych.
211 | Suwnica (leg press) – stopy wysoko | Stopy wysoko i szeroko na platformie - więcej pośladków i tyłu uda.
212 | Suwnica jednonóż | Wypychanie platformy suwnicy jedną nogą.
213 | Prostowanie nóg na maszynie | Siedząc prostujesz nogi w kolanach (leg extensions) - izolacja czworogłowych.
214 | Prostowanie nogi na maszynie jednonóż | Prostowanie nóg na maszynie, jedną nogą.
215 | Wykroki chodzone ze sztangą | Sztanga na plecach: idziesz długimi krokami, opuszczając tylne kolano nad podłogę.
216 | Wykroki chodzone z hantlami | Hantle w rękach, wykroki w marszu.
217 | Zakroki ze sztangą | Sztanga na plecach: krok w tył do wykroku i powrót.
220 | Przysiad bułgarski ze sztangą | Tylna stopa na ławce, przysiad na przedniej nodze ze sztangą na plecach.
221 | Przysiad bułgarski na Smithie | Przysiad bułgarski ze sztangą suwnicy Smitha.
223 | Hip thrust ze sztangą | Łopatki oparte o ławkę, sztanga na biodrach - wypychasz biodra w górę.
224 | Hip thrust na maszynie | Wypychanie bioder w górę na dedykowanej maszynie.
225 | Odwodzenie nogi w tył na wyciągu | Mankiet na kostce: prostą nogą odpychasz linkę w tył (cable kickbacks) - pośladki.
226 | Odwodzenie nóg na maszynie | Siedząc rozsuwasz uda na boki (abduktor) - zewnętrzna część pośladków.
227 | Przywodzenie nóg na maszynie | Siedząc ściągasz uda do środka (adduktor) - wewnętrzna strona ud.
228 | Przysiad sissy na maszynie | Pięty i łydki zablokowane, odchylasz się w tył, zginając kolana - izolacja czworogłowych.
229 | Martwy ciąg rumuński (RDL) | Sztanga zjeżdża wzdłuż ud do połowy piszczeli, biodra w tył, kolana lekko ugięte - tył uda i pośladki.
230 | Martwy ciąg rumuński z hantlami | Martwy ciąg rumuński z hantlami zamiast sztangi.
231 | Martwy ciąg rumuński jednonóż | Stojąc na jednej nodze pochylasz się z hantlą, druga noga odchodzi prosto w tył.
232 | Martwy ciąg na prostych nogach | Nogi prawie proste, sztanga opuszczana niżej niż w RDL (stiff-legged deadlift).
233 | Uginanie nóg leżąc | Maszyna: leżąc przodem przyciągasz pięty do pośladków (lying leg curl).
234 | Uginanie nóg siedząc | Maszyna do uginania nóg w siadzie (seated leg curl).
235 | Uginanie nogi stojąc | Maszyna: stojąc uginasz jedną nogę w kolanie.
236 | Uginanie nóg z hantlem leżąc | Leżąc przodem na ławce, hantla między stopami - przyciągasz ją do pośladków.
237 | GHR (glute-ham raise) | Na ławce GHR opuszczasz tułów w przód i wracasz siłą tyłu uda.
238 | Przysiady | Przysiady bez sprzętu (air squats). Dodatkowy ciężar wpisz w polu kg.
239 | Przysiady z wyskokiem | Z przysiadu dynamiczny wyskok w górę (jump squats).
240 | Przysiady sumo | Bardzo szeroki rozstaw stóp, palce na zewnątrz - więcej pracy przywodzicieli i pośladków.
241 | Przysiady wąskie | Stopy blisko siebie - akcent na mięśnie czworogłowe.
242 | Przysiady z pauzą | W każdym powtórzeniu pauza 2-3 s w dolnej pozycji.
243 | Przysiad pistolet | Przysiad na jednej nodze, druga prosta przed sobą (pistol squat).
244 | Przysiad jednonóż do krzesła | Na jednej nodze siadasz na krzesło lub ławkę i wstajesz - łatwiejsza wersja pistoletu.
245 | Przysiad krewetkowy | Na jednej nodze, druga zgięta i trzymana za stopę z tyłu (shrimp squat).
246 | Przysiad kozacki | Szeroki rozkrok: przenosisz ciężar na jedną nogę w głębokim przysiadzie, druga prosta w bok.
247 | Przysiad sissy | Na palcach odchylasz tułów w tył, wysuwając kolana do przodu - bez maszyny.
248 | Krzesełko przy ścianie | Plecy o ścianę, uda poziomo jak na krześle - utrzymanie na czas (wall sit).
249 | Wykroki w miejscu | Krok w przód do wykroku i powrót (lunges), z hantlami lub bez.
250 | Wykroki z przeskokiem | Z wykroku wyskakujesz i zmieniasz nogi w powietrzu (jumping lunges).
251 | Zakroki w miejscu | Krok w tył do wykroku i powrót, z hantlami lub bez.
252 | Przysiad bułgarski | Tylna stopa na ławce lub krześle, przysiad na przedniej nodze (z hantlami lub bez).
253 | Wskoki na skrzynię | Wyskok obunóż na skrzynię lub stabilną ławkę (box jumps).
254 | Wejścia na skrzynię | Wchodzisz jedną nogą na podwyższenie i prostujesz ją (step-ups), z hantlami lub bez.
255 | Mostek biodrowy | Leżąc na plecach, stopy na podłodze - unosisz biodra w górę (glute bridge).
256 | Mostek biodrowy jednonóż | Mostek biodrowy z jedną nogą uniesioną w powietrzu.
257 | Mostek biodrowy – stopy w górze | Stopy na ławce lub krześle - większy zakres ruchu.
258 | Opady nordyckie | Klęcząc z zablokowanymi piętami powoli opadasz tułowiem w przód (nordic curls) - tył uda.
259 | Uginanie nóg na ślizgaczach | Leżąc z biodrami w górze przyciągasz pięty na ślizgaczach lub ręczniku do pośladków.
261 | Wspięcia na palce na maszynie | Stojąc na maszynie z ciężarem na barkach unosisz się na palce (calf raises).
262 | Wspięcia na palce ze sztangą | Sztanga na plecach, wspięcia stojąc - najlepiej z palcami na podwyższeniu.
263 | Wspięcia na palce na Smithie | Wspięcia na palce ze sztangą suwnicy Smitha.
264 | Wspięcia na palce siedząc | Maszyna z obciążeniem na kolanach - akcent na głębszy mięsień łydki (płaszczkowaty).
265 | Wspięcia na suwnicy (leg press) | Odpychasz platformę suwnicy samymi palcami stóp (calf press).
266 | Wspięcia na palce na schodku | Obunóż na krawędzi schodka lub krawężnika - pełny zakres ruchu.
267 | Wspięcia jednonóż na schodku | Na jednej nodze na krawędzi schodka, z hantlą lub bez.
268 | Ośle wspięcia | Tułów pochylony w przód i oparty, wspięcia na palce (donkey calf raises).
269 | Unoszenie palców stóp | Plecy o ścianę, pięty na podłodze - unosisz palce stóp (tibialis raises). Wzmacnia przód goleni.
270 | Allachy | Klęcząc przed wyciągiem górnym ze sznurem przy głowie zwijasz tułów w dół (cable crunch).
271 | Brzuszki na maszynie | Maszyna do skłonów tułowia w siadzie (ab crunch machine).
272 | Unoszenie nóg w zwisie | Wisząc na drążku unosisz proste nogi do poziomu.
273 | Nogi do drążka (toes-to-bar) | W zwisie unosisz nogi, aż stopy dotkną drążka.
274 | Unoszenie kolan w zwisie | W zwisie na drążku podciągasz ugięte kolana do klatki.
275 | Unoszenie nóg na poręczach | Podpór na przedramionach na poręczach (kapitan Morgan) - unosisz nogi lub kolana.
276 | Kółko ab z kolan | Klęcząc toczysz kółko przed siebie i wracasz, trzymając napięty brzuch (ab wheel rollout).
277 | Kółko ab ze stóp | Rollout z kółkiem z pozycji na stopach - wersja bardzo zaawansowana.
278 | Pallof press | Stojąc bokiem do wyciągu wypychasz linkę przed klatkę i nie pozwalasz się skręcić (antyrotacja).
279 | Drwal na wyciągu | Linkę z górnego bloczka przeciągasz po skosie w dół przez tułów (woodchopper).
280 | Skłony boczne z hantlem | Stojąc z hantlą w jednej ręce pochylasz się w bok i wracasz - mięśnie skośne brzucha.
281 | Skłony boczne na ławce rzymskiej | Bokiem na ławce rzymskiej opuszczasz i unosisz tułów.
282 | Brzuszki na ławce skośnej | Głowa niżej niż nogi (skos ujemny) - trudniejsze brzuszki.
283 | Brzuszki z talerzem | Brzuszki z talerzem na klatce lub za głową. Ciężar talerza wpisz w kg.
284 | Landmine 180 | Trzymasz oburącz koniec półsztangi i przenosisz go łukiem z boku na bok przed sobą - rotacja tułowia.
285 | Deska (plank) | Podpór na przedramionach, ciało w linii prostej - na czas.
286 | Deska na dłoniach | Podpór przodem na prostych rękach (high plank) - na czas.
287 | Deska bokiem | Podpór bokiem na przedramieniu (side plank) - na czas.
288 | Deska z unoszeniem rąk i nóg | W desce na zmianę unosisz rękę i przeciwną nogę - na czas.
289 | Deska RKC | Deska z maksymalnym napięciem wszystkich mięśni (łokcie ciągnięte do stóp) - krótko i bardzo intensywnie.
290 | Hollow body | Leżąc na plecach unosisz łopatki i proste nogi, lędźwie przyklejone do podłogi - na czas.
291 | Kołyska hollow body | W pozycji hollow body bujasz się w przód i w tył.
292 | L-sit na podłodze | W podporze na dłoniach lub paraletkach trzymasz proste nogi poziomo - na czas.
293 | L-sit w zwisie | Wisząc na drążku trzymasz proste nogi poziomo - na czas.
294 | Wycieraczki w zwisie | W zwisie, ze stopami przy drążku, przenosisz nogi z boku na bok (windshield wipers).
295 | Wycieraczki leżąc | Leżąc na plecach, nogi proste w pionie - opuszczasz je na boki.
296 | Smocza flaga | Leżąc na ławce i trzymając się jej za głową, opuszczasz całe sztywne ciało od barków (dragon flag).
297 | Brzuszki | Unosisz łopatki nad podłogę, lędźwie zostają przyklejone (crunches).
298 | Siady z leżenia | Pełne brzuszki: z leżenia do siadu (sit-ups).
299 | Scyzoryki | Jednocześnie unosisz proste nogi i tułów, sięgając dłońmi do stóp (V-ups).
300 | Scyzoryki naprzemienne | Ręka sięga do przeciwnej nogi, strony na zmianę.
301 | Rowerek | Leżąc, łokieć do przeciwnego kolana na zmianę, nogi pracują jak na rowerze (bicycle crunches).
302 | Skręty rosyjskie | Siedząc z uniesionymi nogami skręcasz tułów na boki (russian twists), z ciężarem lub bez.
303 | Nożyce pionowe | Leżąc na plecach, proste nogi nad podłogą - na zmianę w górę i w dół.
304 | Nożyce poziome | Leżąc na plecach, proste nogi nad podłogą krzyżujesz poziomo.
305 | Martwy robak | Leżąc na plecach wyciągasz przeciwną rękę i nogę, lędźwie przy podłodze (dead bug).
306 | Ptaszek-piesek | W klęku podpartym wyciągasz przeciwną rękę i nogę (bird dog).
307 | Wspinaczka (mountain climbers) | W podporze przodem szybko przyciągasz kolana do klatki na zmianę.
308 | Wspinaczka po skosie | Jak mountain climbers, ale kolano do przeciwnego łokcia.
309 | Próżnia brzuszna | Po pełnym wydechu wciągasz brzuch maksymalnie w stronę kręgosłupa (stomach vacuum) - na czas.
310 | Spacer z walizką | Idziesz z ciężarem w jednej ręce, trzymając tułów prosto (suitcase carry) - na dystans.
311 | Burpees | Padnij-powstań: przysiad, wyrzut nóg do podporu, powrót i wyskok w górę.
312 | Burpees z pompką i wyskokiem | Burpees z pełną pompką w podporze i wysokim wyskokiem.
313 | Burpees z przeskokiem | Po każdym burpees przeskakujesz bokiem nad sztangą lub skrzynią.
314 | Thrusters ze sztangą | Przysiad przedni płynnie przechodzący w wyciśnięcie sztangi nad głowę.
315 | Thrusters z hantlami | Thrusters z hantlami lub kettlebellami.
316 | Zarzut sztangi (power clean) | Dynamiczne wyrwanie sztangi z podłogi na barki z przodu (ćwiczenie olimpijskie).
317 | Podrzut sztangi (clean & jerk) | Zarzut sztangi na klatkę, potem dynamiczny wyrzut nad głowę (bój olimpijski).
318 | Rwanie sztangi | Jednym ruchem z podłogi nad głowę, szerokim chwytem (snatch, bój olimpijski).
319 | Swing kettlebellem | Wymach kettlebella oburącz do wysokości klatki siłą bioder.
320 | Swing kettlebellem jednorącz | Wymach kettlebella jedną ręką siłą bioder.
321 | Tureckie wstawanie | Z leżenia do stania z kettlebellem lub hantlą nad głową na prostej ręce i z powrotem (Turkish get-up).
322 | Man makers | Pompka na hantlach + wiosłowanie każdą ręką + zarzut + wyciśnięcie nad głowę = jedno powtórzenie.
323 | Liny bojowe | Fale i uderzenia ciężkimi linami (battle ropes) - na czas.
324 | Rzuty piłką o ziemię | Unosisz piłkę lekarską nad głowę i z całej siły rzucasz ją o podłogę (slam ball).
325 | Wall balls | Przysiad z piłką lekarską i wyrzut piłki do celu na ścianie przy wstawaniu.
326 | Pchanie sanek | Pchasz obciążone sanki (sled push) - wpisz dystans i ciężar.
327 | Ciągnięcie sanek | Ciągniesz obciążone sanki na linie lub pasie (sled pull) - wpisz dystans i ciężar.
328 | Przewracanie opony | Podnosisz i przewracasz dużą oponę (tire flips).
329 | Uderzenia młotem w oponę | Uderzenia ciężkim młotem w oponę, na zmianę z obu stron.
330 | Skakanka | Skakanie na skakance - na czas.
331 | Skakanka – podwójne przeskoki | Dwa obroty skakanki na jeden skok (double unders) - liczba skoków.
332 | Pajacyki | Skoki z rozkładaniem rąk i nóg (jumping jacks) - na czas.
333 | Bieg w miejscu z kolanami | Bieg w miejscu z wysokim unoszeniem kolan (high knees) - na czas.
334 | Chód niedźwiedzia | Na czworakach z kolanami tuż nad podłogą (bear crawl) - na dystans.
335 | Chód kraba | Podpór tyłem na dłoniach i stopach, poruszasz się w przód lub w tył (crab walk) - na dystans.
336 | Sprinty | Krótkie sprinty, np. 50-200 m - wpisz dystans i czas.
337 | Podbiegi | Wbiegnięcia po schodach lub pod górkę - na czas.
338 | Ergometr wioślarski | Wiosłowanie na ergometrze - dystans w metrach i czas.
339 | Rower powietrzny (air bike) | Rower z wentylatorem i ruchomymi rączkami (Assault / Air Bike) - na czas.
340 | SkiErg | Ergometr narciarski: ściągasz uchwyty z góry w dół, pochylając tułów - dystans i czas.
341 | Bieganie | Bieg - wpisz dystans i czas.
342 | Bieg interwałowy | Przeplatanie szybkich odcinków i truchtu (HIIT), na bieżni lub w terenie.
343 | Bieg terenowy | Bieg po szlakach i nierównym terenie (trail running).
344 | Bieżnia | Bieg lub marsz na bieżni mechanicznej.
345 | Marsz | Spacer lub szybki marsz.
346 | Nordic walking | Marsz z kijami.
347 | Wędrówka górska | Wędrówka po górach i szlakach (hiking).
348 | Rower | Jazda na rowerze szosowym lub miejskim.
349 | Rower górski (MTB) | Jazda na rowerze w terenie.
350 | Rower stacjonarny | Rower stacjonarny lub zajęcia spinning.
351 | Pływanie | Pływanie dowolnym stylem - dystans i czas.
352 | Orbitrek | Trening na orbitreku.
353 | Rolki | Jazda na rolkach lub łyżworolkach.
354 | Stepper | Maszyna schodowa (stepper / StairMaster) - na czas.
355 | Tabata / HIIT | Trening interwałowy, np. 20 s pracy / 10 s przerwy - na czas.
356 | Aerobik / taniec | Zajęcia aerobowe lub taniec - na czas.
357 | Gry zespołowe | Piłka nożna, koszykówka, siatkówka i inne - na czas.
358 | Boks / sztuki walki | Trening na worku, tarczach lub sparingi - na czas.
'''


def _apply_exercise_info():
    info = {}
    for line in EXERCISE_INFO.strip().splitlines():
        num, name, desc = (p.strip() for p in line.split("|"))
        info[int(num)] = (name, desc)
    for ex in EXERCISES:
        ex.full_name = ex.name
        ex.name, ex.desc = info.get(ex.id, (ex.name, ""))
        ex.name_n = norm(ex.name)
        ex.search = " ".join((ex.name_n, norm(ex.full_name), norm(ex.desc), ex.search))
    return info


EX_INFO = _apply_exercise_info()
_OLD_NAMES = sorted((e for e in EXERCISES if e.full_name != e.name), key=lambda e: -len(e.full_name))
_OLD_NAME_RE = re.compile("|".join(re.escape(e.full_name) for e in _OLD_NAMES)) if _OLD_NAMES else None
_OLD_TO_NEW = {e.full_name: e.name for e in _OLD_NAMES}

# --------------------------------------------------------------------------------------
#  TAGI DO WYSZUKIWANIA (v2.0)
#  Osobne od tagów silnika XP (ex.tags): sprzęt i gatunek wpływają na model możliwości (implement_of, assign_xp_meta),
#  więc tamte zostają bez zmian. ex.ftags = poprawione tagi tylko do filtrów, wyszukiwarki i opisu ćwiczenia:
#    * "Bez sprzętu" = ćwiczenie nie wymaga żadnego sprzętu (wystarczy podłoga, ściana, krzesło, schodek, ręcznik) -
#      wcześniej tylko część cardio (z błędami: skakanka, pływanie...), a pompki / przysiady / deski były "Własny ciężar",
#    * poprawki rozpoznawania sprzętu (martwy ciąg = sztanga, skakanka, ławka, "hamstring" to nie kółka, itd.),
#    * nowe: Ławka, Przyrządy do chwytu, Uchwyty do pompek, Kijki, Basen, Rolki / łyżwy, Piłka do gry, Worek bokserski,
#    * gatunek "Cardio", miejsce: sprzęt typowo siłowniany = tylko Siłownia, bez sprzętu = także Dom / Park.
# --------------------------------------------------------------------------------------
_F_ADD = [(r"skakan", "Skakanka"), (r"martwy ciąg|rack pulls|stiff-legged", "Sztanga"),
          (r"odwrotne rozpiętki leżąc przodem", "Hantle"), (r"wrist roller|grippers|fat gripz", "Przyrządy do chwytu"),
          (r"push-up bars|na uchwytach", "Uchwyty do pompek"), (r"nordic walking", "Kijki"), (r"pływanie", "Basen"),
          (r"rolki|łyżw", "Rolki / łyżwy"), (r"gra zespołowa", "Piłka do gry"), (r"na worku", "Worek bokserski")]
_F_DROP = [(r"hamstring", "Kółka gimnastyczne"), (r"bez maszyny", "Maszyna"), (r"gum|kółkach", "Wyciąg / linki"),
           (r"wzdłuż tułowia", "Drążek"), (r"martwy ciąg.*hantl|hantl.*martwy ciąg", "Sztanga")]
_F_OPTIONAL = [(r"z hantl\w* lub bez|z hantlem lub bez", "Hantle"), (r"lub w terenie", "Ergometr")]
_F_BENCH = re.compile(r"ławk|ławc|modlitewnik")
_F_BENCH_HOME = re.compile(r"krzesł|skrzyni|skrzynię|ławce tyłem")           # krzesło / skrzynia zamiast ławki
_F_BOX = re.compile(r"skrzyni|skrzynię")
_F_GYM_ONLY = {"Maszyna", "Wyciąg / linki", "Suwnica Smitha", "Sanki", "Opona", "Liny"}
_F_CARDIO = re.compile(r"sprint|niedźwiedzi|kraba|ergometr|skierg|skakan")


def filter_tags(ex):
    """Tagi do filtrów / wyszukiwarki (ex.ftags) - nie wpływają na XP."""
    ln = (getattr(ex, "full_name", None) or ex.name).lower()
    eq = [x for x in ex.tags["sprzet"] if x not in ("Własny ciężar", "Bez sprzętu")]
    eq += [lab for pat, lab in _F_ADD if re.search(pat, ln)]
    if _F_BENCH.search(ln) and not _F_BENCH_HOME.search(ln):
        eq.append("Ławka")
    eq = [x for x in dict.fromkeys(eq) if not any(lab == x and re.search(pat, ln) for pat, lab in _F_DROP)]
    optional = {lab for pat, lab in _F_OPTIONAL if re.search(pat, ln)}
    household = {"Plecak / kamizelka"} | ({"Podwyższenie / skrzynia"} if not _F_BOX.search(ln) else set())
    needs = [x for x in eq if x not in optional and x not in household]
    if not needs:
        eq.insert(0, "Bez sprzętu")
    kinds = list(ex.tags["gatunek"])
    if ex.mode in ("C", "E") or _F_CARDIO.search(ln):
        kinds.append("Cardio")
    place = list(ex.tags["miejsce"])
    if set(needs) & _F_GYM_ONLY:
        place = ["Siłownia"]
    elif not needs and "Dom / Park" not in place:
        place.append("Dom / Park")
    return {"partia": list(ex.tags["partia"]), "gatunek": list(dict.fromkeys(kinds)), "sprzet": eq,
            "obc": list(ex.tags["obc"]), "poziom": list(ex.tags["poziom"]), "miejsce": place}


for _ex in EXERCISES:
    _ex.ftags = filter_tags(_ex)
    _ex.search += " " + norm(" ".join(sum(_ex.ftags.values(), [])))


def rename_text(s):
    """Tekst zapisany przed v1.1 (np. nazwa wpisu, treść zadania) z dawnymi pełnymi nazwami -> nowe nazwy."""
    return _OLD_NAME_RE.sub(lambda m: _OLD_TO_NEW[m.group(0)], s) if (_OLD_NAME_RE and s) else s


def entry_name(h):
    """Nazwa wpisu historii do wyświetlenia: aktualna nazwa ćwiczenia (zapis przechowuje nazwę z chwili zapisu)."""
    ex = EX_BY_ID.get(h.get("ex"))
    return ex.name if ex else rename_text(str(h.get("name", "")))


# ---------- regularność (dni treningowe z dniami regeneracji)
def day_exercise_xp(hist):
    by = {}
    for h in hist:
        if h.get("ex"):
            by[h["date"]] = by.get(h["date"], 0.0) + h.get("xp", 0.0)
    return by


def training_days(hist, before=None):
    """Dni treningowe: min. REG_MIN_XP XP z samych ćwiczeń (bez bonusów) - jedno powtórzenie nie wystarczy."""
    out = []
    for k, v in day_exercise_xp(hist).items():
        if v >= REG_MIN_XP and (before is None or k < before):
            try:
                out.append(date.fromisoformat(k))
            except ValueError:
                pass
    return sorted(out)


def train_chains(days, until):
    """Serie treningowe: dni treningowe połączone dniami regeneracji. Seria trwa, dopóki w każdych 7 kolejnych dniach
    są maks. REG_REST dni bez treningu. Zwraca listę serii [start, ostatni trening, dni treningowe], to, czy ostatnia
    seria trwa w dniu 'until', oraz liczbę dni regeneracji w ostatnich 7 dniach trwającej serii."""
    chains, cur, rest, ds = [], None, [], set(days)
    d = days[0] if days else until + timedelta(days=1)
    while d <= until:
        if d in ds:
            if cur is None:
                cur, rest = [d, d, 0], []
            cur[1], cur[2] = d, cur[2] + 1
        elif cur is not None:
            rest = [r for r in rest if (d - r).days < 7] + [d]
            if len(rest) > REG_REST:
                chains.append(cur)
                cur, rest = None, []
        d += timedelta(days=1)
    if cur:
        chains.append(cur)
        rest = [r for r in rest if (until - r).days < 7]
    return chains, cur is not None, len(rest)


def regularity_state(hist, day):
    """Premia za regularność: +4% za każdy dzień treningowy trwającej serii (liczona od następnego dnia, maks. +20%).
    Do 3 dni regeneracji w tygodniu nie przerywa serii ani nie obniża premii."""
    since = (day - timedelta(days=60)).isoformat()      # 60 dni wystarczy: dłuższa seria i tak ma maks. premię
    days = training_days([h for h in hist if h["date"] >= since], before=day.isoformat())
    chains, alive, rest = train_chains(days, day - timedelta(days=1))
    n = chains[-1][2] if alive else 0
    return dict(n=n, mult=1.0 + min(REG_MAX, REG_STEP * n), rest=rest if alive else 0, alive=alive)


def regularity_info(hist, day):
    st = regularity_state(hist, day)
    return st["n"], st["mult"]


def same_ex_mult(k):
    """Łagodna kara za spamowanie tego samego ćwiczenia w jeden dzień (kolejne serie po 8. i 12.)."""
    return 1.0 if k < 8 else .75 if k < 12 else .5


def epley(load, reps):
    return load if reps <= 1 else load * (1 + min(reps, 12) / 30.0)


def fmt(x):
    x = float(x)
    return str(int(round(x))) if abs(x - round(x)) < 1e-9 else f"{x:.1f}".rstrip("0").rstrip(".")


def fmt_time(sec):
    sec = int(round(sec))
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def set_notes(data, text, now=None):
    """Notatnik profilu (v2.2, na komputerze od v2.3): {"text", "updated"} w danych - przechodzi z profilem.
    Zwraca True, gdy tekst się zmienił (wtedy trzeba zapisać dane). Nie wpływa na XP ani nic innego w grze."""
    text = str(text or "")[:NOTES_MAX]
    if str((data.get("notes") or {}).get("text") or "") == text:
        return False
    data["notes"] = {"text": text, "updated": (now or datetime.now()).isoformat(timespec="seconds")}
    return True


def parse_num(s):
    s = s.strip().replace(",", ".")
    return float(s) if s else 0.0


def parse_time(s, unit):
    s = s.strip().replace(",", ".")
    if not s:
        return 0.0
    if ":" in s:
        parts = s.split(":")
        if len(parts) > 3:
            raise ValueError("zły format czasu")
        sec = 0.0
        for p in parts:
            sec = sec * 60 + float(p)
        return sec
    v = float(s)
    return v * 60 if unit == "min" else v


def fmt_dist(m):
    return f"{m / 1000:.2f} km" if m >= 1000 else f"{fmt(m)} m"


REC_META = {"weight": ("Maks. ciężar", "kg", .5, .02), "reps": ("Maks. powtórzeń w serii", "powt.", 1, .02),
            "e1rm": ("Szac. maks. siła (1RM)", "kg", 1.0, .02), "time": ("Najdłuższy czas", "time", 2, .02),
            "dist": ("Najdłuższy dystans", "m", 5, .02), "tbest": ("Najlepszy czas na dystansie", "time", 1, .02)}
PROFILE_BARS = [("Klatka", 0), ("Plecy", 0), ("Barki", 0), ("Biceps", 0), ("Triceps", 0), ("Przedramiona", 0),
                ("Nogi", 0), ("Czworogłowe", 1), ("Dwugłowe", 1), ("Pośladki", 1), ("Łydki", 1), ("Brzuch / Core", 0)]


def rec_label(key):
    base, _, arg = key.partition("@")
    if base == "tbest":
        n = float(arg)
        return f"Najlepszy czas na {n / 1000:g} km" if n >= 1000 else f"Najlepszy czas na {fmt(n)} m"
    return REC_META[base][0]


def rec_value(key, v):
    unit = REC_META[key.split("@")[0]][1]
    if unit == "time":
        return fmt_time(v)
    if unit == "m" and v >= 1000:
        return f"{v / 1000:.2f} km"
    return f"{fmt(v)} {unit}"


DEFAULT_DATA = {"version": DATA_VERSION,
                "profile": {"name": "Bohater", "sex": "M", "age": 30, "height": 178, "weight": 80.0,
                            "bodyfat": None, "muscle": None, "configured": False},
                "weight_log": [], "total_xp": 0.0, "group_xp": {}, "records": {}, "history": [], "favorites": [], "badges": {}, "quests": {},
                "dungeons": {"runs": {}, "records": {}, "favs": []},
                # v6: drabina progresu (per ćwiczenie), rejestr jednorazowych nagród (PR / progi), dziennik audytu
                "progress": {}, "xp_ledger": {}, "xp_audit": []}


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.data = self.load()

    def load(self):
        d = None
        if self.path.exists():
            try:
                with open(self.path, encoding="utf-8") as f:
                    d = json.load(f)
            except Exception:
                try:
                    os.replace(self.path, self.path.with_suffix(".uszkodzony.bak"))
                except OSError:
                    pass
        base = copy.deepcopy(DEFAULT_DATA)
        if isinstance(d, dict):
            prof = d.get("profile", {})
            for k, v in d.items():
                base[k] = v
            base["profile"] = {**DEFAULT_DATA["profile"], **prof}
        return base

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)


class MemStore:
    """Dane w pamięci bez zapisu na dysk (podgląd cofnięcia wpisu na kopii danych)."""

    def __init__(self, data):
        self.data, self.path = data, None

    def save(self):
        pass


def norm_sets(sets):
    return [dict(reps=int(s.get("reps", 0) or 0), kg=float(s.get("kg", 0) or 0), t=float(s.get("t", 0) or 0),
                 d=float(s.get("d", 0) or 0)) for s in (sets or [])]


def commit_day(h):
    """Dzień, w którym wpis zapisano (znacznik czasu) - masa ciała z tego dnia była wtedy w profilu."""
    try:
        return date.fromisoformat(str(h.get("ts", ""))[:10]).isoformat()
    except ValueError:
        return h["date"]


def purge_undo_traces(d):
    """v1.0: cofnięty wpis nie zostawia śladu - także w dzienniku audytu (usuwa wpisy o dawnych cofnięciach)."""
    a = d.get("xp_audit") or []
    keep = [r for r in a if r.get("type") != "undo"]
    if len(keep) != len(a):
        d["xp_audit"] = keep
        return True
    return False


def xp_audit(d, rec):
    """Dziennik audytu zmian XP (migracje, przeliczenia punktów odniesienia) - maks. 500 ostatnich."""
    a = d.setdefault("xp_audit", [])
    rec.setdefault("at", datetime.now().isoformat(timespec="seconds"))
    a.append(rec)
    if len(a) > 500:
        del a[:len(a) - 500]


class Engine:
    """Silnik XP (wersja danych 6). Cztery OSOBNE źródła XP (rozdz. 3 specyfikacji):
      1. seria   - realna praca treningowa (powtórzenia / czas), względem Twoich możliwości;
      2. progres - jednorazowe nagrody za kolejne progi możliwości (drabina 1.05^k, osobna od wartości serii);
      3. rekord  - bonus za WIELKOŚĆ poprawy najlepszego wyniku (powiązane rekordy jednej serii - częściowo);
      4. cardio  - czas / dystans / tempo, osobny model (bez e1RM).
    Każde źródło zapisuje własny identyfikator zdarzenia w historii (audyt, brak podwójnego naliczenia)."""

    def __init__(self, store):
        self.s = store
        self.bw_override = None      # waga z danego dnia - używane przy przeliczaniu starej historii
        self.replay = False          # przeliczanie historii: progi progresu tylko zaliczane, bez wypłaty wstecz
        self._cap_cache = {}         # (zgodność wsteczna)
        self._obs_cache = {}
        self._memo = {}
        self._bw_now = False         # hipotetycznie cała historia przy obecnej masie ciała (kontrolowany rebaseline)

    def weight_at(self, day):
        """Masa ciała w danym dniu (z historii wagi), inaczej obecna."""
        d, w = self.s.data, None
        log = sorted(d.get("weight_log", []), key=lambda e: e["date"])
        for e in log:
            if e["date"] <= day:
                w = e["weight"]
            else:
                break
        return float(w if w else (log[0]["weight"] if log else d["profile"]["weight"]))

    # ---------- kontekst gracza i wzorce (prior)
    def strength_mass(self, bw=None):
        """Efektywna masa, względem której liczone są wzorce siły (uwzględnia opcjonalny % tłuszczu i % mięśni)."""
        p = self.s.data["profile"]
        bw = float(bw or self.bw_override or p["weight"])
        age, sex, f = float(p["age"]), p["sex"], 1.0
        if p.get("bodyfat"):
            f *= (1 - p["bodyfat"] / 100.0) / (1 - typical_bodyfat(sex, age) / 100.0)
        if p.get("muscle"):
            f *= (p["muscle"] / typical_muscle(sex, age)) ** 0.5
        return bw * clamp(f, .7, 1.4)

    def _bw(self):
        return float(self.bw_override or self.s.data["profile"]["weight"])

    def _ctx(self, ex, bw=None):
        p = self.s.data["profile"]
        bw = float(bw or self._bw())
        region = ex.region if ex.mode == "R" else "cardio"
        return bw, float(p["height"]), age_factor(float(p["age"])), SEX_F[p["sex"]][region], self.strength_mass(bw)

    def ref_1rm(self, ex, bw=None):
        """C0 - wzorzec możliwości (prior, rozdz. 4.1): K_ćwiczenia x (M/80)^0.67 x płeć x wiek (x skład ciała).
        Przy własnej masie różnice płci i wieku są łagodniejsze (^0.6). Wzrostu tu nie ma (tylko korekta h serii)."""
        bw, h, af, sf, sm = self._ctx(ex, bw)
        return ex.r * REF_BW * (sm / REF_BW) ** 0.67 * ((sf * af) ** 0.6 if ex.f > 0 else sf * af)

    def ref_time(self, ex, bw=None):
        """Wzorcowy czas utrzymania (bez obciążenia): T0 x płeć x wiek x (80 / M)^b, b zależne od ćwiczenia."""
        bw_, h, af, sf, sm = self._ctx(ex, bw)
        return ex.tref * sf * af * (REF_BW / bw_) ** ex.bwe

    def model_reps(self, ex, kg=0.0):
        """Ile powtórzeń do upadku przewiduje wzorzec dla Ciebie (ćwiczenia z własną masą: przy danym dociążeniu)."""
        bw = self._ctx(ex)[0]
        load = ex.f * bw + kg if ex.f > 0 else kg
        return reps_at(load / self.ref_1rm(ex)) if load > 0 else 0.0

    def wb_speed(self, ex, bw):
        """Cardio z niesieniem własnej masy: wzorcowe tempo cięższej osoby jest nieco niższe."""
        return clamp((REF_BW / bw) ** .25, .85, 1.1) if ex.wb else 1.0

    @staticmethod
    def set_load(ex, st, bw):
        """Obciążenie efektywne L = f x M + M_dodatkowe (własna masa) albo ciężar. Opór gumy nie jest stałym
        ciężarem - nie wchodzi do L (rozdz. 6.3)."""
        kg = 0.0 if getattr(ex, "load_semantics", "") == "band" else (st.get("kg", 0) or 0)
        return ex.f * bw + kg if ex.f > 0 else kg

    def perf(self, ex, st, bw):
        """Wynik serii jako możliwości: szacowany maks. ciężar na 1 powt. (kg) albo czas utrzymania bez obciążenia (s)."""
        if ex.mode == "R":
            reps, load = st.get("reps", 0) or 0, self.set_load(ex, st, bw)
            return load / rep_intensity(reps) if reps > 0 and load > 0 else 0.0
        if ex.mode == "H":
            return (st.get("t", 0) or 0) * (1.0 + 2.0 * (st.get("kg", 0) or 0) / bw)
        return 0.0

    def ratio_of(self, ex, st, bw=None):
        """Wynik serii względem wzorca (C / C0) - wspólna skala możliwości. Czas utrzymania przeliczany na ekwiwalent
        siły (czas rośnie z siłą ~2.5x szybciej, jak liczba powtórzeń) - osobna skala dla izometrii."""
        bw = float(bw or self._bw())
        p = self.perf(ex, st, bw)
        if p <= 0:
            return 0.0
        if ex.mode == "R":
            return p / self.ref_1rm(ex, bw)
        if ex.mode == "H":
            return (p / self.ref_time(ex, bw)) ** (1.0 / REP_POW)
        return 0.0

    @staticmethod
    def height_mult(ex, h):
        """h = clamp((wzrost/175)^0.6, 0.85, 1.15) - tylko ruchy, w których wzrost wydłuża zakres ruchu."""
        return height_factor(h) if getattr(ex, "height_rom", False) else 1.0

    # ---------- model możliwości (rozdz. 4)
    def _sig(self):
        p, d = self.s.data["profile"], self.s.data
        return (p.get("sex"), p.get("age"), p.get("height"), p.get("weight"), p.get("bodyfat"), p.get("muscle"),
                len(d.get("weight_log", [])), self._bw_now)

    def _obs(self):
        """Obserwacje możliwości: dzienny najlepszy wynik (C / C0) każdego ćwiczenia - liczone przyrostowo."""
        hist = self.s.data["history"]
        c, n, sig = self._obs_cache, len(hist), self._sig()
        ok = bool(c) and c["sig"] == sig and c["n"] <= n and (c["n"] == 0 or hist[c["n"] - 1] is c["last"])
        if ok and c["n"] == n:
            return c["idx"]
        start, idx = (c["n"], c["idx"]) if ok else (0, {})
        self._memo = {}
        wc, pw = {}, float(self.s.data["profile"]["weight"])
        for h in hist[start:]:
            ex = EX_BY_ID.get(h.get("ex"))
            if ex is None or ex.mode not in ("R", "H") or not h.get("sets") or h.get("dg_void"):
                continue                                 # Beta 1.14: etap przejścia „niemożliwego” nie jest obserwacją
            day = h["date"]
            bw = pw if self._bw_now else wc.get(day)
            if bw is None:
                bw = wc[day] = self.weight_at(day)
            best = max(self.ratio_of(ex, st, bw) for st in h["sets"])
            if 0.0 < best <= XPC.RATIO_MAX:          # oczywiste anomalie nie są obserwacją możliwości
                e = idx.setdefault(ex.id, {})
                e[day] = max(e.get(day, 0.0), best)
        self._obs_cache = dict(sig=sig, n=n, last=hist[-1] if hist else None, idx=idx)
        return idx

    @staticmethod
    def _robust(vals):
        """C_hist (rozdz. 4.2): 75. percentyl dziennych wyników z 90 dni - pojedynczy wpis ma ograniczony wpływ, kilka
        słabszych treningów nie obniża możliwości gwałtownie. Szybciej w górę: mediana 3 ostatnich treningów
        (wzrost potwierdzony w 2 z 3)."""
        n = len(vals)
        if not n:
            return None, 0
        q = quantile(vals, XPC.HIST_Q)
        if n >= XPC.HIST_CONFIRM_LAST:
            q = max(q, quantile(vals[-XPC.HIST_CONFIRM_LAST:], .5))
        return q, n

    def _window(self, ex_id, day, include_today=False, extra=0.0):
        e = self._obs().get(ex_id, {})
        lo, hi = (day - timedelta(days=XPC.HIST_DAYS)).isoformat(), day.isoformat()
        items = {k: v for k, v in e.items() if lo <= k < hi or (include_today and k == hi)}
        if include_today and 0.0 < (extra or 0.0) <= XPC.RATIO_MAX:
            items[hi] = max(items.get(hi, 0.0), extra)
        return [items[k] for k in sorted(items)]

    def transfer(self, ex, day):
        """C_transfer (rozdz. 4.3): ważona estymata z podobnych ćwiczeń tej samej rodziny ruchu (siła transferu tau);
        różne wzorce ruchu, maszyny, gumy i negatywy - bez transferu."""
        num = den = tau = 0.0
        for j, t in RELATED.get(ex.id, ()):
            vals = self._window(j, day)
            if vals:
                r, n = self._robust(vals)
                w = t * min(n, XPC.HIST_MIN_OBS)
                num += w * math.log(r)
                den += w
                tau = max(tau, t)
        return (math.exp(num / den), tau) if den > 0 else (None, 0.0)

    def cap_state(self, ex, day, include_today=False, extra=0.0):
        """Możliwości w ćwiczeniu jako wskaźnik rho = C / C0 (rozdz. 4.4) - średnia geometryczna wzorca (rho = 1),
        historii i transferu z wagami 0.35 / 0.45 x n / 0.20 x tau (brak źródła = waga usunięta, reszta
        znormalizowana; nigdy zero za brak danych). Historia powyżej średniej liczy się wprost (szybciej w górę),
        poniżej - średnia z wzorcem wygładza spadek."""
        self._obs()
        key = (ex.id, day, include_today, round(extra or 0.0, 9))
        hit = self._memo.get(key)
        if hit:
            return hit
        vals = self._window(ex.id, day, include_today, extra)
        rho_h, n = self._robust(vals)
        rho_t, tau = self.transfer(ex, day) if ex.mode in ("R", "H") else (None, 0.0)
        wp, wh, wt = XPC.CAP_W_PROFILE, XPC.CAP_W_HIST * n, (XPC.CAP_W_TRANSFER * tau if rho_t else 0.0)
        num = (wh * math.log(rho_h) if n else 0.0) + (wt * math.log(rho_t) if rho_t else 0.0)
        rho_b = math.exp(num / (wp + wh + wt))
        rho_u = rho_h if (n >= XPC.HIST_TRUST_N and rho_h > rho_b) else rho_b
        res = dict(rho_u=rho_u, rho_blend=rho_b, rho_h=rho_h, rho_t=rho_t, tau=tau, n=n, w=(wp, wh, wt))
        self._memo[key] = res
        return res

    def general_level(self, ex, day):
        """Ogólny poziom użytkownika w tej samej okolicy ciała (mediana C/C0 innych ćwiczeń z historią z 90 dni).
        Używany WYŁĄCZNIE jako zabezpieczenie pierwszego wpisu nowego ćwiczenia (punkt odniesienia w górę): zawyżenie
        możliwości nigdy nie podnosi XP serii, więc nie jest to transfer siły, który dałoby się wykorzystać."""
        lo, hi = (day - timedelta(days=XPC.HIST_DAYS)).isoformat(), day.isoformat()
        kind = lambda e: "bw" if (e.mode == "H" or e.f > 0) else "ext"     # własna masa vs ciężar zewnętrzny
        vals = []
        for j, obs in self._obs().items():
            e2 = EX_BY_ID[j]
            if j == ex.id or e2.region != ex.region or e2.mode not in ("R", "H") or kind(e2) != kind(ex):
                continue
            if any(lo <= k <= hi for k in obs):                 # także inne ćwiczenia zapisane już tego dnia
                vals.append(self.cap_state(e2, day, include_today=True)["rho_u"])
        return quantile(vals, .5) ** XPC.GENERAL_SHRINK if len(vals) >= XPC.GENERAL_MIN_EX else None

    def _rho_units(self, ex, rho):
        return self.ref_1rm(ex) * rho if ex.mode == "R" else self.ref_time(ex) * rho ** REP_POW

    def capacity(self, ex):
        """(zgodność) Aktualne możliwości w jednostkach ćwiczenia (kg 1RM / s); 0 = brak historii."""
        if ex.mode not in ("R", "H"):
            return 0.0
        cs = self.cap_state(ex, date.today(), include_today=True)
        return self._rho_units(ex, cs["rho_u"]) if cs["n"] else 0.0

    def start_capacity(self, ex):
        """(zgodność) Punkt odniesienia przed serią: możliwości, ale nie mniej niż wzorzec."""
        if ex.mode not in ("R", "H"):
            return 0.0
        return self._rho_units(ex, max(1.0, self.cap_state(ex, date.today())["rho_u"]))

    def ref_value(self, ex):
        """F_ref - wartość referencyjnej serii / aktywności BEZ premii siły: podstawa bonusów za rekord i progres
        (premia siły nie jest liczona drugi raz)."""
        bw, h, af, sf, sm = self._ctx(ex)
        De = d_eff(ex.D)
        if ex.mode == "R":
            return XPC.F0 * De * fail_scale(ex.r_ref) * self.height_mult(ex, h) * ex.set_mult
        if ex.mode == "H":
            return XPC.F0 * De * fail_scale(ex.r_ref) * ex.set_mult
        if ex.mode == "D":
            return XPC.F0 * De
        wbm = clamp((bw / REF_BW) ** .2, .9, 1.1) if (ex.mode == "C" and ex.wb) else 1.0
        return CARDIO_XP * XP_UNIT * ex.cw * ex.D * (1.0 / (sf * af)) ** 0.5 * wbm

    # ---------- XP jednej serii (przed premią za regularność i karą za spam tego samego ćwiczenia)
    def set_eval(self, ex, st, rho=1.0, r_floor=1.0):
        """XP serii przy wskaźniku możliwości rho = C / C0 (dla serii >= 1: poniżej wzorca liczy się wzorzec - niski
        rekord NIE podbija wartości serii, postęp początkujących nagradza osobna drabina progresu).
        Zwraca: xp, F = wartość serii do granicy możliwości, amount = prognoza (powt. / s), pos = koniec serii /
        prognoza, capped = zadziałał bezpiecznik 10 x F, ref = wartość referencyjna bez premii siły."""
        bw, h, af, sf, sm = self._ctx(ex)
        De = d_eff(ex.D)
        m = ex.mode
        if m == "R":
            reps = int(st.get("reps", 0) or 0)
            load = self.set_load(ex, st, bw)
            if reps <= 0 or load <= 0:
                return dict(xp=0.0, F=0.0, amount=0.0, pos=0.0, capped=False, ref=0.0)
            c0 = self.ref_1rm(ex, bw)
            c = max(c0 * clamp(rho, 1.0, XPC.RHO_MAX), load / rep_intensity(max(1.0, r_floor)))
            R = max(1.0, reps_at(load / c))
            # F = F0 x D_eff x (R/10)^0.12 x h x (C/C0)^2  (rozdz. 5.1)
            F = XPC.F0 * De * fail_scale(R) * self.height_mult(ex, h) * (c / c0) ** XPC.STRENGTH_EXP * ex.set_mult
            xp = F * rep_sum(reps, R, ex.stair_s) / stair_sum(R, ex.stair_s)
            amount, pos = R, reps / R
        elif m == "H":
            t = float(st.get("t", 0) or 0)
            if t <= 0:
                return dict(xp=0.0, F=0.0, amount=0.0, pos=0.0, capped=False, ref=0.0)
            lf = 1.0 + 2.0 * (st.get("kg", 0) or 0) / bw            # dociążenie skraca możliwy czas
            rc = clamp(rho, 1.0, XPC.RHO_MAX)
            T = max(1.0, self.ref_time(ex, bw) * rc ** REP_POW / lf)
            F = XPC.F0 * De * fail_scale(T / 3.0) * rc ** XPC.STRENGTH_EXP * ex.set_mult
            xp = F * hold_integral(t, T, ex.stair_s) / hold_integral(T, T, ex.stair_s)   # schodki w sekundach
            amount, pos = T, t / T
        elif m == "D":
            kg, t, dist = st.get("kg", 0) or 0, float(st.get("t", 0) or 0), float(st.get("d", 0) or 0)
            wm = 1.0
            if ex.wref > 0:
                wref = ex.wref * REF_BW * (sm / REF_BW) ** 0.67 * sf * af
                wm = clamp(kg / wref, .25, 3.0) ** 1.2
            fi = 1.0
            if ex.vref > 0 and t > 0 and dist > 0:
                fi = intensity_factor((dist / t) / (ex.vref * sf * af * self.wb_speed(ex, bw)))
            F = XPC.F0 * De * wm * fi
            x = dist / ex.dref
            xp = F * cardio_integral(x, .05) / cardio_integral(1.0, .05)
            amount, pos = ex.dref, x
        else:                                                        # C / E - cardio na czas (i tempo)
            t, dist = float(st.get("t", 0) or 0), float(st.get("d", 0) or 0)
            fi = 1.0
            if m == "E" and ex.vref > 0 and dist > 0 and t > 0:
                fi = intensity_factor((dist / t) / (ex.vref * sf * af * self.wb_speed(ex, bw)))
            F = self.ref_value(ex) * fi
            x, step = t / CARDIO_T, 10.0 / CARDIO_T
            xp = F * cardio_integral(x, step) / cardio_integral(1.0, step)
            amount, pos = CARDIO_T, x
        capped = xp > XPC.SET_XP_CAP * F
        if capped:
            XP_LOG.warning("Bezpiecznik XP serii: %s %s - %.0f XP obcięte do %.0f (10 x F)", ex.name, st, xp,
                           XPC.SET_XP_CAP * F)
            xp = XPC.SET_XP_CAP * F
        return dict(xp=xp, F=F, amount=amount, pos=pos, capped=capped, ref=self.ref_value(ex))

    def set_value(self, ex, st):
        """Wartość pojedynczej serii względem Twoich dotychczasowych możliwości (bez regularności)."""
        return self.evaluate(ex, [st], date.today(), ideal=True)["sets"][0]["raw"]

    # ---------- rekordy (rozdz. 8)
    def candidates(self, ex, sets, old):
        bw = self._bw()
        band = ex.load_semantics == "band"
        c = {}

        def put(key, val, detail, lower=False):
            if key not in c or (val < c[key][0] if lower else val > c[key][0]):
                c[key] = (val, detail, lower)
        wmax = max([0.0 if band else s["kg"] for s in sets] + [(old.get("weight") or {}).get("value", 0)])
        for s in sets:
            reps, kg, t, d = s["reps"], (0.0 if band else s["kg"]), s["t"], s["d"]
            if ex.mode == "R":
                if kg > 0:
                    put("weight", kg, f"{fmt(kg)} kg × {reps}")
                if ex.f > 0:
                    if kg == 0:
                        put("reps", reps, "bez obciążenia")
                    else:
                        put("e1rm", epley(ex.f * bw + kg, reps), f"+{fmt(kg)} kg × {reps}")
                else:
                    put("e1rm", epley(kg, reps), f"{fmt(kg)} kg × {reps}")
                    if wmax <= 0 or kg >= .6 * wmax:
                        put("reps", reps, f"{reps} powt. @ {fmt(kg)} kg")
            elif ex.mode == "H":
                put("time", t, fmt_time(t) + (f" (+{fmt(kg)} kg)" if kg else ""))
                if kg > 0:
                    put("weight", kg, f"{fmt(kg)} kg × {fmt_time(t)}")
            elif ex.mode == "D":
                put("dist", d, f"{fmt(d)} m" + (f" @ {fmt(kg)} kg" if kg else ""))
                if kg > 0:
                    put("weight", kg, f"{fmt(kg)} kg × {fmt(d)} m")
                if t > 0 and d > 0:
                    put(f"tbest@{int(round(d))}", t, f"{fmt_time(t)} na {fmt(d)} m", lower=True)
            elif ex.mode == "E":
                put("time", t, f"{fmt_time(t)} · {fmt_dist(d)}")
                put("dist", d, f"{fmt_dist(d)} w {fmt_time(t)}")
                for std in ex.stds:
                    if d > 0 and abs(d - std) / std <= .03:
                        put(f"tbest@{std}", t * std / d, f"{fmt_time(t)} na {fmt_dist(d)}", lower=True)
            else:
                put("time", t, fmt_time(t) + (f", {fmt(d)} m" if d else ""))
                if d > 0:
                    put("dist", d, f"{fmt(d)} m w {fmt_time(t)}")
        return c

    def pr_level(self, ex, key, val, best_ratio):
        """u = wynik / wzorzec - do łagodnej korekty poziomu osiągnięcia m(u)."""
        if ex.mode in ("R", "H"):
            return best_ratio
        base = key.split("@")[0]
        bw, h, af, sf, sm = self._ctx(ex)
        v = ex.vref * sf * af * self.wb_speed(ex, bw) if ex.vref else 0.0
        if base == "time":
            return val / CARDIO_T
        if base == "dist":
            return val / (v * CARDIO_T) if (ex.mode == "E" and v) else val / ex.dref if (ex.mode == "D" and ex.dref) \
                else 1.0
        if base == "tbest" and v and val > 0:
            return float(key.split("@")[1]) / v / val
        return 1.0

    def pr_eval(self, ex, sets, old, best_ratio=0.0):
        """Rekordy osobiste: pierwszy wpis nie jest PR. Bonus = F_ref x 4 x z^1.2 x m(u), z = a ln(nowy / stary) liczone
        od wartości, za którą ostatnio zapłacono (mikro-poprawy poniżej progu nie płacą, ale się sumują). Powiązane
        rekordy jednej grupy: 100% / 35% / 20% / 10%. Skok z > 1 - premia ograniczona, wpis do potwierdzenia."""
        ledger = self.s.data.get("xp_ledger") or {}
        f_ref = self.ref_value(ex)
        items = []
        for key, (val, detail, lower) in self.candidates(ex, sets, old).items():
            o = old.get(key)
            grp = pr_group(ex, key)
            if o is None:
                items.append(dict(key=key, new=val, old=None, detail=detail, first=True, ok=False, bonus=0, raw=0,
                                  z=0.0, group=grp, suspect=False, paid=None))
                continue
            better = val < o["value"] if lower else val > o["value"]
            if not better:
                continue
            pv = o.get("paid", o["value"])
            gain = (pv - val) if lower else (val - pv)
            min_abs, min_rel = XPC.PR_MIN[key.split("@")[0]]
            ok = gain >= min_abs - 1e-9 and pv > 0 and gain / pv >= min_rel - 1e-9
            z = rec_z(ex, key, pv, val) if ok else 0.0
            raw = pr_raw(z, self.pr_level(ex, key, val, best_ratio)) if ok else 0.0
            items.append(dict(key=key, new=val, old=o["value"], detail=detail, first=False, ok=ok, bonus=0, raw=raw,
                              z=z, group=grp, suspect=z > XPC.PR_Z_CAP, pre=f_ref * raw, paid=val if ok else pv))
        groups = {}
        for it in items:
            if it["ok"]:
                groups.setdefault(it["group"], []).append(it)
        for lst in groups.values():
            lst.sort(key=lambda i: -i["pre"])
            for n, it in enumerate(lst):
                it["w"] = XPC.PR_GROUP_WEIGHTS[min(n, len(XPC.PR_GROUP_WEIGHTS) - 1)]
                it["evid"] = f"pr:{ex.id}:{it['key']}:{it['new']:.6g}"
                it["dup"] = it["evid"] in ledger
                it["bonus"] = 0 if it["dup"] else int(round(it["pre"] * it["w"]))
        return items

    # ---------- drabina progresu (rozdz. 7)
    @staticmethod
    def _no_progress():
        return dict(steps=[], xp=0, pending=0, warmup=False, index=None, k=None, n=0, state=None)

    @staticmethod
    def ladder_k(rho):
        """Najwyższy zaliczony próg k: rho >= 1.05^k x (1 + margines)."""
        return int(math.floor(math.log(max(rho, 1e-6) / (1.0 + XPC.PROGRESS_MARGIN)) / math.log(XPC.PROGRESS_STEP)
                              + 1e-9))

    def ladder_reward(self, ex, k):
        """B_k: do poziomu wzorca stała nagroda ~ jedna standardowa seria (F0 x D_eff x q); powyżej rosnąca
        0.5 x F x r_k^2 (F bez premii siły), nie mniejsza niż poniżej wzorca (ciągłość)."""
        r = XPC.PROGRESS_STEP ** k
        base = XPC.F0 * d_eff(ex.D) * XPC.PROGRESS_BEGINNER_Q
        if r <= 1.0 + 1e-9:
            return int(round(base))
        return int(round(max(base, XPC.PROGRESS_ADVANCED_COEFF * self.ref_value(ex) * r * r)))

    def progress_eval(self, ex, day, best_ratio):
        """Progres = wygładzone możliwości PO tym wpisie (r = C / C0) przekraczają kolejne progi 1.05^k. Każdy próg płatny
        raz na zawsze (zapis w danych). Pierwsze 3 treningi ćwiczenia ustalają punkt odniesienia (bez nagrody);
        maks. 2 progi na ćwiczenie dziennie - zaległe są wypłacane w kolejnych treningach, jeśli wynik się potwierdzi."""
        out = self._no_progress()
        if ex.mode not in ("R", "H") or best_ratio <= 0:
            return out
        d = self.s.data
        st = (d.get("progress") or {}).get(str(ex.id))
        cs = self.cap_state(ex, day, include_today=True, extra=best_ratio)
        rho, n = cs["rho_u"], cs["n"]
        k_now = self.ladder_k(rho)
        day_s = day.isoformat()
        new = copy.deepcopy(st) if st else dict(claimed=k_now, base=k_now, since=day_s, days={})
        out.update(index=rho, k=k_now, n=n, state=new)
        if st is None or n <= XPC.HIST_MIN_OBS or self.replay:
            new["claimed"] = max(new["claimed"], k_now)          # punkt odniesienia / przeliczenie - bez wypłaty
            out["warmup"] = st is None or n <= XPC.HIST_MIN_OBS
            return out
        claimed = new["claimed"]
        pending = k_now - claimed
        if pending <= 0:
            return out
        days = new.setdefault("days", {})
        used = days.get(day_s, 0)
        take = min(pending, max(0, XPC.MAX_PROGRESS_STEPS_PER_DAY - used))
        ledger = d.get("xp_ledger") or {}
        steps = []
        for k in range(claimed + 1, claimed + 1 + take):
            evid = f"lad:{ex.id}:{k}"
            dup = evid in ledger
            steps.append(dict(k=k, r=XPC.PROGRESS_STEP ** k, evid=evid, dup=dup, xp=0 if dup else self.ladder_reward(ex, k)))
        tot = sum(s["xp"] for s in steps)
        if len(steps) >= 2 and XPC.PROGRESS_COMBO > 0:
            out["combo"] = int(round(tot * XPC.PROGRESS_COMBO))
            tot += out["combo"]
        new["claimed"] = claimed + take
        if take:
            days[day_s] = used + take
        keep = (day - timedelta(days=XPC.PROGRESS_KEEP_DAYS)).isoformat()
        new["days"] = {k: v for k, v in days.items() if k >= keep}
        out.update(steps=steps, xp=int(tot), pending=pending - take)
        return out

    # ---------- wycena wpisu
    def evaluate(self, ex, sets, day, ideal=False):
        """Wycena wpisu (bez zapisu): XP serii (x regularność, x kara za spam) + rekordy + progres (+ odkrycie = 0).
        ideal=True: sama wartość serii (szacunki zadań i dungeonów) - bez regularności, rekordów i progresu."""
        d = self.s.data
        hist, day_s = d["history"], day.isoformat()
        old = d["records"].get(str(ex.id), {})
        sets_today = 0 if ideal else sum(len(h["sets"]) for h in hist if h["date"] == day_s and h["ex"] == ex.id)
        n_reg, m_reg = (0, 1.0) if ideal else regularity_info(hist, day)
        bw = self._bw()
        cs, rho, r_floor = None, 1.0, 1.0
        if ex.mode in ("R", "H"):
            cs = self.cap_state(ex, day)
            today = self._obs().get(ex.id, {}).get(day_s, 0.0)
            rho = max(1.0, cs["rho_u"], today)
            if cs["n"] == 0 and today <= 0:          # pierwszy wpis bez danych o możliwościach
                r_floor = max(1.0, XPC.FIRST_ENTRY_R_FLOOR * ex.r_ref)
                gl = self.general_level(ex, day)     # ochrona przed "farmieniem" nowych ćwiczeń przez silne osoby
                if gl:
                    rho = max(rho, min(gl, XPC.RHO_MAX))
        out, base, best = [], 0.0, 0.0
        for i, st in enumerate(sets):
            r_set = self.ratio_of(ex, st, bw) if ex.mode in ("R", "H") else 0.0
            ev = self.set_eval(ex, st, rho, r_floor)
            if 0.0 < r_set <= XPC.RATIO_MAX:
                rho = max(rho, r_set)               # kolejna seria tego dnia liczona już względem tej
                best = max(best, r_set)
            raw = max(0.0, ev["xp"])
            m_ex = 1.0 if ideal else same_ex_mult(sets_today + i)
            base += raw * m_ex * m_reg
            out.append(dict(xp=raw * m_ex * m_reg, raw=raw, m_ex=m_ex, m_day=1.0, amount=ev["amount"], pos=ev["pos"],
                            F=ev["F"], capped=ev["capped"], ratio=r_set))
        items = [] if ideal else self.pr_eval(ex, sets, old, best)
        rec_bonus = sum(i["bonus"] for i in items)
        first_time = not old and not any(h["ex"] == ex.id for h in hist)
        disc = int(round(XPC.DISCOVERY_FRAC * base)) if first_time else 0
        prog = self._no_progress() if ideal else self.progress_eval(ex, day, best)
        src = "cardio" if ex.mode in ("C", "D", "E") else "set"
        return dict(sets=out, base=base, records=items, rec_bonus=rec_bonus, discovery=disc, first_time=first_time,
                    m_reg=m_reg, n_reg=n_reg, progress=prog, progress_bonus=prog["xp"], cap=cs, best_ratio=best,
                    xp_src={src: base, "pr": rec_bonus, "progress": prog["xp"], "discovery": disc},
                    total=base + rec_bonus + disc + prog["xp"])

    # ---------- zapis
    def _spread(self, award, weights, undo):
        for g, w in weights.items():
            self.s.data["group_xp"][g] = self.s.data["group_xp"].get(g, 0.0) + award * w
            undo["groups"][g] = undo["groups"].get(g, 0.0) + award * w

    def commit(self, ex, sets, day, res, extra=None, save=True):
        """Zapis wpisu. Idempotentny: wpis o tym samym identyfikatorze (eid) nie zostanie zapisany ani wypłacony drugi
        raz. Jednorazowe nagrody (rekordy, progi progresu) trafiają do rejestru xp_ledger. Zwraca True / False."""
        d = self.s.data
        day_s = day.isoformat()
        extra = dict(extra or {})
        ts = extra.pop("ts", None) or datetime.now().isoformat(timespec="seconds")
        eid = extra.pop("eid", None) or make_eid(day_s, ex.id, [dict(s) for s in sets], ts,
                                                  {k: extra[k] for k in ("dungeon", "stage") if k in extra})
        if any(h.get("eid") == eid for h in d["history"]):
            XP_LOG.info("Pominięto ponowne przetworzenie wpisu %s (%s)", eid, ex.name)
            return False
        prog = res.get("progress") or self._no_progress()
        pbonus = int(prog.get("xp", 0))
        award = res["base"] + res["rec_bonus"] + res["discovery"] + pbonus
        undo = {"records": {}, "groups": {}, "total": award,
                "progress": copy.deepcopy((d.get("progress") or {}).get(str(ex.id))), "ledger": []}
        recs = d["records"].setdefault(str(ex.id), {})
        for it in res["records"]:
            undo["records"][it["key"]] = copy.deepcopy(recs.get(it["key"]))
            r = {"value": it["new"], "date": day_s, "detail": it["detail"]}
            if it.get("paid") is not None and abs(it["paid"] - it["new"]) > 1e-9:
                r["paid"] = it["paid"]
            recs[it["key"]] = r
        if not recs:
            d["records"].pop(str(ex.id), None)
        if prog.get("state") is not None:
            d.setdefault("progress", {})[str(ex.id)] = prog["state"]
        ledger = d.setdefault("xp_ledger", {})
        src = "cardio" if ex.mode in ("C", "D", "E") else "set"
        events = [dict(id=f"{src}:{eid}", src=src, xp=round(res["base"], 1))]
        for it in res["records"]:
            if it.get("ok") and it.get("evid") and not it.get("dup"):
                ledger[it["evid"]] = dict(xp=it["bonus"], date=day_s, eid=eid, src="pr")
                undo["ledger"].append(it["evid"])
                events.append(dict(id=it["evid"], src="pr", xp=it["bonus"]))
        for s in prog.get("steps", []):
            if not s.get("dup"):
                ledger[s["evid"]] = dict(xp=s["xp"], date=day_s, eid=eid, src="progress")
                undo["ledger"].append(s["evid"])
                events.append(dict(id=s["evid"], src="progress", xp=s["xp"]))
        if prog.get("combo"):
            events.append(dict(id=f"combo:{eid}", src="progress", xp=prog["combo"]))
        if res["discovery"]:
            events.append(dict(id=f"disc:{ex.id}", src="discovery", xp=res["discovery"]))
        self._spread(award, ex.gw, undo)
        d["total_xp"] = d.get("total_xp", 0.0) + award
        entry = dict(date=day_s, ts=ts, ex=ex.id, name=ex.name, sets=[dict(s) for s in sets], xp=round(res["base"], 1),
                     bonus=int(res["rec_bonus"] + res["discovery"] + pbonus),
                     records=[rec_label(i["key"]) for i in res["records"] if i["ok"]], undo=undo, eid=eid,
                     xp_src={src: round(res["base"], 1), "pr": int(res["rec_bonus"]), "progress": pbonus,
                             "discovery": int(res["discovery"])}, events=events)
        diag = (["set_xp_cap"] if any(s.get("capped") for s in res["sets"]) else []) + \
            (["pr_suspect"] if any(i.get("suspect") for i in res["records"]) else [])
        if diag:
            entry["diag"] = diag
        if extra:
            entry.update(extra)
        d["history"].append(entry)
        if save:
            self.s.save()
        return True

    def award_bonus(self, name, xp, day, weights=None, extra=None, save=True, undo_extra=None):
        """Premia bez ćwiczenia (zadania, ukończenie dungeonu) - wpis w historii z ex = 0. undo_extra: dodatkowe dane
        do cofnięcia (np. poprzedni rekord czasu dungeonu)."""
        d = self.s.data
        undo = {"records": {}, "groups": {}, "total": float(xp), **(undo_extra or {})}
        if weights:
            tot = sum(weights.values()) or 1.0
            self._spread(xp, {g: w / tot for g, w in weights.items()}, undo)
        d["total_xp"] = d.get("total_xp", 0.0) + xp
        ts = (extra or {}).get("ts") or datetime.now().isoformat(timespec="seconds")
        entry = dict(date=day.isoformat(), ts=ts, ex=0, name=name, sets=[], xp=0.0, bonus=int(round(xp)), records=[],
                     undo=undo, eid=make_eid(day.isoformat(), 0, [], ts, {"name": name, "n": len(d["history"])}),
                     xp_src={"bonus": int(round(xp))})
        if extra:
            entry.update(extra)
        d["history"].append(entry)
        if save:
            self.s.save()

    # ---------- cofanie wpisów (v1.0): wpis znika z zapisu razem z KAŻDYM swoim śladem
    @staticmethod
    def is_quest_bonus(h):
        """Nagroda za zadanie (wpis bez ćwiczenia) - wraca sama razem z treningiem, który ją dał."""
        return not h.get("ex") and (bool(h.get("quest")) or str(h.get("name", "")).startswith("Zadanie:"))

    @staticmethod
    def is_dungeon_bonus(h):
        """Premia za ukończenie dungeonu (wpis bez ćwiczenia z identyfikatorem dungeonu)."""
        return not h.get("ex") and bool(h.get("dungeon"))

    def undo_targets(self, i):
        """Wpisy cofane po wybraniu wpisu nr i: sam wpis; premia za ukończenie dungeonu = całe przejście (wszystkie
        etapy z tego dnia). Nagrody za zadanie nie cofa się osobno (None) - znika razem z treningiem, który ją dał."""
        hist = self.s.data["history"]
        h = hist[i]
        if self.is_quest_bonus(h):
            return None
        if self.is_dungeon_bonus(h):
            return [j for j, x in enumerate(hist) if x.get("dungeon") == h["dungeon"] and x.get("date") == h["date"]]
        return [i]

    def undo_entry(self, i, save=True):
        """Cofa DOWOLNY wpis historii (nr i) tak, jakby nigdy nie został dodany - bez śladu w zapisie:
          * znika z historii, więc także z kalendarza, statystyk, dziennego XP i mapy zmęczenia mięśni (liczone z historii),
          * odejmowane jest całe jego XP (seria / cardio + rekordy + progres) - łącznie i w partiach mięśni,
          * rekordy i drabina progresu wracają do stanu bez niego; późniejsze wpisy tego ćwiczenia są przeliczane tylko
            pod kątem rekordów i progów (ich XP się nie zmienia), jednorazowe nagrody znikają z rejestru (xp_ledger),
          * zadania, których warunek przestał być spełniony, wracają do stanu "w toku" (ich nagroda jest cofana),
          * odznaki zdobyte dzięki niemu (próg już niespełniony) są odbierane,
          * etap dungeonu: cofane ukończenie (premia, licznik ukończeń, rekord czasu); gdy nie zostaje żaden etap
            przejścia - także samo podejście (można wejść ponownie).
        Zwraca podsumowanie (dict), albo None, gdy wpisu nie można cofnąć osobno (nagroda za zadanie)."""
        d = self.s.data
        hist = d["history"]
        if not 0 <= i < len(hist):
            return None
        targets = self.undo_targets(i)
        if targets is None:
            return None
        objs = [hist[j] for j in targets]
        for h in list(objs):                      # cofnięty etap = przejście nieukończone: premia za ukończenie też
            if h.get("ex") and h.get("dungeon"):
                objs += [x for x in hist if self.is_dungeon_bonus(x) and x["dungeon"] == h["dungeon"]
                         and x.get("date") == h["date"] and not any(x is o for o in objs)]
        out = dict(entries=[], quests=[], badges=[], records=[], dungeon=[], adjusted=[], xp=0.0,
                   lvl0=level_info(d.get("total_xp", 0.0))[0], dungeon_run=self.is_dungeon_bonus(hist[i]))
        v0, rec0 = badge_values(d), copy.deepcopy(d.get("records", {}))
        pos = {id(h): k for k, h in enumerate(hist)}
        for h in sorted(objs, key=lambda x: -pos[id(x)]):        # od najpóźniejszego
            out["entries"].append(self._remove_one(h, out))
        out["entries"].sort(key=lambda e: (e["date"], e["ts"]))
        self._restore_dungeon_attempts(objs, out)
        self._revoke_quests(out)
        self._revoke_badges(v0, out)
        recs = d.get("records", {})
        for exid in sorted(set(rec0) | set(recs), key=str):
            a, b = rec0.get(exid) or {}, recs.get(exid) or {}
            ex = EX_BY_ID.get(int(exid)) if str(exid).isdigit() else None
            for k in sorted(set(a) | set(b)):
                if (a.get(k) or {}).get("value") != (b.get(k) or {}).get("value"):
                    out["records"].append(dict(ex=ex.name if ex else str(exid), key=k, old=(a.get(k) or {}).get("value"),
                                               new=(b.get(k) or {}).get("value")))
        out["xp"] = round(out["xp"], 6)
        out["lvl1"] = level_info(d.get("total_xp", 0.0))[0]
        if save:
            self.s.save()
        return out

    def preview_undo(self, i):
        """Podgląd cofnięcia (na kopii danych, bez zapisu) - do okna potwierdzenia."""
        return Engine(MemStore(copy.deepcopy(self.s.data))).undo_entry(i, save=False)

    def last_undoable(self):
        """Indeks ostatniego treningu / przejścia dungeonu (nagrody za zadania są pomijane - cofają się same)."""
        hist = self.s.data["history"]
        return next((i for i in range(len(hist) - 1, -1, -1) if not self.is_quest_bonus(hist[i])), None)

    def undo_last(self):
        """Cofa ostatni trening (z wszystkimi śladami - undo_entry). True, gdy coś cofnięto."""
        i = self.last_undoable()
        return i is not None and bool(self.undo_entry(i))

    def _reset_caches(self):
        self._obs_cache, self._memo = {}, {}

    def _remove_one(self, h, out):
        """Usuwa jeden wpis z historii z jego XP, nagrodami jednorazowymi, rekordami, progresem i dungeonem."""
        d = self.s.data
        hist = d["history"]
        pos = next(k for k, x in enumerate(hist) if x is h)
        exid = h.get("ex")
        later = [x for x in hist[pos + 1:] if exid and x.get("ex") == exid]
        del hist[pos]
        self._reset_caches()
        u = h.get("undo") or {}
        tot = float(u.get("total", (h.get("xp") or 0.0) + (h.get("bonus") or 0)))
        gx = d.setdefault("group_xp", {})
        for g, v in (u.get("groups") or {}).items():
            gx[g] = max(0.0, gx.get(g, 0.0) - v)
            if gx[g] < 1e-6:
                gx.pop(g)
        d["total_xp"] = max(0.0, d.get("total_xp", 0.0) - tot)
        if d["total_xp"] < 1e-6:
            d["total_xp"] = 0.0
        ledger = d.setdefault("xp_ledger", {})
        for evid in u.get("ledger", []):
            ledger.pop(evid, None)
        if h.get("eid"):
            for k in [k for k, v in ledger.items() if isinstance(v, dict) and v.get("eid") == h["eid"]]:
                ledger.pop(k)
        out["xp"] += tot
        ex = EX_BY_ID.get(exid) if exid else None
        if exid:
            if ex is not None and later:
                self._replay_records(ex, h, later)
            else:
                self._restore_records(str(exid), u.get("records") or {})
            if ex is not None:
                prog = d.setdefault("progress", {})
                if "progress" in u:
                    if later:
                        self._replay_progress(ex, h, u["progress"], [x for x in later if "progress" in (x.get("undo") or {})],
                                              out)
                    elif u["progress"] is None:
                        prog.pop(str(ex.id), None)
                    else:
                        prog[str(ex.id)] = copy.deepcopy(u["progress"])
                elif (prog.get(str(ex.id)) or {}).get("migrated"):      # wpis sprzed v6: punkt odniesienia migracji
                    post = [x for x in hist if x.get("ex") == ex.id and "progress" in (x.get("undo") or {})]
                    self._replay_progress(ex, h, self._migration_state(ex, prog[str(ex.id)]), post, out)
        if self.is_dungeon_bonus(h):
            self._dungeon_unclear(h, out)
        self._reset_caches()
        return dict(name=entry_name(h), date=h.get("date", ""), ts=h.get("ts", ""), xp=tot,
                    dungeon=bool(h.get("dungeon")), bonus=not exid)

    def _restore_records(self, key, undo_recs):
        """Dokładne przywrócenie rekordów sprzed wpisu (wpis był ostatnim wpisem tego ćwiczenia)."""
        d = self.s.data
        recs = d["records"].setdefault(key, {})
        for k, old in undo_recs.items():
            if old is None:
                recs.pop(k, None)
            else:
                recs[k] = copy.deepcopy(old)
        if not recs:
            d["records"].pop(key, None)

    def _replay_records(self, ex, E, later):
        """Rekordy ćwiczenia bez wpisu E, gdy po nim są późniejsze wpisy tego ćwiczenia: stan sprzed E (z danych
        cofania E i późniejszych wpisów) + ponowne przejście późniejszych wpisów. Wynik, który dotąd nie był rekordem
        tylko dlatego, że E był wyżej, staje się rekordem (bez wypłaty wstecz - punkt wypłaty zostaje niżej, więc
        kolejna realna poprawa dostanie pełny bonus). Dane cofania późniejszych wpisów są aktualizowane."""
        d = self.s.data
        key = str(ex.id)
        cur = d["records"].get(key, {})
        eu = (E.get("undo") or {}).get("records") or {}
        lus = [(L.get("undo") or {}).get("records") or {} for L in later]
        state = {}
        for k in set(cur) | set(eu) | {k for lu in lus for k in lu}:
            v = eu[k] if k in eu else next((lu[k] for lu in lus if k in lu), cur.get(k))
            if v is not None:
                state[k] = copy.deepcopy(v)
        write = set(eu)                            # klucze, na które E miał wpływ
        if "weight" in eu and ex.mode == "R" and ex.f <= 0:
            write.add("reps")                      # rekord powtórzeń liczony od 60% rekordu ciężaru
        ledger = d.get("xp_ledger") or {}
        for L, lu in zip(later, lus):
            sets = norm_sets(L.get("sets"))
            if not sets or L.get("dg_void"):           # Beta 1.14: etap przejścia „technicznie niemożliwego” - bez rekordów
                continue
            self.bw_override = self.weight_at(commit_day(L))
            try:
                cands = self.candidates(ex, sets, state)
            finally:
                self.bw_override = None
            new_lu = {k: v for k, v in lu.items() if k not in write}
            for k, (val, detail, lower) in cands.items():
                o = state.get(k)
                if o is None:
                    if k in write:
                        new_lu[k] = None
                    state[k] = {"value": val, "date": L["date"], "detail": detail}
                    continue
                if not (val < o["value"] if lower else val > o["value"]):
                    continue
                if k in write:
                    new_lu[k] = copy.deepcopy(o)
                paid = any(isinstance(v, dict) and v.get("eid") == L.get("eid") and ev.startswith(f"pr:{ex.id}:{k}:")
                           for ev, v in ledger.items())
                pv = val if paid else o.get("paid", o["value"])
                r = {"value": val, "date": L["date"], "detail": detail}
                if abs(pv - val) > 1e-9:
                    r["paid"] = pv
                state[k] = r
            if lu or new_lu:
                L.setdefault("undo", {})["records"] = new_lu
        recs = {k: v for k, v in cur.items() if k not in write}
        recs.update({k: state[k] for k in write if k in state})
        if recs:
            d["records"][key] = recs
        else:
            d["records"].pop(key, None)

    def _migration_state(self, ex, st):
        """Punkt odniesienia drabiny z migracji 5 -> 6 przeliczony bez cofniętego (starszego) wpisu."""
        since = st.get("since") or date.today().isoformat()
        vals = [v for k, v in self._obs().get(ex.id, {}).items() if k <= since]
        if not vals:
            return None
        cs = self.cap_state(ex, date.fromisoformat(since), include_today=True)
        k = max(self.ladder_k(cs["rho_u"]) if cs["n"] else -10 ** 6, self.ladder_k(max(vals)))
        return dict(claimed=k, base=k, since=since, days={}, migrated=True)

    def _best_ratio(self, ex, h):
        if ex.mode not in ("R", "H"):
            return 0.0
        bw = self.weight_at(commit_day(h))
        vals = [self.ratio_of(ex, s, bw) for s in norm_sets(h.get("sets"))]
        return max([v for v in vals if 0.0 < v <= XPC.RATIO_MAX] or [0.0])

    def _replay_progress(self, ex, E, start, later, out):
        """Drabina progresu bez wpisu E: od stanu sprzed E ponownie przechodzone są późniejsze wpisy tego ćwiczenia
        (te same reguły co przy zapisie: rozgrzewka, maks. 2 progi dziennie). Nagrody za progi późniejszych wpisów są
        dopasowywane do wyniku bez E: próg osiągnięty tylko dzięki zawyżonym możliwościom z E jest odbierany (bez tego
        dałoby się "pożyczyć" progres zawyżonym wpisem i potem go cofnąć), a próg, który wpis osiągnąłby bez E, a nie
        dostał (bo odebrał go E), jest dopłacany. Progi zaliczone przy zmianie profilu po E zostają zaliczone."""
        d = self.s.data
        prog = d.setdefault("progress", {})
        ledger = d.setdefault("xp_ledger", {})
        key, pre = str(ex.id), f"lad:{ex.id}:"
        state = copy.deepcopy(start)
        for L in later:
            L.setdefault("undo", {})["progress"] = copy.deepcopy(state)
            if state is None:
                prog.pop(key, None)
            else:
                prog[key] = state
            own = {k: v for k, v in ledger.items() if k.startswith(pre) and isinstance(v, dict) and v.get("eid") == L.get("eid")}
            for k in own:
                ledger.pop(k)
            self.bw_override = self.weight_at(commit_day(L))
            try:
                res = self.progress_eval(ex, date.fromisoformat(L["date"]), self._best_ratio(ex, L))
            finally:
                self.bw_override = None
            new = {s["evid"]: (own[s["evid"]]["xp"] if s["evid"] in own else s["xp"]) for s in res["steps"] if not s["dup"]}
            for evid, xp in new.items():
                ledger[evid] = own.get(evid) or dict(xp=xp, date=L["date"], eid=L.get("eid"), src="progress")
            combo_old = sum(e.get("xp", 0) for e in L.get("events", []) if e.get("id") == f"combo:{L.get('eid')}")
            delta = sum(new.values()) + int(res.get("combo", 0)) - sum(v.get("xp", 0) for v in own.values()) - combo_old
            if delta or set(new) != set(own):
                self._set_progress_reward(ex, L, new, int(res.get("combo", 0)), delta, out)
            if res.get("state") is not None:
                state = res["state"]
        keep = [int(k.rsplit(":", 1)[1]) for k in d.get("xp_ledger", {}) if k.startswith(f"lad:{ex.id}:")]
        keep += [int(lad[2]) for a in d.get("xp_audit", []) if a.get("type") == "rebaseline"
                 and a.get("at", "") >= E.get("ts", "") for lad in a.get("ladders", []) if int(lad[0]) == ex.id]
        if state is None and keep:
            state = dict(claimed=max(keep), base=max(keep), since=E.get("date", date.today().isoformat()), days={})
        if state is None:
            prog.pop(key, None)
        else:
            state["claimed"] = max([state["claimed"]] + keep)
            prog[key] = state

    def _set_progress_reward(self, ex, L, steps, combo, delta, out):
        """Nowa nagroda za progres późniejszego wpisu L (po cofnięciu wpisu, który na nią wpływał): XP wpisu, partii
        i łączne, źródła XP, zdarzenia i dane cofania - spójnie z rejestrem nagród."""
        d = self.s.data
        pre, eid = f"lad:{ex.id}:", L.get("eid")
        xs = L.setdefault("xp_src", {})
        xs["progress"] = int(round(xs.get("progress", 0) + delta))
        L["bonus"] = int(round(L.get("bonus", 0) + delta))
        ev = [e for e in L.get("events", []) if not (str(e.get("id", "")).startswith(pre) or e.get("id") == f"combo:{eid}")]
        ev += [dict(id=k, src="progress", xp=v) for k, v in steps.items()]
        if combo:
            ev.append(dict(id=f"combo:{eid}", src="progress", xp=combo))
        L["events"] = ev
        u = L.setdefault("undo", {})
        u["ledger"] = [k for k in u.get("ledger", []) if not k.startswith(pre)] + list(steps)
        u["total"] = u.get("total", L.get("xp", 0.0) + L.get("bonus", 0) - delta) + delta
        gx, ug = d.setdefault("group_xp", {}), u.setdefault("groups", {})
        for g, w in ex.gw.items():
            gx[g] = max(0.0, gx.get(g, 0.0) + delta * w)
            ug[g] = max(0.0, ug.get(g, 0.0) + delta * w)
        d["total_xp"] = max(0.0, d.get("total_xp", 0.0) + delta)
        out["xp"] -= delta
        out["adjusted"].append(dict(name=L.get("name", ""), date=L.get("date", ""), xp=delta))

    def _dungeon_unclear(self, h, out):
        """Cofnięta premia za ukończenie dungeonu: licznik ukończeń i rekord czasu wracają do stanu sprzed przejścia."""
        dd = self.s.data.setdefault("dungeons", {"runs": {}, "records": {}, "favs": []})
        did = h["dungeon"]
        run = dd.setdefault("runs", {}).get(did)
        ud = (h.get("undo") or {}).get("dungeon")
        if run and run.get("clears", 0) > 0 and (ud is None or ud.get("cleared", True)):   # 1.13: nieważne nie liczone
            run["clears"] -= 1
        recs = dd.setdefault("records", {})
        if ud is not None and ud.get("set_record"):
            if ud.get("prev_record") is None:
                recs.pop(did, None)
            else:
                recs[did] = copy.deepcopy(ud["prev_record"])
        if not any(self.is_dungeon_bonus(x) and x["dungeon"] == did for x in self.s.data["history"]):
            recs.pop(did, None)                   # nie zostało żadne ukończenie - nie ma też rekordu czasu
        out["dungeon"].append(dict(name=(DUNGEON_BY_ID.get(did) or {}).get("name", did), cleared=True))

    def _restore_dungeon_attempts(self, objs, out):
        """Gdy z przejścia dungeonu nie został żaden wpis - cofane jest też samo podejście (1 dziennie)."""
        d = self.s.data
        runs = d.get("dungeons", {}).get("runs", {})
        for did, day in sorted({(h["dungeon"], h.get("date", "")) for h in objs if h.get("dungeon")}):
            if any(x.get("dungeon") == did and x.get("date") == day for x in d["history"]) or did not in runs:
                continue
            run = runs[did]
            run["attempts"] = max(0, run.get("attempts", 0) - 1)
            if run.get("last") == day:
                run["last"] = max((x["date"] for x in d["history"] if x.get("dungeon") == did), default="")
            if not run["attempts"] and not run.get("clears"):
                runs.pop(did)
            name = (DUNGEON_BY_ID.get(did) or {}).get("name", did)
            hit = next((x for x in out["dungeon"] if x["name"] == name), None)
            if hit:
                hit["attempt"] = True
            else:
                out["dungeon"].append(dict(name=name, cleared=False, attempt=True))

    def _revoke_quests(self, out):
        """Zadania, których warunek przestał być spełniony: z powrotem "w toku", nagroda znika z historii i XP."""
        d = self.s.data
        hist = d["history"]
        cur = set()
        for kind in ("daily", "weekly"):
            qs = (d.get("quests") or {}).get(kind)
            if not isinstance(qs, dict) or not qs.get("start"):
                continue
            since, until = quest_bounds(kind, qs["start"])
            for n, q in enumerate(qs.get("items", [])):
                cur.add((kind, since, n))
                if not q.get("claimed") or quest_progress(q, d, since, until) >= q["target"]:
                    continue
                b = next((x for x in hist if self.is_quest_bonus(x) and (x.get("quest") or {}).get("period") == kind
                          and x["quest"].get("start") == since and x["quest"].get("i") == n), None) or \
                    next((x for x in reversed(hist) if self.is_quest_bonus(x) and not x.get("quest")
                          and x.get("name") == f"Zadanie: {q['text']}" and x.get("date") == q["claimed"]), None)
                q["claimed"] = None
                xp = self._remove_one(b, out)["xp"] if b is not None else 0.0
                out["quests"].append(dict(text=rename_text(q["text"]), xp=xp, period=kind))
        for x in list(hist):                      # zadania z minionych okresów (definicja zapisana przy nagrodzie)
            qi = x.get("quest") if self.is_quest_bonus(x) else None
            if not qi or not qi.get("q") or (qi.get("period"), qi.get("start"), qi.get("i")) in cur:
                continue
            if quest_progress(qi["q"], d, qi["start"], qi["until"]) < qi["q"]["target"]:
                xp = self._remove_one(x, out)["xp"]
                out["quests"].append(dict(text=rename_text(qi["q"].get("text", x.get("name", ""))), xp=xp,
                                          period=qi.get("period")))

    def _revoke_badges(self, v0, out):
        """Odbiera progi odznak, które były spełnione z cofniętymi wpisami, a bez nich już nie są."""
        d = self.s.data
        v1 = badge_values(d)
        got = d.get("badges") or {}
        for bid in list(got):
            b = BADGE_BY_ID.get(bid)
            if b is None or not isinstance(got[bid], dict):
                continue
            thr = dict(b["levels"])
            for t in sorted(got[bid], key=lambda s: int(s)):
                th = thr.get(int(t))
                if th is not None and v1[bid] < th - 1e-9 and v0[bid] >= th - 1e-9:
                    del got[bid][t]
                    out["badges"].append(dict(name=b["name"], tier=int(t)))
            if not got[bid]:
                got.pop(bid)

    # ---------- zmiana profilu: kontrolowane przeliczenie punktów odniesienia (rozdz. 7.3 / 11.7)
    def rebaseline_profile(self, save=False):
        """Po zmianie masy, wieku, płci, wzrostu lub składu ciała: progi drabiny, które odblokowałaby SAMA zmiana
        profilu (dotychczasowe wyniki przeliczone wg nowego wzorca, także przy obecnej masie ciała), są zaliczane BEZ
        wypłaty; punkt wypłaty rekordów szac. 1RM ćwiczeń z masą ciała jest przeliczany na nową masę. Zmiana danych nie
        generuje więc darmowego XP - nagradzany jest dopiero kolejny realny postęp."""
        d = self.s.data
        day = date.today()
        prog = d.setdefault("progress", {})
        lad = []
        for hyp in (False, True):
            self._bw_now = hyp
            try:
                for exid, st in prog.items():
                    ex = EX_BY_ID.get(int(exid))
                    if ex is None:
                        continue
                    cs = self.cap_state(ex, day, include_today=True)
                    if not cs["n"]:
                        continue
                    k = self.ladder_k(cs["rho_u"])
                    if k > st.get("claimed", k):
                        lad.append((ex.id, st["claimed"], k))
                        st["claimed"] = k
            finally:
                self._bw_now = False
        bw, recs_ch = float(d["profile"]["weight"]), []
        for exid, recs in d["records"].items():
            ex = EX_BY_ID.get(int(exid)) if str(exid).isdigit() else None
            if ex is None or ex.mode != "R" or ex.f <= 0 or "e1rm" not in recs or ex.load_semantics == "band":
                continue
            best = max([epley(ex.f * bw + (s.get("kg", 0) or 0), s.get("reps", 0) or 0)
                        for h in d["history"] if h.get("ex") == ex.id and not h.get("dg_void") for s in h.get("sets", [])
                        if (s.get("kg", 0) or 0) > 0] or [0.0])
            r = recs["e1rm"]
            if best > r.get("paid", r["value"]) + 1e-9:
                r["paid"] = best
                recs_ch.append(ex.id)
        if lad or recs_ch:
            xp_audit(d, dict(type="rebaseline", reason="profil", ladders=lad, e1rm=recs_ch))
        if save:
            self.s.save()
        return dict(ladders=lad, records=recs_ch)


# --------------------------------------------------------------------------------------
#  MIGRACJA STARYCH DANYCH (wersja pliku 1 -> 2)
# --------------------------------------------------------------------------------------
# usunięte pozycje -> ćwiczenie, w które zostały scalone (obciążenie wpisuje się teraz w polu kg)
ALIASES = {32: 31, 45: 26, 81: 75, 182: 28, 183: 31, 218: 251, 219: 252, 222: 254, 260: 238, 140: 109}


def migrate_data(d):
    if d.get("version", 1) >= 2:
        return False
    for h in d["history"]:
        t = ALIASES.get(h["ex"])
        if t and t in EX_BY_ID:
            h["ex"], h["name"] = t, EX_BY_ID[t].name
    recs = d["records"]
    for old, new in ALIASES.items():
        src = recs.pop(str(old), None)
        if not src:
            continue
        dst = recs.setdefault(str(new), {})
        for k, r in src.items():
            cur, lower = dst.get(k), k.startswith("tbest")
            if cur is None or (r["value"] < cur["value"] if lower else r["value"] > cur["value"]):
                dst[k] = r
    d["favorites"] = list(dict.fromkeys(ALIASES.get(i, i) for i in d["favorites"]))
    d["group_xp"] = {}
    for h in d["history"]:
        ex = EX_BY_ID.get(h["ex"])
        award = h.get("xp", 0) + h.get("bonus", 0)
        u = h.setdefault("undo", {"records": {}, "groups": {}, "total": award})
        u["groups"] = {}
        if ex:
            for g, w in ex.gw.items():
                u["groups"][g] = award * w
                d["group_xp"][g] = d["group_xp"].get(g, 0.0) + award * w
    d["version"] = 2
    return True


def progress_lines(res):
    """Opis wyniku drabiny progresu dla interfejsu (lista tekstów)."""
    p = res.get("progress") or {}
    out = []
    for s in p.get("steps", []):
        out.append(f"▲ PROGRES: próg {s['r']:.2f}× wzorca osiągnięty  +{s['xp']} XP" if s["xp"] else
                   f"▲ Próg {s['r']:.2f}× wzorca (już odebrany)")
    if p.get("combo"):
        out.append(f"▲ Bonus za skok o kilka progów: +{p['combo']} XP")
    if p.get("pending"):
        out.append(f"Kolejne progi progresu ({p['pending']}) - wypłata po potwierdzeniu w następnym treningu "
                   f"(maks. {XPC.MAX_PROGRESS_STEPS_PER_DAY} dziennie).")
    if p.get("warmup") and p.get("n"):
        out.append(f"Ustalanie punktu odniesienia progresu: trening {min(p['n'], XPC.HIST_MIN_OBS)}/{XPC.HIST_MIN_OBS} "
                   "(bez nagrody za progres - nagradzany będzie postęp od kolejnych treningów).")
    return out


def group_total(d, g):
    if g == "Nogi":
        return sum(d["group_xp"].get(x, 0.0) for x in LEG)
    return d["group_xp"].get(g, 0.0)


# --------------------------------------------------------------------------------------
#  PRZELICZENIE HISTORII NA NOWY SYSTEM XP (plik danych wersja 2/3/4 -> 5)
# --------------------------------------------------------------------------------------
def _old_level(total, ver=2):
    if ver >= 4:
        return level_info(total)[0]

    def need(n):
        if ver < 3:
            return max(10, int(round(200 * n ** 1.4, -1)))
        v = 15 * n ** 1.5
        step = 5 if v < 200 else 10 if v < 3000 else 50
        return max(5, int(round(v / step) * step))
    lvl, rem = 1, float(total)
    while rem >= need(lvl):
        rem -= need(lvl)
        lvl += 1
    return lvl


# odznaki, których próg lub sposób liczenia zmienił się w nowym systemie - przyznawane od nowa z datą dnia, w którym
# próg padł (pozostałe odznaki, np. za ciężar czy dungeony, zostają bez zmian)
REPLAY_BADGES = ("level", "bestday", "streak", "days", "weeks")


def _rescale_quests(d, ratio):
    """Bieżące zadania zostają (z postępem i odebranymi nagrodami), tylko nagrody i progi XP idą w nowej skali."""
    for kind in ("daily", "weekly"):
        q = d.get("quests", {}).get(kind)
        if not isinstance(q, dict):
            continue
        for it in q.get("items", []):
            try:
                it["xp"] = max(5, int(round(it.get("xp", 0) * ratio / 5.0) * 5))
                if it.get("kind") == "xp":
                    tgt = max(10, int(round(it["target"] * ratio / 10.0) * 10))
                    it["text"] = it["text"].replace(f" {it['target']} XP", f" {tgt} XP")
                    it["target"] = tgt
                if it.get("kind") == "days" and "min_day_xp" in it:
                    mx = max(5, int(round(it["min_day_xp"] * ratio / 5.0) * 5))
                    it["text"] = it["text"].replace(f"min. {it['min_day_xp']} XP", f"min. {mx} XP")
                    it["min_day_xp"] = mx
            except (KeyError, TypeError, ValueError):
                d["quests"].pop(kind, None)
                break


def _replay_badges(d):
    got = d.setdefault("badges", {})
    for b in REPLAY_BADGES:
        got.pop(b, None)
    hist = d["history"]
    tot, i = 0.0, 0
    for day in sorted({h["date"] for h in hist}):
        while i < len(hist) and hist[i]["date"] <= day:
            tot += hist[i]["xp"] + hist[i].get("bonus", 0)
            i += 1
        eval_badges(dict(d, history=hist[:i], total_xp=tot), day, only=REPLAY_BADGES)


def convert_history(store, engine, old_version=4):
    """Odtwarza całą historię (chronologicznie, z wagą ciała z danego dnia) nowym silnikiem: XP serii, możliwości,
    rekordy i bonusy za nie, bonusy odkrycia, regularność, XP partii. Premie za dungeony liczone są z nowych wartości
    etapów (mnożnik ukończenia + proporcjonalnie przeskalowany bonus za rekord czasu), za zadania - proporcjonalnie
    do zmiany XP z ćwiczeń. Nieistniejące bonusy są usuwane. Daty, waga, ulubione, rekordy czasu dungeonów
    i niezmienione odznaki zostają; odznaki zależne od XP i regularności są przyznawane od nowa."""
    d = store.data
    old_total = float(d.get("total_xp", 0.0))
    old_hist = sorted(d["history"], key=lambda h: (h["date"], h.get("ts", "")))
    d["history"], d["records"], d["group_xp"], d["total_xp"] = [], {}, {}, 0.0
    d["progress"], d["xp_ledger"] = {}, {}
    engine._cap_cache.clear()
    engine.replay = True          # progi drabiny progresu są przy przeliczaniu tylko zaliczane - bez wypłaty wstecz
    acc, bonuses, dropped, entries, num, den = {}, [], 0, 0, 0.0, 0.0
    for h in old_hist:
        if not h["ex"]:
            bonuses.append(h)
            continue
        ex = EX_BY_ID.get(h["ex"])
        if ex is None or not h.get("sets"):
            dropped += 1
            continue
        sets = [dict(reps=int(s.get("reps", 0) or 0), kg=float(s.get("kg", 0) or 0), t=float(s.get("t", 0) or 0),
                     d=float(s.get("d", 0) or 0)) for s in h["sets"]]
        engine.bw_override = engine.weight_at(h["date"])
        day = date.fromisoformat(h["date"])
        res = engine.evaluate(ex, sets, day)
        extra = {"ts": h.get("ts") or datetime.now().isoformat(timespec="seconds")}
        extra["eid"] = make_eid(h["date"], ex.id, sets, extra["ts"], {"replay": entries})
        for k in ("dungeon", "stage"):
            if k in h:
                extra[k] = h[k]
        engine.commit(ex, sets, day, res, extra=extra, save=False)
        entries += 1
        num += res["base"]
        den += h.get("xp", 0.0)
        if h.get("dungeon"):
            a = acc.setdefault((h["dungeon"], h["date"]), dict(new=0.0, old=0.0))
            a["new"] += res["base"]
            a["old"] += h.get("xp", 0.0)
    engine.bw_override = None
    engine.replay = False
    ratio = clamp(num / den, .05, 40.0) if den > 0 else 1.0
    kept = 0
    for h in bonuses:
        name, old_b = str(h.get("name", "")), h.get("bonus", 0)
        w = (h.get("undo") or {}).get("groups") or None
        extra = {"ts": h.get("ts") or datetime.now().isoformat(timespec="seconds")}
        if h.get("dungeon") and name.startswith("Dungeon:"):
            dg, a = DUNGEON_BY_ID.get(h["dungeon"]), acc.get((h["dungeon"], h["date"]))
            tier = dg["tier"] if dg else h.get("dg_tier")        # v3.0 Beta 1.11: własny dungeon - poziom z wpisu
            if tier is None or not a or a["old"] <= 0:
                dropped += 1
                continue
            mult = DG_MULT[int(tier)]
            if not dg:
                extra["dg_tier"] = int(tier)
            tb_old = old_b - round(a["old"] * (mult - 1))        # część za rekord czasu (jeśli była)
            new = round(a["new"] * (mult - 1)) + (round(tb_old * a["new"] / a["old"]) if tb_old > max(2, .02 * old_b) else 0)
            extra["dungeon"] = h["dungeon"]
        elif name.startswith("Zadanie:"):
            new = max(5, int(round(old_b * ratio / 5.0) * 5))
        else:
            dropped += 1
            continue
        engine.award_bonus(name, new, date.fromisoformat(h["date"]), w, extra=extra, save=False)
        kept += 1
    d["history"].sort(key=lambda h: (h["date"], h.get("ts", "")))
    if old_version >= 4:
        _rescale_quests(d, ratio)
    else:
        d["quests"] = {}
    _replay_badges(d)
    init_v6_fields(d, engine)
    d["version"] = DATA_VERSION
    xp_audit(d, dict(type="migration", src=old_version, dst=DATA_VERSION, total_xp=round(d["total_xp"], 1),
                     note="przeliczenie historii (plik sprzed wersji 5)"))
    store.save()
    return dict(old_total=old_total, new_total=d["total_xp"], old_level=_old_level(old_total, old_version),
                new_level=level_info(d["total_xp"])[0], entries=entries, bonuses=kept, dropped=dropped)


convert_to_v3 = convert_history       # zgodność wsteczna (stara nazwa)


# --------------------------------------------------------------------------------------
#  MIGRACJA 5 -> 6 (nowy system XP) - BEZ przeliczania historii i bez wypłat wstecz
# --------------------------------------------------------------------------------------
def init_v6_fields(d, engine):
    """Uzupełnia brakujące pola wersji 6 (idempotentne - istniejące wartości zostają):
    * eid - identyfikator zdarzenia każdego wpisu historii (ochrona przed ponownym przetworzeniem),
    * progress - punkt odniesienia drabiny progresu: progi do OBECNEGO poziomu (i do najlepszego wyniku w całej
      historii) są uznane za odebrane BEZ wypłaty, więc migracja nie wypłaca retrospektywnie całej drabiny,
    * xp_ledger (rejestr jednorazowych nagród), xp_audit (dziennik)."""
    d.setdefault("progress", {})
    d.setdefault("xp_ledger", {})
    d.setdefault("xp_audit", [])
    for i, h in enumerate(d["history"]):
        if not h.get("eid"):
            h["eid"] = make_eid(h.get("date"), h.get("ex", 0), h.get("sets", []), h.get("ts", ""),
                                {"name": h.get("name", ""), "i": i})
    today = date.today()
    idx = engine._obs()
    added = 0
    for exid, by_day in idx.items():
        if str(exid) in d["progress"] or not by_day:
            continue
        ex = EX_BY_ID[exid]
        cs = engine.cap_state(ex, today, include_today=True)
        k = max(engine.ladder_k(cs["rho_u"]) if cs["n"] else -10 ** 6, engine.ladder_k(max(by_day.values())))
        d["progress"][str(exid)] = dict(claimed=k, base=k, since=today.isoformat(), days={}, migrated=True)
        added += 1
    return added


def migrate_v6(store, engine, save=True):
    """Plik w wersji 5 -> 6. Całkowite XP, XP partii, historia (z jej XP), rekordy, zadania, dungeony, odznaki, ulubione
    i profil zostają BEZ ZMIAN - nowe zasady liczenia dotyczą kolejnych treningów. Dodawane są tylko nowe pola
    (init_v6_fields). Idempotentna: dla pliku w wersji >= 6 nic nie robi (zwraca None)."""
    d = store.data
    if d.get("version", 1) >= 6:
        return None
    total, n_hist = float(d.get("total_xp", 0.0)), len(d["history"])
    ladders = init_v6_fields(d, engine)
    d["version"] = 6
    xp_audit(d, dict(type="migration", src=5, dst=6, total_xp=round(total, 3), history=n_hist,
                     note="nowy system XP bez przeliczania historii; progi do obecnego poziomu zaliczone bez wypłaty"))
    if save:
        store.save()
    return dict(kind="v6", total=total, level=level_info(total)[0], entries=n_hist, ladders=ladders)


# --------------------------------------------------------------------------------------
#  RANGI / DUNGEONY (definicje)
# --------------------------------------------------------------------------------------
TIERS = [("Brąz", "#c58340", "#6e4116", "#f0b27a"), ("Srebro", "#cfd4dc", "#7f8796", "#ffffff"),
         ("Złoto", "#f7c948", "#a87908", "#fff3b0"), ("Diament", "#9be8ff", "#27a8e0", "#f0fdff"),
         ("Platyna", "#dfe3ec", "#9aa5b8", "#ffffff"), ("Elita", "#c4161c", "#1a0406", "#ff4d55")]
TIER_NAMES = [t[0] for t in TIERS]
# v2.0: kolory NAPISÓW rang (nazwy dungeonów, odznak, kropki poziomów) - platyna lawendowa (jak opalizujące pasy medalu),
# wyraźnie inna niż szare srebro i błękitny diament. Kolory samych medali (TIERS) bez zmian.
TIER_TEXT = ["#d08c4c", "#c3cad6", "#f7c948", "#6fd6ff", "#c49bff", "#ff4d55"]
DG_SCALE = [.5, .7, 1.0, 1.3, 1.7, 2.2]
DG_MULT = [1.2, 1.25, 1.3, 1.4, 1.5, 1.75]
DG_CATS = ["Kalistenika", "Klatka", "Plecy", "Nogi", "Barki", "Ramiona", "Core", "Całe ciało", "Cardio", "Funkcjonalne"]
DG_SORTS = ["Kategoria", "Trudność ↑", "Trudność ↓", "Maks. XP ↓", "Rekord czasu", "Nazwa"]
# (klucz, nazwa, kategoria, sprzęt, [(id ćwiczenia, serie, ilość na poziomie Złoto)])
# ilość: powtórzenia (R) | sekundy (H) | minuty (C) | km lub m (E) | metry (D)
DG_TEMPLATES = [
    ("kal1", "Ścieżka Kalisteniki", "Kalistenika", "Drążek + poręcze", [(26, 4, 15), (75, 4, 8), (31, 3, 10), (238, 3, 25), (285, 3, 45)]),
    ("kal2", "Mistrz Własnej Wagi", "Kalistenika", "Bez sprzętu", [(26, 4, 15), (238, 4, 30), (255, 3, 25), (307, 3, 30), (311, 3, 10), (285, 3, 45)]),
    ("kl1", "Twierdza Klatki", "Klatka", "Bez sprzętu", [(26, 4, 15), (29, 3, 12), (28, 3, 10), (39, 3, 10), (42, 3, 8)]),
    ("kl2", "Żelazna Klatka", "Klatka", "Siłownia", [(1, 4, 8), (8, 3, 10), (16, 3, 12), (20, 3, 12), (31, 3, 10)]),
    ("pl1", "Podziemia Pleców", "Plecy", "Drążek", [(75, 4, 8), (77, 3, 8), (88, 3, 15), (94, 3, 20), (196, 3, 30)]),
    ("pl2", "Kopalnia Siły", "Plecy", "Siłownia", [(46, 4, 6), (51, 3, 10), (59, 3, 12), (64, 3, 12), (68, 3, 12)]),
    ("ng1", "Lochy Nóg", "Nogi", "Bez sprzętu", [(238, 4, 25), (249, 3, 20), (252, 3, 12), (255, 3, 20), (266, 4, 25), (248, 3, 45)]),
    ("ng2", "Krypta Przysiadów", "Nogi", "Siłownia", [(201, 4, 8), (210, 3, 12), (229, 3, 10), (213, 3, 15), (233, 3, 12), (261, 4, 15)]),
    ("br1", "Wieża Barków", "Barki", "Siłownia", [(99, 4, 8), (104, 3, 10), (109, 4, 12), (120, 3, 15), (123, 3, 15)]),
    ("br2", "Szczyt Barków", "Barki", "Bez sprzętu", [(127, 4, 10), (128, 3, 8), (132, 3, 30)]),
    ("rm1", "Arena Ramion", "Ramiona", "Siłownia", [(141, 4, 10), (147, 3, 12), (165, 4, 10), (170, 3, 12), (191, 3, 15)]),
    ("co1", "Bastion Core", "Core", "Bez sprzętu", [(285, 3, 45), (287, 3, 30), (290, 3, 30), (299, 3, 15), (301, 3, 30), (305, 3, 20)]),
    ("fb1", "Burpee Inferno", "Całe ciało", "Bez sprzętu", [(311, 4, 10), (239, 3, 15), (307, 3, 30), (253, 3, 10), (330, 1, 3)]),
    ("cd1", "Szlak Biegacza", "Cardio", "Bez sprzętu", [(341, 1, 5), (238, 3, 20), (285, 3, 45)]),
    ("cd2", "Wyprawa Rowerzysty", "Cardio", "Rower", [(348, 1, 20)]),
    ("cd3", "Wioślarska Odyseja", "Cardio", "Ergometr", [(338, 1, 2000), (340, 1, 1000), (285, 2, 45)]),
    ("fn1", "Arena Strongmana", "Funkcjonalne", "Siłownia", [(194, 4, 40), (326, 4, 20), (319, 4, 15), (310, 3, 40)]),
]


def _stage(ex_id, sets, base, tier):
    ex, v = EX_BY_ID[ex_id], DG_SCALE[tier]
    if ex.mode == "R":
        amt = max(3, int(round(base * v)))
    elif ex.mode == "H":
        amt = max(10, int(round(base * v / 5.0) * 5))
    elif ex.mode == "C":
        amt = max(2, int(round(base * v)))
    elif ex.mode == "E":
        amt = round(base * v * 2) / 2.0 if ex.dunit == "km" else int(round(base * v / 50.0) * 50)
    else:
        amt = max(20, int(round(base * v / 10.0) * 10)) if base < 100 else int(round(base * v / 50.0) * 50)
    n = sets if (tier >= 2 or sets <= 2) else sets - 1
    return dict(ex=ex_id, sets=n, amt=amt)


def build_dungeons():
    out = []
    for key, name, cat, gear, stages in DG_TEMPLATES:
        for tier in range(6):
            out.append(dict(id=f"{key}:{tier}", key=key, name=f"{name} - {TIER_NAMES[tier]}", base=name, cat=cat,
                            gear=gear, tier=tier, stages=[_stage(e, s, b, tier) for e, s, b in stages]))
    return out


def stage_text(st):
    ex, a = EX_BY_ID[st["ex"]], st["amt"]
    if ex.mode == "R":
        return f"{st['sets']} × {a} powt."
    if ex.mode == "H":
        return f"{st['sets']} × {fmt_time(a)}"
    if ex.mode == "C":
        return f"{a} min"
    if ex.mode == "E":
        return f"{fmt(a)} km" if ex.dunit == "km" else f"{fmt(a)} m"
    return (f"{st['sets']} × " if st["sets"] > 1 else "") + f"{fmt(a)} m"


def stage_sets(ex, st, kg=0.0, t=0.0):
    a, n = st["amt"], st["sets"]
    base = dict(reps=0, kg=0.0, t=0.0, d=0.0)
    if ex.mode == "R":
        base.update(reps=a, kg=kg)
    elif ex.mode == "H":
        base.update(t=a)
    elif ex.mode == "C":
        base.update(t=a * 60.0)
    elif ex.mode == "E":
        base.update(t=t, d=a * 1000.0 if ex.dunit == "km" else float(a))
    else:
        base.update(d=float(a), kg=kg, t=t)
    return [dict(base) for _ in range(n)]


DUNGEONS = build_dungeons()
DUNGEON_BY_ID = {x["id"]: x for x in DUNGEONS}


# --------------------------------------------------------------------------------------
#  DUNGEONY - PRZEBIEG (v1.3: przeniesione bez zmian z interfejsu komputera - wspólne dla komputera i telefonu)
#  Stan przejścia (run) to zwykły słownik JSON, więc telefon może go zapamiętać i wznowić po zamknięciu aplikacji:
#  dg = id dungeonu, start = czas startu (sekundy epoki), done = ukończone etapy, base / total = XP etapów,
#  groups = XP na partie (do rozdziału premii), lines = [tekst, kolor], day = dzień podejścia, lvl0 = poziom na starcie.
# --------------------------------------------------------------------------------------
DG_TEXT, DG_GOLD, DG_MUTED = "#eceef5", "#f6bd47", "#8e95ad"      # kolory linii podsumowania (jak w interfejsie)


def dg_stage_time(ex, st):
    """Szacowany czas etapu cardio / dystansu we wzorcowym tempie (do szacunku maks. XP)."""
    return st["amt"] * 1000.0 / (ex.vref * 0.9 if ex.vref else 2.5) if ex.dunit == "km" else st["amt"] / (ex.vref or 2.5)


def dg_guess_kg(data, engine, ex):
    """Proponowany ciężar etapu: ostatnio użyty w tym ćwiczeniu, inaczej szacunek z profilu."""
    for h in reversed(data["history"]):
        if h["ex"] == ex.id:
            ks = [s.get("kg", 0) for s in h["sets"] if s.get("kg", 0) > 0]
            if ks:
                return max(ks)
    bw = float(data["profile"]["weight"])
    if ex.mode == "R" and ex.f == 0:
        return max(2.5, round(engine.ref_1rm(ex) * .6 / 2.5) * 2.5)
    if ex.mode == "D" and ex.wref > 0:
        return round(ex.wref * bw * .8)
    return 0.0


def dg_max_base(data, engine, dg):
    """Szacowane XP etapów dungeonu (bez mnożnika za ukończenie) - lista i podgląd."""
    tot = 0.0
    for st in dg["stages"]:
        ex = EX_BY_ID[st["ex"]]
        t = dg_stage_time(ex, st) if ex.mode in ("E", "D") and ex.vref else 0.0
        tot += engine.evaluate(ex, stage_sets(ex, st, dg_guess_kg(data, engine, ex), t), date.today(), ideal=True)["base"]
    return int(round(tot))


def dg_stage_needs(ex):
    """Pola do wpisania przy etapie: "kg" (ciężar) i / lub "t" (czas; przy dystansie z tempem - wymagany)."""
    needs = []
    if (ex.mode == "R" and ex.f == 0) or (ex.mode == "D" and ex.wref > 0):
        needs.append("kg")
    if ex.mode in ("E", "D"):
        needs.append("t")
    return needs


def dg_used_today(data, dg_id, today=None):
    today = (today or date.today()).isoformat()
    return data.get("dungeons", {}).get("runs", {}).get(dg_id, {}).get("last") == today


# v3.0 Beta 1.13 - BEZPIECZNE I JEDNORAZOWE ROZLICZANIE DUNGEONÓW (specyfikacja naprawcza 1.13, rozdz. A).
# Jedynym źródłem prawdy jest stan wyprawy w danych profilu: data["dungeons"]["active"] (schema 2): run_id, dungeon,
# skrót i niezmienna kopia definicji (snapshot), dzień, start i czasy etapów z zegara Pythona (ścienny + monotoniczny),
# lista ukończonych etapów i identyfikatory ich wpisów. Obiekt "run" z interfejsu służy tylko do pokazania stanu - XP
# etapów, premia, liczba etapów i czas są zawsze odtwarzane z historii i stanu wyprawy. Rozliczenie jest atomowe
# i jednorazowe (klucz "dungeon_finish:<run_id>" we wpisie ukończenia + archiwum rozliczonych wypraw).
# Zegar: odcinki porównywane zegarem monotonicznym tylko w tym samym uruchomieniu (BOOT_ID). Odcinek, w którym zegar
# ścienny poszedł do tyłu albo wyraźnie wolniej niż monotoniczny, czyni pomiar niepewnym (dg_unc). Odcinek, w którym
# ścienny poszedł wyraźnie szybciej (uśpienie telefonu albo przestawiony zegar) albo po ponownym uruchomieniu aplikacji -
# ma dolną granicę z zegara monotonicznego (albo 0); ocena czasu (fitrpg_rzetelnosc.run_check) uznaje przejście za
# pewne, gdy wystarcza sam czas potwierdzony, a za „niezweryfikowane”, gdy tylko czas niepotwierdzony je tłumaczy.
BOOT_ID = "%08x" % random.SystemRandom().getrandbits(32)     # to uruchomienie procesu (porównanie zegarów tylko w nim)
CLOCK_SKEW_S = 5.0                                           # rozbieżność zegarów w odcinku (specyfikacja 1.13, B3)
DG_SCHEMA = 2
DG_MAX_DAYS = 7                                              # dłużej = pomiar niezweryfikowany, bez premii ukończenia
DG_SETTLED_KEEP = 400                                        # tyle ostatnich rozliczonych wypraw w archiwum
DG_MAX_KG = 1000.0
DG_MAX_T = 24 * 3600.0


def _bal(name, default):
    """Stała z modułu balansu RPG (limit nagród dziennie itd.), jeśli aplikacja go wczytała - rdzeń go nie importuje
    (działa też bez modułów RPG; wtedy wartości domyślne, takie same jak w balansie)."""
    return getattr(sys.modules.get("fitrpg_rpg_balans"), name, default)


def _dg_hash(dg):
    raw = json.dumps([[s["ex"], s["sets"], s["amt"]] for s in dg["stages"]], separators=(",", ":"))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def _clock():
    return round(time.time(), 3), time.monotonic()


def _profile_fp(data):
    p = data.get("profile") or {}
    raw = json.dumps([p.get(k) for k in ("sex", "age", "height", "weight")], separators=(",", ":"), default=str)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]


def _dg_snapshot(dg, data):
    """Niezmienna kopia definicji na starcie wyprawy (zmiana / usunięcie definicji w trakcie nic nie zmienia)."""
    snap = dict(name=dg["name"], tier=int(dg["tier"]), stage_count=len(dg["stages"]),
                stage_ids=[int(s["ex"]) for s in dg["stages"]], stages=copy.deepcopy(dg["stages"]),
                profile_fingerprint=_profile_fp(data), custom=str(dg["id"]).startswith("cu:"))
    for k in ("base", "cat", "gear", "score", "expected_min", "est_share", "xp_k", "tid"):
        if k in dg:
            snap[k] = copy.deepcopy(dg[k])
    return snap


def _snap_def(a):
    """Definicja dungeonu wyprawy z kopii zapisanej na starcie."""
    s = a["snapshot"]
    return dict(id=a["dg"], name=s["name"], tier=int(s["tier"]), stages=s["stages"], base=s.get("base", s["name"]),
                cat=s.get("cat", ""), gear=s.get("gear", ""), custom=bool(s.get("custom")),
                **{k: s[k] for k in ("score", "expected_min", "est_share", "xp_k", "tid") if k in s})


def dg_of(run):
    """Definicja dungeonu przejścia: kopia własnego dungeonu w widoku wyprawy albo wbudowany (DUNGEON_BY_ID)."""
    return run.get("cdg") or DUNGEON_BY_ID[run["dg"]]


def _migrate_active(data, a):
    """Stan wyprawy z Bety 1.12 (bez "schema") -> schema 2. Idempotentne; nieznany dungeon = brak stanu."""
    dg = DUNGEON_BY_ID.get(a.get("dg"))
    if dg is None:
        return None
    ents = sorted((h for h in data.get("history", []) if h.get("run") == a["id"] and h.get("ex")),
                  key=lambda h: int(h.get("stage", 0) or 0))
    try:
        t0 = float(a.get("t0") or 0.0)
    except (TypeError, ValueError):
        t0 = 0.0
    day = ents[0]["date"] if ents else (date.fromtimestamp(t0).isoformat() if t0 > 0 else date.today().isoformat())
    return dict(schema=DG_SCHEMA, id=a["id"], dg=dg["id"], h=a.get("h") or _dg_hash(dg), day=day, started_at=t0,
                started_mono=a.get("m0"), boot=a.get("boot"), dev=str(a.get("dev") or "")[:24],
                status=a.get("status") or "active", bad=1 if a.get("bad") else 0,
                completed_stages=[int(h.get("stage", 0) or 0) for h in ents], stage_events=[h.get("eid") for h in ents],
                stage_measurements=[dict(s) for s in (a.get("st") or []) if isinstance(s, dict)],
                snapshot=_dg_snapshot(dg, data), lvl0=level_info(data.get("total_xp", 0.0))[0], lines=[])


def dg_active(data):
    """Aktywna wyprawa (stan autorytatywny, schema 2) albo None."""
    dd = data.get("dungeons")
    if not isinstance(dd, dict):
        return None
    a = dd.get("active")
    if not isinstance(a, dict) or not a.get("id"):
        return None
    if a.get("schema") != DG_SCHEMA:
        a = _migrate_active(data, a)
        if a is None:
            dd.pop("active", None)
            return None
        dd["active"] = a
    return a if a.get("status") == "active" else None


def _entry_base(h):
    """XP z samych serii wpisu (dokładnie, z danych cofania: całe XP wpisu minus premie) - do premii za ukończenie."""
    u = h.get("undo") or {}
    try:
        if u.get("total") is not None:
            return max(0.0, float(u["total"]) - float(h.get("bonus") or 0))
        return max(0.0, float(h.get("xp") or 0.0))
    except (TypeError, ValueError):
        return 0.0


def run_view(data, a):
    """Widok wyprawy dla interfejsu - odtworzony z historii (wpisy z tym run_id) i stanu wyprawy, nie z danych klienta."""
    base = total = 0.0
    groups = {}
    for h in data.get("history", []):
        if h.get("run") != a["id"] or not h.get("ex"):
            continue
        b = _entry_base(h)
        base += b
        try:
            total += float((h.get("undo") or {}).get("total", b + float(h.get("bonus") or 0)))
        except (TypeError, ValueError):
            total += b
        ex = EX_BY_ID.get(h.get("ex"))
        for g, w in (ex.gw.items() if ex else ()):
            groups[g] = groups.get(g, 0.0) + b * w
    s = a["snapshot"]
    v = dict(dg=a["dg"], rid=a["id"], start=float(a.get("started_at") or 0.0), done=len(a.get("completed_stages", [])),
             base=base, total=total, groups=groups, lines=[list(x) for x in a.get("lines", [])], day=a.get("day", ""),
             lvl0=a.get("lvl0", 0), tier=int(s["tier"]), n=int(s["stage_count"]), name=s["name"])
    if s.get("custom"):
        v["cdg"] = _snap_def(a)
    return v


def custom_reward_used(data, day):
    """Pełna nagroda za własny dungeon tego dnia już jest (limit dla wszystkich własnych dungeonów razem)."""
    return dg_full_rewards(data, day, custom=True) >= int(_bal("CUSTOM_DG_DAILY_FULL_REWARD_CAP", 1))


def dg_full_rewards(data, day, custom=False):
    """Liczba przejść z pełną nagrodą tego dnia (wbudowane + własne; custom=True - tylko własne). Wpisy sprzed 1.13
    bez pola dg_full: pełna nagroda, gdy miały premię."""
    n = 0
    for h in data.get("history", []):
        if not Engine.is_dungeon_bonus(h) or h.get("date") != day:
            continue
        if custom and not str(h.get("dungeon", "")).startswith("cu:"):
            continue
        if h.get("dg_full", 1 if (h.get("bonus") or 0) > 0 else 0):
            n += 1
    return n


def dungeon_start(data, dg_id, now=None, dev="", cdg=None):
    """Wejście do dungeonu: zużywa dzisiejsze podejście (1 dziennie na dungeon). Zwraca (widok wyprawy, None) albo
    (None, komunikat). Nieudana walidacja nie zużywa podejścia. Gdy trwa inna wyprawa - odmowa (nic nie jest nadpisywane).
    cdg - definicja własnego dungeonu (id "cu:..."; poziom i ocena policzone dla profilu przez moduł własnych dungeonów).
    Zapis danych - po stronie wywołującego."""
    dg = cdg if isinstance(cdg, dict) else DUNGEON_BY_ID.get(str(dg_id))
    if dg is None or not dg.get("stages"):
        return None, "Nie ma takiego dungeonu."
    if not data["profile"].get("configured"):
        return None, "Najpierw zapisz swój profil (zakładka Postać)."
    a = dg_active(data)
    if a is not None:
        return None, (f"Trwa już wyprawa: {a['snapshot']['name']}. Dokończ ją albo się poddaj, zanim wejdziesz do "
                      f"kolejnego dungeonu.")
    today = date.today().isoformat()
    dd = data.setdefault("dungeons", {"runs": {}, "records": {}, "favs": []})
    runs = dd.setdefault("runs", {})
    if (runs.get(dg["id"]) or {}).get("last") == today:
        return None, "To podejście wykorzystano już dziś. Reset o północy."
    r = runs.setdefault(dg["id"], {"last": "", "clears": 0, "attempts": 0})
    r["last"] = today
    r["attempts"] = r.get("attempts", 0) + 1
    t0, m0 = (float(now), None) if now is not None else _clock()
    rid = "%012x" % random.SystemRandom().getrandbits(48)
    a = dict(schema=DG_SCHEMA, id=rid, dg=dg["id"], h=_dg_hash(dg), day=today, started_at=t0, started_mono=m0,
             boot=BOOT_ID, dev=str(dev or "")[:24], status="active", bad=0, completed_stages=[], stage_events=[],
             stage_measurements=[], snapshot=_dg_snapshot(dg, data), lvl0=level_info(data.get("total_xp", 0.0))[0],
             lines=[])
    dd["active"] = a
    return run_view(data, a), None


def _dg_points(a, now_t=None, now_m=None):
    """Punkty pomiaru wyprawy: start, etapy (i opcjonalnie teraz) -> lista (ścienny, monotoniczny, boot)."""
    pts = [(float(a["started_at"]), a.get("started_mono"), a.get("boot"))]
    for s in a.get("stage_measurements", []):
        try:
            pts.append((float(s["t"]), s.get("m"), s.get("boot")))
        except (TypeError, ValueError, KeyError):
            pts.append((pts[-1][0], None, None))
    if now_t is not None:
        pts.append((now_t, now_m, BOOT_ID))
    return pts


def dg_offsets(pts):
    """(czas ścienny od startu, dolna granica czasu potwierdzonego od startu, zegar cofnięty?) dla każdego punktu.
    Odcinek w tym samym uruchomieniu z oboma zegarami: dolna granica = czas monotoniczny (gdy ścienny nie jest od niego
    mniejszy o ponad CLOCK_SKEW_S - wtedy zegar cofnięto); inny boot / brak zegara monotonicznego - dolna granica 0."""
    hi, lo, back = [0.0], [0.0], False
    for (t1, m1, b1), (t2, m2, b2) in zip(pts, pts[1:]):
        wall = t2 - t1
        if wall < -1.0:
            back = True
        if b1 is not None and b1 == b2 and m1 is not None and m2 is not None:
            mono = max(0.0, float(m2) - float(m1))
            if wall < mono - CLOCK_SKEW_S:
                back = True                              # zegar ścienny przestawiony do tyłu w trakcie
            seg_lo = max(0.0, min(wall, mono))
        else:
            seg_lo = 0.0                                 # po ponownym uruchomieniu - czasu nie da się potwierdzić
        hi.append(hi[-1] + max(0.0, wall))
        lo.append(lo[-1] + seg_lo)
    return hi, lo, back


def _dg_measure(a):
    """Czas przejścia z danych profilu i dane pomiaru do wpisu ukończenia (bez czasu z interfejsu)."""
    now_t, now_m = _clock()
    t0 = float(a["started_at"])
    hi, lo, back = dg_offsets(_dg_points(a, now_t, now_m))
    took = now_t - t0
    unc = back or bool(a.get("bad")) or took < 0
    took = max(0.0, took)
    meas = dict(run=a["id"], dg_t0=round(t0, 1), dg_st=[round(x, 1) for x in hi[1:-1]],
                dg_lo=[round(x, 1) for x in lo[1:]])
    if a.get("dev"):
        meas["dg_dev"] = a["dev"]
    if unc:
        meas["dg_unc"] = 1
    if took > DG_MAX_DAYS * 86400:
        meas["dg_long"] = 1
    return took, meas


def _fin(x, lo, hi):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and lo <= v <= hi else None


def dungeon_stage(engine, run, i, kg=0.0, t=0.0):
    """Ukończenie etapu i aktywnej wyprawy: wpis w historii (jak zwykły trening, z oznaczeniem dungeonu, etapu i run_id)
    i dopisanie etapu do stanu wyprawy - razem albo wcale. Z obiektu run brany jest tylko run_id; numer etapu musi być
    równy liczbie potwierdzonych etapów. Zwraca Engine.evaluate; przy złych danych rzuca InputError."""
    d = engine.s.data
    rid = (run or {}).get("rid")
    a = dg_active(d)
    if a is None or not rid or a["id"] != rid:
        if rid and rid in ((d.get("dungeons") or {}).get("settled") or {}):
            raise InputError("Ta wyprawa jest już zakończona - nie można dopisać etapu.")
        raise InputError("Brak aktywnej wyprawy - wejdź do dungeonu ponownie.")
    dg = _snap_def(a)
    if a.get("h") != _dg_hash(dg):
        raise InputError("Dane wyprawy nie zgadzają się z definicją dungeonu - poddaj się, żeby ją zamknąć.")
    try:
        i = int(i)
    except (TypeError, ValueError):
        raise InputError("Najpierw ukończ poprzednie etapy.")
    done = a.get("completed_stages", [])
    if done != list(range(len(done))) or i != len(done) or not 0 <= i < len(dg["stages"]):
        raise InputError("Najpierw ukończ poprzednie etapy.")
    if any(h.get("run") == rid and h.get("ex") and h.get("stage") == i for h in d["history"]):
        raise InputError("Ten etap jest już zapisany.")
    st = dg["stages"][i]
    ex = EX_BY_ID[st["ex"]]
    needs = dg_stage_needs(ex)
    kg = _fin(kg, 0.0, DG_MAX_KG) if "kg" in needs else 0.0
    t = _fin(t, 0.0, DG_MAX_T) if "t" in needs else 0.0
    if kg is None or t is None:
        raise InputError("Wpisz poprawne liczby (ciężar 0-1000 kg, czas do 24 h).")
    if "kg" in needs and kg <= 0:
        raise InputError("Podaj ciężar (kg) użyty w tym etapie.")
    if ex.mode == "E" and t < 30:
        raise InputError("Podaj czas pokonania dystansu (min. 30 s).")
    day = date.fromisoformat(a["day"])
    sets = stage_sets(ex, st, kg, t)
    res = engine.evaluate(ex, sets, day)
    t_, m_ = _clock()
    t0 = float(a["started_at"])
    mark = dict(t=t_, m=m_, boot=BOOT_ID)
    hi, lo, back = dg_offsets(_dg_points(a, t_, m_))
    extra = {"dungeon": a["dg"], "stage": i, "run": rid, "dg_t0": round(t0, 1), "dg_at": round(hi[-1], 1),
             "dg_alo": round(lo[-1], 1)}
    if back or a.get("bad") or not 0 <= t_ - t0 <= DG_MAX_DAYS * 86400:
        extra["dg_unc"] = 1
    # transakcja: kopia wszystkiego, co zmienia zapis wpisu (commit) - przy błędzie stan wraca w całości
    key = str(ex.id)
    snap = dict(n=len(d["history"]), total=d.get("total_xp", 0.0), groups=dict(d.get("group_xp", {})),
                rec=copy.deepcopy(d.get("records", {}).get(key)), prog=copy.deepcopy((d.get("progress") or {}).get(key)),
                had_prog="progress" in d and key in d["progress"], ledger=dict(d.get("xp_ledger", {})),
                a=copy.deepcopy({k: a[k] for k in ("completed_stages", "stage_events", "stage_measurements", "lines")}))
    try:
        if not engine.commit(ex, sets, day, res, extra=extra, save=False):
            raise InputError("Ten etap jest już zapisany.")
        h = d["history"][-1]
        a["stage_measurements"].append(mark)
        a["completed_stages"].append(i)
        a["stage_events"].append(h["eid"])
        a["lines"].append([f"Etap {i + 1}: {ex.name} +{res['total']:.0f} XP", DG_TEXT])
        for it in res["records"]:
            if it["ok"]:
                a["lines"].append([f"   ★ Rekord: {rec_label(it['key'])} {rec_value(it['key'], it['new'])} +{it['bonus']} XP",
                                   DG_GOLD])
        for txt in progress_lines(res):
            if txt.startswith("▲"):
                a["lines"].append(["   " + txt, DG_GOLD])
        engine.s.save()
    except Exception:
        del d["history"][snap["n"]:]
        d["total_xp"], d["group_xp"], d["xp_ledger"] = snap["total"], snap["groups"], snap["ledger"]
        if snap["rec"] is None:
            d.get("records", {}).pop(key, None)
        else:
            d.setdefault("records", {})[key] = snap["rec"]
        if snap["had_prog"]:
            d.setdefault("progress", {})[key] = snap["prog"]
        else:
            (d.get("progress") or {}).pop(key, None)
        a.update(snap["a"])
        engine._reset_caches()
        raise
    run.clear()
    run.update(run_view(d, a))
    return res


def _settle_archive(dd, rid, rec):
    arch = dd.setdefault("settled", {})
    arch[rid] = rec
    if len(arch) > DG_SETTLED_KEEP:
        for k in sorted(arch, key=lambda k: str(arch[k].get("at", "")))[:len(arch) - DG_SETTLED_KEEP]:
            arch.pop(k, None)


def dg_settled(data, rid):
    """Czy wyprawa o tym run_id została już rozliczona (archiwum albo klucz idempotencji we wpisie ukończenia)."""
    if not rid:
        return False
    if rid in ((data.get("dungeons") or {}).get("settled") or {}):
        return True
    key = "dungeon_finish:" + str(rid)
    return any(h.get("idem") == key for h in data.get("history", []))


def custom_loot_fraction(took_s):
    """Własny dungeon: część łupu wg czasu przejścia (specyfikacja 1.13, E4)."""
    for lim, f in _bal("CUSTOM_DG_LOOT_BY_TIME", ((10 * 60, .25), (20 * 60, .50), (35 * 60, .75))):
        if took_s < lim:
            return f
    return 1.0


_VOID_KEEP = ("date", "ts", "ex", "name", "sets", "xp", "bonus", "records", "undo", "eid", "xp_src", "events")


def _void_stage_bonuses(engine, ents):
    """Beta 1.14: etapy wyprawy, której kontrola czasu i wartości dała wynik „technicznie niemożliwe” (invalid) - zostaje
    samo XP serii; premie za rekordy, progres i odkrycie z tych etapów nie są zaliczane, a rekordy i drabina progresu
    wracają do stanu sprzed wyprawy (jak przy cofnięciu wpisu). Wpisy zostają w historii (ten sam eid, czas i serie)
    z oznaczeniem dg_void=1: bez nagród RPG i bez udziału w dziennej puli surowców. Zwraca odjęte XP."""
    d = engine.s.data
    hist = d["history"]
    todo = [h for h in ents if not h.get("dg_void") and h.get("ex") in EX_BY_ID]
    if not todo:
        return 0.0
    pos = {id(h): k for k, h in enumerate(hist)}
    keep = [(h, _entry_base(h)) for h in sorted(todo, key=lambda x: pos[id(x)])]
    out = dict(entries=[], quests=[], badges=[], records=[], dungeon=[], adjusted=[], xp=0.0)
    for h, _ in reversed(keep):                         # od najpóźniejszego - jak cofanie wpisów
        engine._remove_one(h, out)
    added = 0.0
    for h, base in keep:
        extra = {k: v for k, v in h.items() if k not in _VOID_KEEP}
        extra.update(ts=h.get("ts"), eid=h["eid"], dg_void=1)
        res = dict(base=base, rec_bonus=0, discovery=0, records=[], progress=engine._no_progress(), sets=[])
        engine.commit(EX_BY_ID[h["ex"]], [dict(s) for s in h.get("sets", [])], date.fromisoformat(h["date"]), res,
                      extra=extra, save=False)
        added += base
    engine._reset_caches()
    return max(0.0, out["xp"] - added)


def dungeon_finish(engine, run, cleared, elapsed=None):
    """Rozliczenie wyprawy (jednorazowe). Z obiektu run brany jest tylko run_id; etapy, XP do premii i czas - z historii
    i stanu wyprawy. cleared=True tylko przy komplecie etapów 0..N-1 (każdy raz) - inaczej InputError i nic się nie
    zmienia. Poddanie się: XP za etapy zostaje, bez premii i łupu. Niezgodna definicja: przejście unieważnione (etapy
    zostają jako trening). Premia i łup zależą od kontroli czasu (fitrpg_rzetelnosc.run_check) i dziennego limitu
    pełnych nagród (DG_DAILY_FULL_REWARD_CAP; własne dungeony - osobno 1 dziennie). Zwraca (linie podsumowania,
    premia XP). v2.0: rekord czasu bez premii XP (zasada zachowana). Odznaki, zadania - po stronie wywołującego."""
    d = engine.s.data
    dd = d.setdefault("dungeons", {"runs": {}, "records": {}, "favs": []})
    rid = (run or {}).get("rid")
    if dg_settled(d, rid):
        raise InputError("Ta wyprawa została już rozliczona - nic się nie zmieniło.")
    a = dg_active(d)
    if a is None or not rid or a["id"] != rid:
        raise InputError("Brak aktywnej wyprawy o tym identyfikatorze - nic nie zostało rozliczone.")
    dg = _snap_def(a)
    n = len(dg["stages"])
    hash_ok = a.get("h") == _dg_hash(dg) and (dg["custom"] or (a["dg"] in DUNGEON_BY_ID and
                                                              _dg_hash(DUNGEON_BY_ID[a["dg"]]) == a.get("h")))
    ents = sorted((h for h in d["history"] if h.get("run") == rid and h.get("ex")),
                  key=lambda h: int(h.get("stage", -1) if isinstance(h.get("stage"), int) else -1))
    idx = [h.get("stage") for h in ents]
    complete = (idx == list(range(n)) and a.get("completed_stages") == list(range(n))
                and sorted(map(str, a.get("stage_events", []))) == sorted(str(h.get("eid")) for h in ents)
                and all(h.get("dungeon") == a["dg"] for h in ents))
    if cleared and hash_ok and not complete:
        raise InputError(f"Ukończono {len(set(i for i in idx if isinstance(i, int)))} z {n} etapów - premię można "
                         f"odebrać dopiero po ukończeniu wszystkich etapów.")
    took, meas = _dg_measure(a)
    day = date.fromisoformat(a["day"])
    lines, bonus = [list(x) for x in a.get("lines", [])], 0
    key = "dungeon_finish:" + rid
    settle = dict(at=datetime.now().isoformat(timespec="seconds"), id="st:" + rid, dg=a["dg"], day=a["day"], reward=None)
    chk = None
    if hash_ok and ents:
        import fitrpg_rzetelnosc as _REL                  # ocena czasu i wartości etapów (także przy poddaniu się)
        chk = _REL.run_check(d, ents, meas, took)
    if chk and chk["status"] == "invalid":               # Beta 1.14: bez rekordów, progresu i nagród RPG z etapów
        void_xp = _void_stage_bonuses(engine, ents)
        ents = sorted((h for h in d["history"] if h.get("run") == rid and h.get("ex")),
                      key=lambda h: int(h.get("stage", -1) if isinstance(h.get("stage"), int) else -1))
        lines = [[f"Etap {int(h['stage']) + 1}: {h.get('name', '')} +{_entry_base(h):.0f} XP (samo XP serii)", DG_TEXT]
                 for h in ents if isinstance(h.get("stage"), int)]
        lines.append(["Kontrola czasu i wartości: etapy technicznie niemożliwe - rekordy, progres i odkrycia z etapów nie "
                      "zostały zaliczone" + (f" (−{void_xp:.0f} XP)" if void_xp >= 0.5 else "") + ", a etapy nie dają "
                      "nagród RPG (monet, surowców, schematów). Zostaje samo XP serii.", DG_MUTED])
        settle["void"] = 1
    view = run_view(d, a)
    a["status"] = "settled"
    if not hash_ok:
        settle.update(outcome="void", status="invalid")
        lines.insert(0, ["Definicja dungeonu zmieniła się w trakcie - przejście unieważnione. Etapy zostają jako zwykły "
                         "trening, bez premii i łupu.", DG_MUTED])
    elif not cleared:
        settle.update(outcome="abandoned", status="")
        lines.insert(0, [f"Poddano się - zachowano XP za {len(ents)}/{n} etapów (bez premii i łupu).", DG_MUTED])
    else:
        status = chk["status"]
        if meas.get("dg_long"):
            status = "unverified" if status not in ("invalid", "review") else status
        tier = int(dg["tier"])
        full, rw, rare, why = 0, 0.0, 0, ""
        if status == "invalid":
            why = "Kontrola czasu i wartości: przejście technicznie niemożliwe - bez premii ukończenia i łupu."
        elif status in ("review", "unverified"):
            rw = float(_bal("DG_REVIEW_LOOT", .25))
            why = ("Przejście wymaga sprawdzenia (" + ("pomiar czasu niepewny" if status == "unverified" else
                   "nietypowy czas albo wartości") + ") - premia ukończenia i rzadki łup wstrzymane, tylko podstawowe "
                   "surowce.")
        elif dg_full_rewards(d, a["day"]) >= int(_bal("DG_DAILY_FULL_REWARD_CAP", 5)):
            why = (f"Dzienny limit pełnych nagród za dungeony ({int(_bal('DG_DAILY_FULL_REWARD_CAP', 5))}) wykorzystany - "
                   f"etapy zapisane jako trening, bez premii ukończenia i łupu.")
        elif dg["custom"] and custom_reward_used(d, a["day"]):
            why = ("Dzisiejszą pełną nagrodę za własny dungeon już odebrano (1 dziennie dla wszystkich własnych) - "
                   "etapy zapisane jako trening, bez premii ukończenia i łupu.")
        else:
            full, rare = 1, 1
            rw = custom_loot_fraction(took) if dg["custom"] else 1.0
            xp_k = max(0.0, min(1.0, float(dg.get("xp_k", 1.0)))) if dg["custom"] else 1.0
            mult = DG_MULT[tier]
            bonus = int(round(view["base"] * (mult - 1) * xp_k))
            lines.append([f"Ukończenie dungeonu ×{mult:.2f}" + (f" (krótki własny dungeon: ×{xp_k:.2f} premii)"
                                                                 if xp_k < 1 else "") + f": +{bonus} XP", DG_GOLD])
            if rw < 1:
                lines.append([f"Łup: {int(round(rw * 100))}% zwykłego (krótkie przejście własnego dungeonu).", DG_MUTED])
        if why:
            lines.append([why, DG_MUTED])
        lines.append([f"Czas przejścia: {fmt_time(took)}", DG_TEXT])
        set_rec, prev_rec = False, None
        if status in ("ok", "info"):
            rec = dd.setdefault("records", {}).get(a["dg"])
            prev_rec, set_rec = copy.deepcopy(rec), rec is None or took < rec["time"]
            if set_rec:
                if rec is not None:
                    lines.append([f"Nowy najlepszy czas (poprzednio {fmt_time(rec['time'])})", DG_TEXT])
                dd["records"][a["dg"]] = {"time": round(took, 1), "date": date.today().isoformat()}
        counted = status != "invalid"
        if counted:
            r = dd.setdefault("runs", {}).setdefault(a["dg"], {"last": a["day"], "clears": 0, "attempts": 1})
            r["clears"] = r.get("clears", 0) + 1
        extra = {"dungeon": a["dg"], "dg_time": round(took, 1), **meas, "dg_status": status, "dg_rw": round(rw, 3),
                 "dg_rare": rare, "dg_full": full, "idem": key, "dg_settle": settle["id"]}
        if chk.get("codes"):
            extra["dg_why"] = sorted(chk["codes"])
        if dg["custom"]:
            extra.update(dg_tier=tier, dg_score=dg.get("score"), dg_name=dg["name"])
        engine.award_bonus(f"Dungeon: {dg['name']} (ukończenie)", bonus, day, view["groups"], extra=extra, save=False,
                           undo_extra={"dungeon": dict(cleared=counted, set_record=set_rec, prev_record=prev_rec)})
        settle.update(outcome="cleared", status=status, reward=d["history"][-1].get("eid"))
    _settle_archive(dd, rid, settle)
    dd.pop("active", None)
    engine.s.save()
    run.clear()
    run.update(view)
    run.update(elapsed=round(took, 1), status=settle["status"], outcome=settle["outcome"])
    return lines, bonus

# --------------------------------------------------------------------------------------
#  STATYSTYKI GRACZA
# --------------------------------------------------------------------------------------
def compute_stats(data):
    S = dict(sets=0, reps=0, tonnage=0.0, per_ex={}, dates=set(), day_xp={}, records_broken=0, cardio_min=0.0,
             quests_done=0, quests_week=0, quests_today=0, quests_xp=0)
    today = date.today()
    week0 = (today - timedelta(days=today.weekday())).isoformat()
    for h in data["history"]:
        day, award = h["date"], h.get("xp", 0) + h.get("bonus", 0)
        S["day_xp"][day] = S["day_xp"].get(day, 0.0) + award
        S["records_broken"] += len(h.get("records", []))
        if Engine.is_quest_bonus(h):                     # wykonane zadania (cofnięte znikają razem z nagrodą)
            S["quests_done"] += 1
            S["quests_xp"] += h.get("bonus", 0)
            S["quests_week"] += day >= week0
            S["quests_today"] += day == today.isoformat()
        ex = EX_BY_ID.get(h["ex"])
        if ex is None:
            continue
        S["dates"].add(day)
        pe = S["per_ex"].setdefault(ex.id, dict(sets=0, reps=0, reps_bw=0, tonnage=0.0, xp=0.0, time=0.0, dist=0.0,
                                                 days=set(), first=day, last=day))
        for s in h["sets"]:
            reps, kg, t, d = s.get("reps", 0) or 0, s.get("kg", 0) or 0, s.get("t", 0) or 0, s.get("d", 0) or 0
            S["sets"] += 1
            S["reps"] += reps
            pe["sets"] += 1
            pe["reps"] += reps
            pe["time"] += t
            pe["dist"] += d
            if ex.mode == "R":
                if kg > 0:
                    S["tonnage"] += reps * kg
                    pe["tonnage"] += reps * kg
                elif ex.f > 0:
                    pe["reps_bw"] += reps
            if ex.mode in ("C", "D", "E"):
                S["cardio_min"] += t / 60.0
        pe["xp"] += award
        pe["days"].add(day)
        pe["first"], pe["last"] = min(pe["first"], day), max(pe["last"], day)
    # dni treningowe (min. REG_MIN_XP XP z ćwiczeń) i serie z dniami regeneracji (maks. 3 w każdych 7 dniach)
    days = training_days(data["history"])
    today = date.today()
    chains, alive, _ = train_chains(days, today if today in set(days) else today - timedelta(days=1))
    span = lambda c: (c[1] - c[0]).days + 1
    S["streak_best"] = max([span(c) for c in chains] or [0])
    S["streak_cur"] = span(chains[-1]) if alive else 0
    weeks = Counter(dd.isocalendar()[:2] for dd in days)
    S["weeks3"] = sum(1 for c in weeks.values() if c >= 3)
    S["days_n"] = len(days)
    S["distinct"] = len(S["per_ex"])
    S["best_day"], S["best_day_date"] = 0.0, ""
    for k, v in S["day_xp"].items():
        if v > S["best_day"]:
            S["best_day"], S["best_day_date"] = v, k
    S["clears_tier"] = [0] * 6
    S["clears"] = S["dg_distinct"] = 0
    for did, r in data.get("dungeons", {}).get("runs", {}).items():
        dg = DUNGEON_BY_ID.get(did)
        if dg and r.get("clears", 0) > 0:
            S["clears_tier"][dg["tier"]] += r["clears"]
            S["clears"] += r["clears"]
            S["dg_distinct"] += 1
    S["level"] = level_info(data.get("total_xp", 0.0))[0]
    return S


# --------------------------------------------------------------------------------------
#  KALENDARZ TRENINGÓW (podzakładka Historii)
# --------------------------------------------------------------------------------------
MONTHS_NOM = ["Styczeń", "Luty", "Marzec", "Kwiecień", "Maj", "Czerwiec", "Lipiec", "Sierpień", "Wrzesień",
              "Październik", "Listopad", "Grudzień"]
MONTHS_GEN = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września",
              "października", "listopada", "grudnia"]
WEEKDAYS = ["Poniedziałek", "Wtorek", "Środa", "Czwartek", "Piątek", "Sobota", "Niedziela"]
DAY_KINDS = {"train": "Dzień treningowy", "light": f"Lekka aktywność (poniżej {REG_MIN_XP} XP z ćwiczeń)",
             "rest": "Regeneracja - seria treningowa trwa", "off": "Przerwa", "future": "Przyszłość"}


def calendar_days(data, first, last, today=None):
    """Opis każdego dnia z zakresu [first, last]: kind = train (dzień treningowy: min. REG_MIN_XP XP z ćwiczeń),
    light (aktywność poniżej progu), rest (dzień bez treningu w trwającej serii - do 3 dni regeneracji w tygodniu
    nie przerywa serii), off (przerwa), future; oraz XP, liczba serii, ćwiczeń, rekordy, dungeon, wpisy."""
    today = today or date.today()
    hist = data["history"]
    tdays = training_days(hist)
    tset = set(tdays)
    rest = set()                       # ta sama zasada co premia za regularność (train_chains)
    if tdays:
        alive, window, d = False, [], tdays[0]
        while d <= max(today, tdays[-1]):
            if d in tset:
                if not alive:
                    alive, window = True, []
            elif alive:
                window = [r for r in window if (d - r).days < 7] + [d]
                if len(window) > REG_REST:
                    alive, window = False, []      # ten dzień przerwał serię
                else:
                    rest.add(d)
            d += timedelta(days=1)
    by = {}
    for h in hist:
        by.setdefault(h["date"], []).append(h)
    out, d = {}, first
    while d <= last:
        es = sorted(by.get(d.isoformat(), []), key=lambda h: h.get("ts", ""))
        xp_ex = sum(h.get("xp", 0.0) for h in es if h.get("ex"))
        info = dict(entries=es, xp=sum(h.get("xp", 0.0) + h.get("bonus", 0) for h in es), xp_ex=xp_ex,
                    sets=sum(len(h.get("sets", [])) for h in es if h.get("ex")),
                    exercises=len({h["ex"] for h in es if h.get("ex")}),
                    records=sum(len(h.get("records", [])) for h in es), dungeon=any(h.get("dungeon") for h in es))
        if d > today:
            kind = "future"
        elif d in tset:
            kind = "train"
        elif info["exercises"]:
            kind = "light"
        elif d in rest:
            kind = "rest"
        else:
            kind = "off"
        info["kind"] = kind
        out[d] = info
        d += timedelta(days=1)
    return out


# --------------------------------------------------------------------------------------
#  MAPA CIAŁA - zmęczenie i regeneracja partii mięśni (zakładka Ciało)
# --------------------------------------------------------------------------------------
BODY_GROUPS = ["Klatka", "Plecy", "Barki", "Biceps", "Triceps", "Przedramiona", "Brzuch / Core", "Czworogłowe",
               "Dwugłowe", "Pośladki", "Łydki"]


class REGEN:
    """Model regeneracji (orientacyjny, do kalibracji). Każda seria daje "ciężkie serie" = jej XP / XP serii do
    upadku (seria do upadku = 1, lekka seria mniej, maks. 1.5); partia dostaje je wg zaangażowania (główny mięsień = 1,
    pomocnicze proporcjonalnie). Czas regeneracji po S ciężkich seriach: T(S) = Tmax x (1 - e^(-S/K)) - rośnie z
    objętością, ale z malejącym przyrostem i nie przekracza Tmax; kolejne treningi przed pełną regeneracją się
    kumulują, a pozostały czas maleje liniowo (1 h na godzinę)."""
    TMAX = {"Czworogłowe": 96, "Dwugłowe": 90, "Pośladki": 84, "Plecy": 84, "Klatka": 72, "Barki": 60,
            "Triceps": 60, "Biceps": 54, "Przedramiona": 42, "Łydki": 42, "Brzuch / Core": 42}     # godziny
    K = {"Czworogłowe": 3.5, "Dwugłowe": 3.5, "Pośladki": 3.5, "Plecy": 3.5}                    # domyślnie 3.0
    SET_CAP = 1.5           # seria ponad prognozą nie męczy bez końca
    CARDIO_CAP = 6.0        # cardio / dystans: cała aktywność (30 min we wzorcowym tempie = 1 jednostka)
    CARDIO_FACTOR = .5      # cardio męczy mniej niż serie siłowe na tę samą wartość
    MIN_STIM = .02
    LOOKBACK_DAYS = 10


def entry_time(h):
    """Moment treningu: znacznik czasu wpisu, a gdy wpis dodano z inną datą - ta data o 18:00."""
    try:
        ts = datetime.fromisoformat(h.get("ts", ""))
        if ts.date().isoformat() == h["date"]:
            return ts
    except (TypeError, ValueError):
        pass
    return datetime.combine(date.fromisoformat(h["date"]), datetime.min.time()) + timedelta(hours=18)


def regen_time(g, S):
    return REGEN.TMAX[g] * (1.0 - math.exp(-max(S, 0.0) / REGEN.K.get(g, 3.0)))


def regen_stock(g, R):
    """Odwrotność regen_time: ile ciężkich serii odpowiada pozostałemu czasowi regeneracji R."""
    tmax = REGEN.TMAX[g]
    return -REGEN.K.get(g, 3.0) * math.log(max(1e-9, 1.0 - min(R, tmax * (1 - 1e-9)) / tmax))


def entry_stimulus(engine, h):
    """Ciężkie serie wpisu na partię mięśni: {grupa: liczba}, oraz liczba ciężkich serii całego wpisu."""
    ex = EX_BY_ID.get(h.get("ex"))
    if ex is None or not h.get("sets"):
        return {}, 0.0
    sets = [dict(reps=int(s.get("reps", 0) or 0), kg=float(s.get("kg", 0) or 0), t=float(s.get("t", 0) or 0),
                 d=float(s.get("d", 0) or 0)) for s in h["sets"]]
    res = engine.evaluate(ex, sets, date.fromisoformat(h["date"]), ideal=True)
    cardio = ex.mode in ("C", "D", "E")
    cap = REGEN.CARDIO_CAP if cardio else REGEN.SET_CAP
    hard = sum(clamp(s["raw"] / s["F"], 0.0, cap) for s in res["sets"] if s.get("F", 0) > 0)
    if cardio:
        hard *= REGEN.CARDIO_FACTOR
    top = max(ex.gw.values()) if ex.gw else 1.0
    return {g: hard * w / top for g, w in ex.gw.items() if g in REGEN.TMAX and hard * w / top >= REGEN.MIN_STIM}, hard


def _regen_track(g, evs, now):
    """Stan regeneracji jednego mięśnia albo partii (czasy partii g) z bodźców evs = [(czas, nazwa, ciężkie serie)]
    posortowanych w czasie: kolejne treningi przed pełną regeneracją się kumulują, czas maleje 1 h na godzinę."""
    R, t_last, last, recent = 0.0, None, None, []
    for t, name, s in evs:
        if t_last is not None:
            R = max(0.0, R - (t - t_last).total_seconds() / 3600.0)
        R = regen_time(g, regen_stock(g, R) + s)
        t_last, last = t, t
        recent.append((t, name, s))
    rem = max(0.0, R - (now - t_last).total_seconds() / 3600.0) if t_last else 0.0
    return dict(rem_h=rem, frac=rem / REGEN.TMAX[g], ready_at=now + timedelta(hours=rem), last=last,
                R=R, t_ref=t_last, tmax=REGEN.TMAX[g],
                recent=[r for r in recent if (now - r[0]).total_seconds() / 3600.0 <= REGEN.TMAX[g]])


def body_recovery(data, engine, now=None):
    """v2.3.1: stan regeneracji partii (jak dotąd) i - drobniej - pojedynczych mięśni (MUSCLES): bodziec partii
    rozkłada się na jej mięśnie wg ćwiczenia (muscle_split), czas regeneracji mięśnia = czas jego partii.
    Zwraca (partie, mięśnie): {nazwa: dict jak w muscle_recovery}."""
    now = now or datetime.now()
    since = (now.date() - timedelta(days=REGEN.LOOKBACK_DAYS)).isoformat()
    evs = []
    for h in data["history"]:
        if h.get("ex") and h["date"] >= since:
            t = entry_time(h)
            if t <= now:
                stim, _ = entry_stimulus(engine, h)
                if stim:
                    evs.append((t, entry_name(h), stim, EX_BY_ID.get(h["ex"])))
    evs.sort(key=lambda e: e[0])
    groups = {g: _regen_track(g, [(t, n, st[g]) for t, n, st, _ in evs if st.get(g)], now) for g in BODY_GROUPS}
    per = {m[0]: [] for m in MUSCLES}
    for t, n, st, ex in evs:
        split = muscle_split(ex)
        for g, s in st.items():
            for mid, w in split.get(g, {}).items():
                if s * w >= REGEN.MIN_STIM:
                    per[mid].append((t, n, s * w))
    muscles = {mid: _regen_track(MUSCLE_BY_ID[mid][2], ev, now) for mid, ev in per.items()}
    return groups, muscles


def muscle_recovery(data, engine, now=None):
    """Stan regeneracji partii mięśni w chwili now: {grupa: dict(rem_h = pozostałe godziny, frac = zmęczenie 0-1
    (pozostały czas / Tmax), ready_at, last = ostatni trening partii, recent = [(czas, ćwiczenie, ciężkie serie)])}."""
    return body_recovery(data, engine, now)[0]


# --------------------------------------------------------------------------------------
#  MIĘŚNIE (v2.3.1): drobniejszy podział 11 partii na 30 mięśni - do mapy regeneracji
# --------------------------------------------------------------------------------------
# (id, nazwa, partia, udział bazowy w bodźcu partii - gdy reguły ćwiczenia nie mówią inaczej; najmocniejszy = 1)
MUSCLES = [
    ("klatka_g", "Klatka – część górna (obojczykowa)", "Klatka", .7),
    ("klatka_d", "Klatka – część środkowa i dolna", "Klatka", 1.0),
    ("bark_p", "Barki – przedni akton", "Barki", 1.0),
    ("bark_b", "Barki – boczny akton", "Barki", .6),
    ("bark_t", "Barki – tylny akton", "Barki", .35),
    ("kaptury", "Kaptury (czworoboczny – górna część)", "Plecy", .4),
    ("plecy_sr", "Środek pleców (równoległoboczne, czworoboczny)", "Plecy", .8),
    ("najszerszy", "Najszerszy grzbietu i obły większy", "Plecy", 1.0),
    ("prostowniki", "Prostowniki grzbietu (odcinek lędźwiowy)", "Plecy", .35),
    ("biceps", "Dwugłowy ramienia", "Biceps", 1.0),
    ("ramienny", "Ramienny", "Biceps", .6),
    ("tri_dl", "Triceps – głowa długa", "Triceps", .8),
    ("tri_bo", "Triceps – głowy boczna i przyśrodkowa", "Triceps", 1.0),
    ("zginacze", "Zginacze przedramienia", "Przedramiona", 1.0),
    ("prost_pr", "Prostowniki przedramienia", "Przedramiona", .6),
    ("ram_prom", "Ramienno-promieniowy", "Przedramiona", .6),
    ("brzuch_g", "Prosty brzucha – górna część", "Brzuch / Core", 1.0),
    ("brzuch_d", "Prosty brzucha – dolna część", "Brzuch / Core", .8),
    ("skosne", "Skośne brzucha", "Brzuch / Core", .6),
    ("prosty_uda", "Prosty uda", "Czworogłowe", .9),
    ("obsz_bo", "Obszerny boczny", "Czworogłowe", 1.0),
    ("obsz_przy", "Obszerny przyśrodkowy", "Czworogłowe", .9),
    ("dwugl_uda", "Dwugłowy uda (strona zewnętrzna)", "Dwugłowe", 1.0),
    ("polscieg", "Półścięgnisty i półbłoniasty (strona wewnętrzna)", "Dwugłowe", 1.0),
    ("posl_w", "Pośladkowy wielki", "Pośladki", 1.0),
    ("posl_s", "Pośladkowy średni", "Pośladki", .5),
    ("przywod", "Przywodziciele (wewnętrzna strona uda)", "Pośladki", .35),
    ("brzuchaty", "Brzuchaty łydki", "Łydki", 1.0),
    ("plaszcz", "Płaszczkowaty", "Łydki", .7),
    ("piszcz", "Piszczelowy przedni", "Łydki", .15),
]
MUSCLE_BY_ID = {m[0]: m for m in MUSCLES}
MUSCLE_INDEX = {m[0]: i for i, m in enumerate(MUSCLES)}
MUSCLE_SHORT = {"klatka_g": "część górna", "klatka_d": "część środkowa i dolna", "bark_p": "przedni akton",
                "bark_b": "boczny akton", "bark_t": "tylny akton", "kaptury": "kaptury (górny czworoboczny)",
                "plecy_sr": "środek pleców", "najszerszy": "najszerszy grzbietu", "prostowniki": "prostowniki grzbietu",
                "biceps": "dwugłowy ramienia", "ramienny": "ramienny", "tri_dl": "głowa długa",
                "tri_bo": "głowa boczna i przyśrodkowa", "zginacze": "zginacze", "prost_pr": "prostowniki",
                "ram_prom": "ramienno-promieniowy", "brzuch_g": "prosty – część górna",
                "brzuch_d": "prosty – część dolna", "skosne": "skośne", "prosty_uda": "prosty uda",
                "obsz_bo": "obszerny boczny", "obsz_przy": "obszerny przyśrodkowy", "dwugl_uda": "dwugłowy uda",
                "polscieg": "półścięgnisty i półbłoniasty", "posl_w": "pośladkowy wielki", "posl_s": "pośladkowy średni",
                "przywod": "przywodziciele", "brzuchaty": "brzuchaty łydki", "plaszcz": "płaszczkowaty",
                "piszcz": "piszczelowy przedni"}
GROUP_LABEL = {"Czworogłowe": "Uda – przód", "Dwugłowe": "Uda – tył",
               "Pośladki": "Pośladki i biodra", "Brzuch / Core": "Brzuch i core"}
# reguły: {partia: [(słowa w nazwie ćwiczenia, {mięsień: udział})]} - pierwsza pasująca reguła partii wygrywa
MUSCLE_SPLIT_RULES = {
    "Klatka": [(("skos dodatni", "z nogami w gorze", "linki z dolu", "gilotyn", "landmine", "hammer – skos", "svend"),
                {"klatka_g": 1.0, "klatka_d": .55}),
               (("skos ujemny", "dipy", "linki z gory", "z rekami w gorze"), {"klatka_g": .3, "klatka_d": 1.0})],
    "Barki": [(("wznosy", "bokiem"), None),
              (("odwrotne", "face pull", "w tyl", "wioslowanie", "sciaganie", "podciaganie", "zwis", "liny"),
               {"bark_t": 1.0, "bark_b": .35, "bark_p": .1}),
              (("do brody",), {"bark_b": 1.0, "bark_p": .5, "bark_t": .3}),
              (("nad glowe", "zolniersk", "zza karku", "pike", "staniu na rekach", "push press", "kettlebella",
                "wejscia po scianie", "thrusters", "wall balls", "stojac", "siedzac"), {"bark_p": 1.0, "bark_b": .65, "bark_t": .25}),
              (("wyciskanie", "pompki", "dipy", "rozpietki", "svend", "burpees"), {"bark_p": 1.0, "bark_b": .3, "bark_t": .1})],
    "Plecy": [(("szrugsy", "do brody"), {"kaptury": 1.0, "plecy_sr": .4, "najszerszy": .1, "prostowniki": .1}),
              (("martwy", "good morning", "sklony ze sztanga", "wyprosty", "superman", "swing", "zarzut", "rwanie",
                "podrzut", "przewracanie", "farmera", "walizka", "sanek", "ptaszek"),
               {"prostowniki": 1.0, "kaptury": .55, "plecy_sr": .45, "najszerszy": .35}),
              (("podciaganie", "sciaganie", "zwis", "pullover", "muscle-up", "prostych rekach", "kolko ab", "ergometr",
                "skierg", "plywanie"), {"najszerszy": 1.0, "plecy_sr": .55, "kaptury": .25, "prostowniki": .1}),
              (("wioslowanie", "face pull", "odwrotne", "krzyzowanie", "seal row", "t-bar"),
               {"plecy_sr": 1.0, "najszerszy": .85, "kaptury": .45, "prostowniki": .3})],
    "Biceps": [(("mlotkowe", "nachwytem", "zottman"), {"biceps": .55, "ramienny": 1.0}),
               (("podciaganie", "wioslowanie", "sciaganie", "muscle-up", "liny", "ergometr", "skierg", "plywanie"),
                {"biceps": .9, "ramienny": 1.0})],
    "Triceps": [(("francuskie", "za glowe", "za glowa", "nad glowa", "nad glowe"), {"tri_dl": 1.0, "tri_bo": .55}),
                (("prostowanie", "kickbacks", "tygrysie"), {"tri_dl": .6, "tri_bo": 1.0}),
                (("wyciskanie", "pompki", "dipy", "press"), {"tri_dl": .55, "tri_bo": 1.0})],
    "Przedramiona": [(("nachwytem", "wrist roller", "nawijanie"), {"prost_pr": 1.0, "ram_prom": .8, "zginacze": .4}),
                     (("mlotkowe", "zottman"), {"ram_prom": 1.0, "prost_pr": .5, "zginacze": .45}),
                     (("nadgarstk", "sciskacz", "zwis", "farmera", "walizka", "szczypcach", "recznik", "grubym"),
                      {"zginacze": 1.0, "prost_pr": .35, "ram_prom": .3})],
    "Brzuch / Core": [(("skret", "boczn", "bokiem", "rowerek", "drwal", "pallof", "wycieraczki", "landmine 180",
                        "walizka", "naprzemienne", "tureckie"), {"skosne": 1.0, "brzuch_g": .45, "brzuch_d": .45}),
                      (("unoszenie nog", "unoszenie kolan", "nogi do drazka", "nozyce", "scyzoryki", "smocza flaga",
                        "l-sit", "martwy robak", "wspinaczka"), {"brzuch_d": 1.0, "brzuch_g": .55, "skosne": .4}),
                      (("brzuszki", "allachy", "siady", "hollow", "kolyska", "kolko ab"),
                       {"brzuch_g": 1.0, "brzuch_d": .55, "skosne": .4}),
                      (("deska", "proznia", "ptaszek"), {"brzuch_g": .8, "brzuch_d": .8, "skosne": .7})],
    "Czworogłowe": [(("prostowanie nog", "prostowanie nogi", "sissy"), {"prosty_uda": 1.0, "obsz_bo": .9, "obsz_przy": .8}),
                    (("wykroki", "bulgarski", "zakroki", "pistolet", "kozacki", "krewetkowy", "wejscia", "wskoki",
                      "jednonoz"), {"obsz_przy": 1.0, "obsz_bo": .85, "prosty_uda": .6}),
                    (("rower", "bieg", "sprinty", "podbiegi", "stepper", "skakanka", "pajacyki", "orbitrek", "sanek",
                      "wspinaczka"), {"prosty_uda": 1.0, "obsz_bo": .8, "obsz_przy": .7}),
                    (("przysiad", "suwnica", "hack", "pendulum", "krzeselko", "thrusters", "wall balls"),
                     {"obsz_bo": 1.0, "obsz_przy": .9, "prosty_uda": .55})],
    "Dwugłowe": [(("rumunski", "prostych nogach", "good morning", "swing"), {"dwugl_uda": .85, "polscieg": 1.0})],
    "Pośladki": [(("przywodzenie",), {"przywod": 1.0, "posl_w": .1, "posl_s": .1}),
                 (("odwodzenie nog na maszynie",), {"posl_s": 1.0, "posl_w": .4, "przywod": .05}),
                 (("odwodzenie nogi w tyl",), {"posl_w": 1.0, "posl_s": .4, "przywod": .05}),
                 (("sumo", "kozacki"), {"posl_w": 1.0, "przywod": .85, "posl_s": .4}),
                 (("wykroki", "bulgarski", "pistolet", "jednonoz", "zakroki", "wejscia", "krewetkowy", "deska bokiem"),
                  {"posl_w": 1.0, "posl_s": .75, "przywod": .4}),
                 (("hip thrust", "mostek"), {"posl_w": 1.0, "posl_s": .5, "przywod": .2})],
    "Łydki": [(("siedzac",), {"plaszcz": 1.0, "brzuchaty": .45, "piszcz": .1}),
              (("unoszenie palcow",), {"piszcz": 1.0, "brzuchaty": .1, "plaszcz": .1}),
              (("skakanka", "bieg", "sprinty", "wskoki", "wyskok", "podbiegi", "pajacyki"),
               {"brzuchaty": 1.0, "plaszcz": .7, "piszcz": .45}),
              (("rower", "stepper", "marsz", "nordic", "wedrowka", "orbitrek", "rolki", "sanek"),
               {"plaszcz": 1.0, "brzuchaty": .7, "piszcz": .4}),
              (("wspiecia", "osle"), {"brzuchaty": 1.0, "plaszcz": .6, "piszcz": .1})],
}
_SPLIT = {}


def _mnorm(s):
    return unicodedata.normalize("NFD", str(s).lower().replace("ł", "l")).encode("ascii", "ignore").decode()


def muscle_split(ex):
    """Jak bodziec każdej partii ćwiczenia rozkłada się na jej mięśnie: {partia: {mięsień: udział 0-1}} (najmocniej
    pracujący mięsień partii = 1). Reguły wg nazwy ćwiczenia (MUSCLE_SPLIT_RULES), w innym razie udziały bazowe."""
    if ex is None:
        return {}
    if ex.id in _SPLIT:
        return _SPLIT[ex.id]
    name, out = _mnorm(ex.name), {}
    for g in ex.gw:
        base = {m[0]: m[3] for m in MUSCLES if m[2] == g}
        if not base:
            continue
        w = dict(base)
        for words, ws in MUSCLE_SPLIT_RULES.get(g, []):
            if g == "Barki" and words == ("wznosy", "bokiem"):          # wznosy: bokiem - boczny, w przód - przedni
                if "wznosy" in name:
                    w = {"bark_b": 1.0, "bark_p": .25, "bark_t": .3} if ("bokiem" in name) else \
                        {"bark_p": 1.0, "bark_b": .3, "bark_t": .1}
                    break
                continue
            if any(_mnorm(k) in name for k in words):
                w = dict(ws)
                break
        top = max(w.values()) or 1.0
        out[g] = {m: v / top for m, v in w.items() if m in base}
    _SPLIT[ex.id] = out
    return out


def recovery_at(state, now):
    """Pozostały czas regeneracji [h] i zmęczenie 0-1 w chwili now ze stanu muscle_recovery (bez przeliczania)."""
    if not state.get("t_ref"):
        return 0.0, 0.0
    rem = max(0.0, state["R"] - (now - state["t_ref"]).total_seconds() / 3600.0)
    return rem, rem / state["tmax"]


FATIGUE_STOPS = [(0.0, (47, 116, 255)), (.33, (125, 92, 240)), (.66, (224, 69, 123)), (1.0, (255, 42, 42))]


def fatigue_color(frac):
    """Płynny kolor zmęczenia: niebieski (wypoczęta) -> fiolet -> czerwony (mocno zmęczona)."""
    f = clamp(frac, 0.0, 1.0)
    for (a, ca), (b, cb) in zip(FATIGUE_STOPS, FATIGUE_STOPS[1:]):
        if f <= b:
            u = (f - a) / (b - a)
            return "#%02x%02x%02x" % tuple(int(round(x + (y - x) * u)) for x, y in zip(ca, cb))
    return "#%02x%02x%02x" % FATIGUE_STOPS[-1][1]


def mix_color(c1, c2, u):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(round(x + (y - x) * u)) for x, y in zip(a, b))


def fmt_countdown(hours):
    sec = max(0, int(round(hours * 3600)))
    d, r = divmod(sec, 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    return (f"{d} d " if d else "") + f"{h:02d}:{m:02d}:{s:02d}"


# sylwetka mapy ciała (v1.3: przeniesiona z interfejsu komputera - ta sama na komputerze i telefonie):
# współrzędne w układzie 200 x 460 (oś x = 100); kształt prawej strony odbijany lustrzanie
def body_mirror(pts):
    return [(200 - x, y) for x, y in pts]


def body_full(right):
    return right + [(200 - x, y) for x, y in reversed(right)][1:-1]


# v2.3.1: nowy, dokładniejszy model sylwetki - proporcje 8 głów (głowa ok. 56 j.), osobno przód i tył, 30 mięśni
# (MUSCLES) zamiast 11 plam; wersja żeńska = ta sama anatomia z innymi proporcjami (węższe barki i talia, szersze
# biodra, piersi, włosy). Element: (rodzaj, mięsień albo None, punkty prawej strony / owal, odbicie, nazwa).
# Rodzaje: "hair" (za sylwetką), "base" (skóra), "deco" (mięśnie bez osobnej regeneracji), "mus" (mięsień z MUSCLES),
# "top" (włosy na głowie), "oval" (owal x1, y1, x2, y2). Kształty są wygładzane (jak Tk smooth=True).
def _B(kind, ref, pts, mir=True, name=None):
    return (kind, ref, tuple(pts) if kind == "oval" else tuple(tuple(p) for p in pts), mir, name or ref or kind)


_SIL = [  # skóra - ta sama na przodzie i tyle
    _B("oval", None, (79, 2, 121, 58), False, "glowa"),
    _B("base", None, [(90, 48), (110, 48), (113, 74), (87, 74)], False, "szyja"),
    _B("base", None, body_full([(100, 66), (111, 66), (121, 70), (133, 74), (143, 78), (149, 85), (149, 99),
                                (145, 113), (142, 129), (141, 147), (137, 164), (133, 180), (134, 196), (138, 210),
                                (140, 224), (132, 234), (115, 240), (100, 242)]), False, "tulow"),
    _B("base", None, [(143, 80), (154, 79), (162, 86), (166, 100), (167, 116), (166, 136), (165, 152), (162, 166),
                      (157, 176), (150, 176), (146, 164), (144, 146), (144, 124), (142, 100)], True, "ramie"),
    _B("base", None, [(148, 168), (162, 164), (169, 172), (173, 188), (173, 206), (172, 222), (170, 232), (162, 236),
                      (158, 234), (155, 222), (151, 204), (148, 186)], True, "przedramie"),
    _B("base", None, [(157, 231), (171, 229), (176, 241), (176, 259), (170, 272), (162, 271), (157, 258), (155, 244)],
       True, "dlon"),
    _B("base", None, [(100, 240), (116, 238), (132, 230), (140, 226), (145, 244), (146, 266), (144, 292), (139, 316),
                      (133, 336), (118, 342), (106, 336), (103, 310), (101, 280), (100, 256)], True, "udo"),
    _B("base", None, [(105, 328), (132, 328), (135, 344), (130, 358), (110, 358), (105, 344)], True, "kolano"),
    _B("base", None, [(106, 350), (131, 347), (137, 362), (138, 384), (134, 408), (129, 428), (125, 438), (113, 438),
                      (110, 422), (107, 402), (105, 378)], True, "podudzie"),
    _B("base", None, [(111, 432), (126, 432), (131, 444), (137, 452), (135, 459), (108, 459), (109, 444)], True,
       "stopa"),
]
# podwojony punkt = ostry koniec (ścięgno); mięśnie przylegają do siebie z wąską szczeliną
BODY_MODEL = {
    "front": [
        _B("top", None, [(79, 26), (79, 12), (88, 3), (100, 0), (112, 3), (121, 12), (121, 26), (117, 15), (106, 10),
                         (94, 10), (83, 15)], False, "wlosy"),
        _B("mus", "kaptury", [(111, 63), (111, 63), (119, 67), (130, 72), (141, 76), (141, 76), (131, 78), (120, 76),
                              (113, 72)]),
        _B("mus", "bark_p", [(129, 79), (140, 76), (147, 80), (150, 90), (150, 104), (148, 116), (146, 126), (146, 126),
                             (141, 116), (136, 104), (131, 92), (127, 84)]),
        _B("mus", "bark_b", [(146, 77), (154, 79), (161, 87), (165, 99), (165, 113), (161, 124), (155, 131), (155, 131),
                             (152, 118), (152, 102), (150, 88)]),
        _B("mus", "klatka_g", [(102, 81), (112, 79), (124, 79), (133, 82), (140, 89), (145, 98), (145, 98), (134, 98),
                               (122, 99), (110, 99), (102, 98)]),
        _B("mus", "klatka_d", [(102, 101), (114, 102), (126, 102), (137, 101), (145, 102), (145, 102), (142, 112),
                               (136, 122), (126, 130), (114, 133), (105, 131), (102, 124), (102, 112)]),
        _B("deco", None, [(130, 122), (138, 118), (141, 122), (141, 126), (134, 129)], True, "zebate1"),
        _B("deco", None, [(131, 133), (139, 129), (142, 134), (141, 138), (134, 140)], True, "zebate2"),
        _B("deco", None, [(131, 144), (139, 141), (141, 146), (140, 150), (133, 151)], True, "zebate3"),
        _B("mus", "brzuch_g", [(103, 135), (111, 134), (119, 135), (121, 141), (120, 149), (111, 150), (103, 150)],
           True, "abs1"),
        _B("mus", "brzuch_g", [(103, 153), (111, 153), (120, 153), (121, 160), (120, 167), (111, 168), (103, 168)],
           True, "abs2"),
        _B("mus", "brzuch_d", [(103, 171), (111, 171), (120, 171), (120, 178), (119, 186), (111, 187), (103, 187)],
           True, "abs3"),
        _B("mus", "brzuch_d", [(103, 190), (111, 190), (119, 190), (118, 203), (114, 216), (108, 228), (103, 234),
                               (103, 234)], True, "abs4"),
        _B("mus", "skosne", [(123, 138), (127, 140), (131, 150), (138, 152), (141, 160), (139, 176), (137, 192),
                             (137, 204), (133, 214), (126, 222), (119, 230), (119, 230), (119, 214), (121, 196),
                             (122, 176), (122, 156)]),
        _B("mus", "biceps", [(148, 112), (154, 108), (160, 114), (163, 126), (163, 140), (160, 153), (156, 164),
                             (153, 172), (153, 172), (150, 162), (147, 148), (146, 132), (146, 120)]),
        _B("mus", "ramienny", [(161, 138), (165, 142), (166, 154), (163, 165), (158, 171), (158, 171), (160, 158),
                               (160, 148)]),
        _B("mus", "ram_prom", [(158, 166), (164, 163), (169, 170), (172, 184), (172, 198), (170, 212), (168, 222),
                               (168, 222), (165, 206), (162, 190), (159, 176)]),
        _B("mus", "zginacze", [(149, 172), (155, 170), (160, 178), (163, 192), (164, 208), (164, 222), (162, 232),
                               (162, 232), (157, 222), (153, 206), (150, 190), (148, 180)]),
        _B("mus", "przywod", [(102, 244), (110, 241), (121, 242), (127, 245), (124, 258), (118, 274), (112, 292),
                              (108, 302), (108, 302), (104, 288), (102, 270), (101, 256)]),
        _B("mus", "prosty_uda", [(133, 240), (138, 246), (139, 262), (136, 282), (131, 302), (126, 318), (122, 326),
                                 (122, 326), (118, 312), (120, 292), (125, 272), (130, 254)]),
        _B("mus", "obsz_bo", [(139, 232), (143, 244), (145, 262), (144, 282), (141, 302), (137, 318), (132, 332),
                              (127, 338), (127, 338), (127, 324), (132, 306), (137, 286), (140, 266), (140, 248)]),
        _B("mus", "obsz_przy", [(113, 300), (118, 304), (122, 314), (124, 326), (121, 335), (113, 337), (109, 332),
                                (109, 318), (110, 306)]),
        _B("deco", None, [(133, 229), (137, 231), (132, 250), (124, 272), (116, 292), (110, 310), (107, 326),
                          (105, 324), (107, 308), (112, 290), (120, 270), (128, 248)], True, "krawiecki"),
        _B("mus", "brzuchaty", [(106, 360), (111, 356), (116, 362), (118, 376), (117, 392), (113, 404), (109, 408),
                                (109, 408), (107, 394), (106, 378)]),
        _B("mus", "piszcz", [(121, 360), (127, 357), (131, 364), (133, 378), (132, 394), (129, 408), (126, 420),
                             (124, 430), (124, 430), (122, 416), (121, 398), (120, 380)]),
        _B("mus", "plaszcz", [(133, 382), (136, 378), (138, 390), (136, 404), (132, 416), (129, 422), (129, 422),
                              (131, 406)], True, "plasz1"),
        _B("mus", "plaszcz", [(107, 402), (112, 408), (114, 418), (112, 428), (110, 432), (110, 432), (108, 420)],
           True, "plasz2"),
    ],
    "back": [
        _B("top", None, [(79, 30), (79, 12), (88, 3), (100, 0), (112, 3), (121, 12), (121, 30), (118, 44), (110, 50),
                         (100, 51), (90, 50), (82, 44)], False, "wlosy"),
        _B("mus", "kaptury", [(101, 54), (106, 58), (110, 64), (118, 69), (130, 74), (142, 78), (148, 81), (148, 81),
                              (138, 86), (126, 89), (114, 92), (102, 96)]),
        _B("mus", "plecy_sr", [(102, 99), (112, 95), (124, 92), (132, 94), (128, 104), (122, 118), (116, 134),
                               (110, 150), (105, 164), (101, 174), (101, 174)]),
        _B("deco", None, [(130, 96), (138, 93), (146, 98), (148, 108), (146, 118), (140, 124), (132, 126), (127, 120),
                          (127, 108)], True, "podgrzebieniowy"),
        _B("mus", "bark_t", [(139, 83), (148, 82), (155, 87), (159, 96), (160, 106), (156, 110), (149, 104), (143, 95)]),
        _B("mus", "bark_b", [(150, 80), (157, 83), (162, 90), (165, 101), (165, 114), (162, 124), (158, 130),
                             (158, 130), (158, 116), (157, 104), (155, 92)]),
        _B("mus", "najszerszy", [(131, 124), (140, 121), (147, 117), (149, 122), (144, 128), (136, 131), (130, 131)],
           True, "obly"),
        _B("mus", "najszerszy", [(147, 126), (146, 138), (143, 152), (140, 168), (137, 184), (135, 198), (133, 208),
                                 (124, 210), (116, 204), (112, 192), (110, 180), (108, 170), (112, 160), (118, 148),
                                 (126, 138), (136, 132)]),
        _B("mus", "prostowniki", [(102, 166), (107, 164), (111, 174), (114, 190), (115, 206), (113, 220), (108, 230),
                                  (102, 232), (102, 232)]),
        _B("mus", "skosne", [(134, 186), (139, 182), (141, 192), (140, 204), (136, 214), (130, 216), (130, 216),
                             (132, 204)]),
        _B("mus", "tri_dl", [(146, 108), (152, 104), (155, 114), (156, 130), (155, 146), (152, 158), (149, 166),
                             (149, 166), (146, 152), (144, 134), (144, 118)]),
        _B("mus", "tri_bo", [(155, 102), (161, 104), (165, 114), (166, 130), (164, 146), (160, 158), (156, 166),
                             (156, 166), (157, 150), (158, 134), (157, 118)]),
        _B("mus", "ram_prom", [(163, 164), (168, 166), (171, 176), (172, 190), (170, 198), (170, 198), (167, 184),
                               (164, 174)]),
        _B("mus", "prost_pr", [(154, 172), (161, 170), (166, 178), (170, 192), (171, 208), (170, 222), (168, 230),
                               (168, 230), (164, 218), (160, 204), (156, 190), (153, 180)]),
        _B("mus", "zginacze", [(148, 174), (152, 172), (154, 186), (156, 202), (158, 218), (160, 230), (160, 230),
                               (155, 222), (151, 206), (148, 190)]),
        _B("mus", "posl_s", [(116, 203), (126, 198), (136, 200), (142, 208), (144, 220), (141, 230), (136, 224),
                             (128, 218), (120, 214)]),
        _B("mus", "posl_w", [(102, 214), (112, 210), (124, 214), (134, 222), (141, 232), (143, 246), (140, 258),
                             (132, 266), (120, 270), (108, 270), (102, 266)]),
        _B("mus", "przywod", [(101, 268), (106, 272), (108, 284), (106, 296), (103, 304), (103, 304), (101, 290)]),
        _B("mus", "polscieg", [(107, 273), (116, 273), (120, 283), (121, 298), (120, 314), (117, 328), (114, 340),
                               (114, 340), (110, 326), (107, 310), (105, 292)]),
        _B("mus", "dwugl_uda", [(122, 273), (132, 269), (139, 278), (141, 294), (139, 312), (134, 326), (128, 338),
                                (128, 338), (124, 324), (122, 306), (121, 288)]),
        _B("mus", "brzuchaty", [(106, 350), (112, 346), (118, 350), (120, 362), (120, 378), (117, 390), (112, 398),
                                (112, 398), (108, 388), (105, 370)], True, "lydka_przy"),
        _B("mus", "brzuchaty", [(121, 350), (128, 346), (134, 352), (136, 366), (135, 380), (130, 390), (124, 394),
                                (124, 394), (122, 378), (121, 362)], True, "lydka_boczna"),
        _B("mus", "plaszcz", [(108, 396), (114, 402), (120, 398), (126, 396), (132, 392), (134, 402), (131, 414),
                              (126, 422), (120, 428), (115, 428), (110, 420)]),
    ],
}
# kobieta: proporcje (szerokość względem osi x = 100 zależnie od wysokości y) i własne kształty
_FEM_SCALE = [(0, .94), (60, .92), (80, .88), (120, .9), (160, .9), (186, .86), (212, 1.03), (236, 1.08), (280, 1.04),
              (330, .98), (460, .95)]


def _fem_x(x, y):
    for (y1, s1), (y2, s2) in zip(_FEM_SCALE, _FEM_SCALE[1:]):
        if y <= y2:
            s = s1 + (s2 - s1) * max(0.0, (y - y1)) / (y2 - y1)
            return round(100 + (x - 100) * s, 2)
    return round(100 + (x - 100) * _FEM_SCALE[-1][1], 2)


_FEM_EXTRA = {
    "front": [_B("hair", None, [(77, 30), (78, 10), (90, 0), (100, -2), (110, 0), (122, 10), (123, 30), (126, 52),
                                (129, 72), (119, 76), (116, 52), (114, 30), (100, 22), (86, 30), (84, 52), (81, 76),
                                (71, 72), (74, 52)], False, "wlosy_tyl")],
    "back": [],
}
_FEM_REPLACE = {
    "front": {"klatka_d": _B("mus", "klatka_d", [(102, 101), (114, 101), (127, 100), (138, 103), (145, 103),
                                                  (145, 103), (145, 116), (142, 130), (134, 141), (122, 145),
                                                  (110, 143), (103, 137), (102, 122)]),
              "wlosy": _B("top", None, [(78, 28), (78, 10), (89, 1), (100, -1), (111, 1), (122, 10), (122, 28),
                                        (118, 14), (106, 9), (94, 9), (82, 14)], False, "wlosy"),
              "zebate1": None, "zebate2": None, "zebate3": None,
              "abs1": _B("mus", "brzuch_g", [(103, 148), (111, 147), (119, 148), (120, 153), (119, 159), (111, 160),
                                             (103, 160)], True, "abs1"),
              "abs2": _B("mus", "brzuch_g", [(103, 163), (111, 163), (119, 163), (120, 168), (119, 174), (111, 175),
                                             (103, 175)], True, "abs2"),
              "abs3": _B("mus", "brzuch_d", [(103, 178), (111, 178), (119, 178), (119, 183), (118, 189), (111, 190),
                                             (103, 190)], True, "abs3"),
              "abs4": _B("mus", "brzuch_d", [(103, 193), (111, 193), (118, 193), (117, 205), (113, 218), (108, 228),
                                             (103, 234), (103, 234)], True, "abs4"),
              "skosne": _B("mus", "skosne", [(123, 148), (130, 148), (138, 152), (141, 160), (139, 176), (137, 192),
                                             (137, 204), (133, 214), (126, 222), (119, 230), (119, 230), (119, 214),
                                             (121, 196), (122, 176), (122, 158)])},
    "back": {"wlosy": _B("top", None, [(78, 30), (79, 10), (90, 0), (100, -2), (110, 0), (121, 10), (122, 30),
                                       (125, 54), (126, 76), (114, 84), (100, 86), (86, 84), (74, 76), (75, 54)],
                         False, "wlosy")},
}


def body_model(sex="M"):
    """Sylwetka do mapy regeneracji: {"front": [...], "back": [...]} - każdy element (rodzaj, mięsień, punkty /
    owal, nazwa); kształty z odbiciem lustrzanym są już podwojone. sex = "K" - wersja żeńska."""
    fem = sex == "K"
    out = {}
    for side in ("front", "back"):
        items = list(_FEM_EXTRA[side]) if fem else []
        items += _SIL + [(_FEM_REPLACE[side].get(it[4], it) if fem else it) for it in BODY_MODEL[side]]
        res = []
        for it in items:
            if it is None:
                continue
            kind, ref, pts, mir, name = it
            if kind == "oval":
                x1, y1, x2, y2 = pts
                if fem:
                    x1, x2 = _fem_x(x1, (y1 + y2) / 2), _fem_x(x2, (y1 + y2) / 2)
                res.append((kind, ref, (x1, y1, x2, y2), name))
                continue
            P = [(_fem_x(x, y), y) for x, y in pts] if fem else [tuple(p) for p in pts]
            res.append((kind, ref, P, name))
            if mir:
                res.append((kind, ref, body_mirror(P), name))
        out[side] = res
    return out


# --------------------------------------------------------------------------------------
#  ODZNAKI
# --------------------------------------------------------------------------------------
def T6(*thr):
    return list(enumerate(thr))


def _rec(ids, key="weight", scale=1.0):
    def f(S, D):
        best = 0.0
        for i in ids:
            r = D["records"].get(str(i), {}).get(key)
            if r:
                best = max(best, r["value"])
        return best / scale
    return f


def _rel(ids):
    return lambda S, D: _rec(ids)(S, D) / max(1.0, float(D["profile"]["weight"]))


def _pe(ids, field, scale=1.0):
    return lambda S, D: sum(S["per_ex"].get(i, {}).get(field, 0) for i in ids) / scale


def _s(key):
    return lambda S, D: S[key]


def off_streak(data, today=None):
    """v2.3.3, odznaka „Zaraz umrę”: najdłuższa i bieżąca seria kolejnych dni oznaczonych w kalendarzu jako „Przerwa”
    (calendar_days: kind == "off"). Liczone od pierwszego dnia z ćwiczeniem do wczoraj - dzisiejszy dzień jeszcze trwa.
    Dni regeneracji w trwającej serii treningowej i dni z lekką aktywnością nie są przerwą i przerywają odliczanie."""
    today = today or date.today()
    ds = [h["date"] for h in data.get("history", []) if h.get("ex")]
    try:
        first = date.fromisoformat(min(ds)) if ds else None
    except ValueError:
        first = None
    last = today - timedelta(days=1)
    best = cur = 0
    if first is not None and first <= last:
        for _, info in sorted(calendar_days(data, first, last, today).items()):
            cur = cur + 1 if info["kind"] == "off" else 0
            best = max(best, cur)
    return best, cur


def Bd(id_, name, cat, icon, desc, unit, levels, fn, exs=()):
    return dict(id=id_, name=name, cat=cat, icon=icon, desc=desc, unit=unit, levels=levels, fn=fn, exs=list(exs))


PUSHUPS = [26, 27, 28, 29, 30, 33, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 181]
PULLUPS = [75, 76, 77, 78, 79, 80]
RUN, WALK, BIKE, SWIM = [341, 342, 343, 344], [345, 346, 347], [348, 349, 350], [351]
BCATS = ["Siła", "Kalistenika", "Wytrzymałość", "Regularność", "Doświadczenie", "Dungeony"]
BADGES = [
    Bd("bench", "Pan Ławki", "Siła", "dumbbell", "Wyciśnij {n} leżąc na ławce płaskiej", "kg", T6(40, 60, 80, 100, 130, 160), _rec([1]), [1]),
    Bd("deadlift", "Władca Martwego Ciągu", "Siła", "bolt", "Martwy ciąg z ciężarem {n}", "kg", T6(60, 100, 140, 180, 220, 260), _rec([46, 47, 50]), [46, 47, 50]),
    Bd("squat", "Król Przysiadu", "Siła", "crown", "Przysiad ze sztangą z ciężarem {n}", "kg", T6(50, 80, 110, 140, 180, 220), _rec([201, 202, 203]), [201, 202, 203]),
    Bd("ohp", "Żołnierz OHP", "Siła", "dumbbell", "Wyciskanie żołnierskie z ciężarem {n}", "kg", T6(30, 40, 55, 70, 85, 100), _rec([99, 100]), [99, 100]),
    Bd("row", "Mistrz Wiosła", "Siła", "dumbbell", "Wiosłowanie sztangą z ciężarem {n}", "kg", T6(40, 60, 80, 100, 120, 140), _rec([51, 52, 53]), [51, 52, 53]),
    Bd("thrust", "Tytan Hip Thrustu", "Siła", "bolt", "Hip thrust z ciężarem {n}", "kg", T6(60, 100, 140, 180, 230, 280), _rec([223]), [223]),
    Bd("bench_bw", "Ławka x Masa Ciała", "Siła", "dumbbell", "Wyciśnij {n} swojej masy ciała", "×BW", T6(.5, .75, 1, 1.25, 1.5, 1.75), _rel([1]), [1]),
    Bd("squat_bw", "Przysiad x Masa Ciała", "Siła", "crown", "Przysiad z ciężarem {n} masy ciała", "×BW", T6(.75, 1, 1.5, 1.75, 2, 2.5), _rel([201, 202, 203]), [201, 202, 203]),
    Bd("dl_bw", "Martwy Ciąg x Masa Ciała", "Siła", "bolt", "Martwy ciąg z ciężarem {n} masy ciała", "×BW", T6(1, 1.5, 2, 2.25, 2.5, 3), _rel([46, 47, 50]), [46, 47, 50]),
    Bd("pull_w", "Podciąganie z Dociążeniem", "Siła", "pullup", "Podciągnij się z dodatkowymi {n}", "kg", T6(2.5, 5, 10, 20, 35, 50), _rec(PULLUPS), PULLUPS),
    Bd("dip_w", "Dipy z Dociążeniem", "Siła", "pushup", "Dipy z dodatkowymi {n}", "kg", T6(5, 10, 20, 35, 50, 70), _rec([31]), [31]),
    Bd("pushup_max", "Mistrz Pompek", "Kalistenika", "pushup", "Zrób {n} pompek w jednej serii", "powt.", T6(10, 25, 50, 100, 150, 200), _rec([26], "reps"), [26]),
    Bd("pushup_tot", "Maraton Pompek", "Kalistenika", "pushup", "Łącznie {n} powtórzeń pompek", "powt.", T6(100, 500, 2500, 10000, 25000, 50000), _pe(PUSHUPS, "reps"), PUSHUPS),
    Bd("pullup_max", "Władca Drążka", "Kalistenika", "pullup", "Zrób {n} podciągnięć w jednej serii", "powt.", T6(1, 5, 10, 15, 20, 30), _rec(PULLUPS, "reps"), PULLUPS),
    Bd("dip_max", "Poręczowy", "Kalistenika", "pushup", "{n} dipów w jednej serii", "powt.", T6(5, 10, 20, 30, 40, 50), _rec([31], "reps"), [31]),
    Bd("muscleup", "Pierwszy Muscle-up", "Kalistenika", "pullup", "Wykonaj {n} muscle-up w serii", "powt.", [(2, 1), (3, 3), (4, 5), (5, 10)], _rec([97, 98], "reps"), [97, 98]),
    Bd("onearm", "Pompka na Jednej Ręce", "Kalistenika", "pushup", "Zrób {n} pompek na jednej ręce w serii", "powt.", [(2, 1), (3, 3), (4, 6), (5, 10)], _rec([36], "reps"), [36]),
    Bd("pistol", "Pistolet", "Kalistenika", "bolt", "Zrób {n} przysiadów na jednej nodze (pistol)", "powt.", [(1, 1), (2, 3), (3, 5), (4, 10), (5, 15)], _rec([243], "reps"), [243, 244, 245]),
    Bd("hspu", "Pionowy Wojownik", "Kalistenika", "star", "{n} pompek w staniu na rękach w serii", "powt.", [(1, 1), (2, 5), (3, 10), (4, 15), (5, 25)], _rec([129, 130], "reps"), [129, 130, 131]),
    Bd("handstand", "Stanie na Rękach", "Kalistenika", "star", "Utrzymaj stanie na rękach {n}", "s", T6(10, 20, 30, 60, 90, 120), _rec([132], "time"), [132]),
    Bd("plank", "Deska ze Stali", "Kalistenika", "clock", "Utrzymaj deskę przez {n}", "s", T6(30, 60, 120, 180, 300, 600), _rec([285], "time"), [285]),
    Bd("hang", "Zwis Gorylem", "Kalistenika", "pullup", "Zwis na drążku przez {n}", "s", T6(20, 45, 90, 120, 180, 300), _rec([196], "time"), [196]),
    Bd("lsit", "Mistrz L-sit", "Kalistenika", "clock", "L-sit przez {n}", "s", T6(5, 10, 20, 30, 45, 60), _rec([292, 293], "time"), [292, 293]),
    Bd("dragon", "Smoczy Ogon", "Kalistenika", "flame", "{n} powtórzeń smoczej flagi", "powt.", [(2, 1), (3, 3), (4, 6), (5, 10)], _rec([296], "reps"), [296]),
    Bd("airsquat", "Nogi ze Stali", "Kalistenika", "bolt", "{n} przysiadów w jednej serii", "powt.", T6(25, 50, 100, 150, 200, 300), _rec([238], "reps"), [238]),
    Bd("burpee", "Burpee Maniak", "Kalistenika", "flame", "{n} burpees w jednej serii", "powt.", T6(10, 20, 35, 50, 75, 100), _rec([311], "reps"), [311]),
    Bd("run_tot", "Biegacz", "Wytrzymałość", "runner", "Przebiegnij łącznie {n}", "km", T6(10, 50, 150, 500, 1000, 2500), _pe(RUN, "dist", 1000), RUN),
    Bd("run_long", "Długi Dystans", "Wytrzymałość", "runner", "Jednorazowy bieg na {n}", "km", [(0, 3), (1, 5), (2, 10), (3, 21.1), (4, 30), (5, 42.2)], _rec(RUN, "dist", 1000), RUN),
    Bd("bike_tot", "Kolarz", "Wytrzymałość", "bike", "Przejedź rowerem łącznie {n}", "km", T6(50, 200, 600, 1500, 3000, 6000), _pe(BIKE, "dist", 1000), BIKE),
    Bd("bike_long", "Wyprawa Rowerowa", "Wytrzymałość", "bike", "Jedna trasa rowerowa na {n}", "km", T6(10, 25, 50, 100, 150, 200), _rec(BIKE, "dist", 1000), BIKE),
    Bd("swim_tot", "Pływak", "Wytrzymałość", "swim", "Przepłyń łącznie {n}", "km", T6(1, 5, 15, 40, 100, 250), _pe(SWIM, "dist", 1000), SWIM),
    Bd("walk_tot", "Wędrowiec", "Wytrzymałość", "runner", "Przejdź łącznie {n}", "km", T6(20, 100, 300, 750, 1500, 3000), _pe(WALK, "dist", 1000), WALK),
    Bd("row_tot", "Wioślarz", "Wytrzymałość", "swim", "Przewiosłuj na ergometrze łącznie {n}", "km", T6(5, 25, 75, 200, 500, 1000), _pe([338], "dist", 1000), [338]),
    Bd("cardio_min", "Kondycja", "Wytrzymałość", "clock", "Łączny czas cardio: {n}", "min", T6(60, 300, 1000, 3000, 6000, 12000), _s("cardio_min")),
    Bd("streak", "Ogień Nieustający", "Regularność", "flame", "Utrzymaj serię treningową przez {n} (do 3 dni regeneracji w tygodniu nie przerywa serii)", "dni", T6(3, 7, 14, 30, 100, 365), _s("streak_best")),
    Bd("days", "Weteran Treningu", "Regularność", "calendar", f"Liczba dni treningowych (min. {REG_MIN_XP} XP z ćwiczeń): {{n}}", "dni", T6(5, 20, 50, 100, 250, 500), _s("days_n")),
    Bd("weeks", "Stałość", "Regularność", "calendar", "{n} z co najmniej 3 dniami treningowymi", "tyg.", T6(2, 8, 20, 40, 80, 150), _s("weeks3")),
    Bd("rip", "Zaraz umrę", "Regularność", "tomb", "Zrób sobie {n} przerwy z rzędu - dni oznaczone w kalendarzu jako „Przerwa” (dni regeneracji w serii się nie liczą)", "dni", T6(3, 5, 7, 14, 21, 30), lambda S, D: off_streak(D)[0]),
    Bd("level", "Awans", "Doświadczenie", "star", "Osiągnij poziom {n}", "poz.", T6(3, 5, 10, 20, 35, 50), _s("level")),
    Bd("sets", "Seria za Serią", "Doświadczenie", "dumbbell", "Wykonaj łącznie {n} serii", "serii", T6(25, 100, 500, 1500, 4000, 10000), _s("sets")),
    Bd("reps", "Licznik Powtórzeń", "Doświadczenie", "dumbbell", "Wykonaj łącznie {n} powtórzeń", "powt.", T6(250, 1000, 5000, 15000, 40000, 100000), _s("reps")),
    Bd("tonnage", "Dźwigacz", "Doświadczenie", "bolt", "Podnieś łącznie {n}", "kg", T6(1000, 5000, 25000, 100000, 300000, 1000000), _s("tonnage")),
    Bd("bestday", "Szał Dnia", "Doświadczenie", "flame", "Zdobądź {n} w jeden dzień", "XP", T6(500, 1000, 2000, 3500, 6000, 10000), _s("best_day")),
    Bd("records", "Łowca Rekordów", "Doświadczenie", "trophy", "Pobij łącznie {n}", "rek.", T6(1, 5, 20, 50, 120, 300), _s("records_broken")),
    Bd("explorer", "Odkrywca", "Doświadczenie", "star", "Wypróbuj {n} różnych ćwiczeń", "ćw.", T6(5, 15, 30, 60, 100, 160), _s("distinct")),
    Bd("dg_total", "Pogromca Dungeonów", "Dungeony", "sword", "Pokonaj {n} dungeonów", "razy", T6(1, 5, 15, 40, 80, 150), _s("clears")),
    Bd("dg_hard", "Zdobywca Trudności", "Dungeony", "crown", "Pokonaj {n} dungeonów poziomu Diament lub wyżej", "razy", [(1, 1), (2, 3), (3, 10), (4, 25), (5, 50)], lambda S, D: sum(S["clears_tier"][3:])),
    Bd("dg_elite", "Elitarny Pogromca", "Dungeony", "sword", "Pokonaj {n} dungeonów poziomu Elita", "razy", [(2, 1), (3, 5), (4, 15), (5, 30)], lambda S, D: S["clears_tier"][5]),
    Bd("dg_var", "Wszechstronny Poszukiwacz", "Dungeony", "shield", "Pokonaj {n} różnych dungeonów", "różnych", T6(1, 3, 6, 10, 15, 20), _s("dg_distinct")),
]
BADGE_BY_ID = {b["id"]: b for b in BADGES}


def badge_values(data, S=None):
    """Bieżąca wartość miary każdej odznaki (do sprawdzenia, czy próg jest nadal spełniony)."""
    S = S or compute_stats(data)
    return {b["id"]: float(b["fn"](S, data)) for b in BADGES}


def undo_summary_text(res, limit=8):
    """Opis skutków cofnięcia (okno potwierdzenia / podsumowanie) z wyniku Engine.undo_entry."""
    def cut(items):
        return items[:limit] + ([f"   … i {len(items) - limit} więcej"] if len(items) > limit else [])
    L = ["Z zapisu zniknie:"]
    L += cut([f"   • {e['date']}  {e['name']}   (−{e['xp']:.0f} XP)" for e in res["entries"]])
    if res.get("adjusted"):
        L.append("\nPóźniejsze wpisy tego ćwiczenia - nagroda za progres przeliczona bez cofniętego wpisu:")
        L += cut([f"   • {a['date']}  {a['name']}   ({'+' if a['xp'] > 0 else '−'}{abs(a['xp']):.0f} XP)"
                  for a in res["adjusted"]])
    lv = f"   (poziom {res['lvl0']} → {res['lvl1']})" if res["lvl1"] != res["lvl0"] else ""
    L.append(f"\nŁącznie XP: {'−' if res['xp'] >= 0 else '+'}{abs(res['xp']):.0f}{lv}")
    if res["records"]:
        L.append("\nRekordy wracają do stanu bez tego wpisu:")
        L += cut([f"   • {r['ex']} - {rec_label(r['key'])}: {rec_value(r['key'], r['old']) if r['old'] is not None else '—'}"
                  f" → {rec_value(r['key'], r['new']) if r['new'] is not None else 'brak rekordu'}" for r in res["records"]])
    if res["quests"]:
        L.append("\nZadania wracają do stanu „w toku” (nagroda odjęta):")
        L += cut([f"   • {q['text']}   (−{q['xp']:.0f} XP)" for q in res["quests"]])
    if res["badges"]:
        L.append("\nOdznaki do odebrania (próg nie jest już spełniony):")
        L += cut([f"   • {b['name']} - {TIERS[b['tier']][0]}" for b in res["badges"]])
    for g in res["dungeon"]:
        parts = (["ukończenie cofnięte (premia, licznik, rekord czasu)"] if g.get("cleared") else []) + \
                (["podejście przywrócone - można wejść ponownie"] if g.get("attempt") else [])
        L.append(f"\nDungeon {g['name']}: " + ", ".join(parts))
    L.append("\nKalendarz, statystyki, dzienne XP, atrybuty partii i mapa zmęczenia mięśni zostaną przeliczone "
             "tak, jakby tego wpisu nigdy nie było. Tej operacji nie można odwrócić.")
    return "\n".join(L)


def eval_badges(data, today_iso, S=None, only=None):
    S = S or compute_stats(data)
    got = data.setdefault("badges", {})
    new = []
    for b in BADGES:
        if only and b["id"] not in only:
            continue
        v = b["fn"](S, data)
        rec = got.setdefault(b["id"], {})
        for tier, thr in b["levels"]:
            if v >= thr and str(tier) not in rec:
                rec[str(tier)] = today_iso
                new.append((b, tier))
        if not rec:
            got.pop(b["id"], None)
    return new


def best_tier(data, bid):
    rec = data.get("badges", {}).get(bid, {})
    return max((int(t) for t in rec), default=-1)


def best_badge_for_ex(data, ex_id):
    best = None
    for b in BADGES:
        if ex_id in b["exs"]:
            t = best_tier(data, b["id"])
            if t >= 0 and (best is None or t > best[1]):
                best = (b, t)
    return best


def fmt_unit(v, unit):
    return f"{fmt(v)} {unit}"


# --------------------------------------------------------------------------------------
#  STATYSTYKI - WIERSZE TABELI (v1.3: przeniesione z interfejsu komputera - wspólne dla komputera i telefonu)
# --------------------------------------------------------------------------------------
def stat_rows(data, S=None):
    """Wiersze statystyk gracza: (kategoria, nazwa, wartość, powiązanie). Powiązanie: id odznaki, id ćwiczenia (int)
    albo None - tekst powiązanej odznaki daje stat_link_text."""
    S = S or compute_stats(data)
    rows = [("Ogólne", "Łączna liczba serii", S["sets"], "sets"), ("Ogólne", "Łączna liczba powtórzeń", S["reps"], "reps"),
            ("Ogólne", f"Dni treningowe (min. {REG_MIN_XP} XP z ćwiczeń)", S["days_n"], "days"),
            ("Ogólne", "Obecna seria treningowa (dni, do 3 dni regeneracji / tydzień)", S["streak_cur"], "streak"),
            ("Ogólne", "Rekordowa seria treningowa (dni)", S["streak_best"], "streak"),
            ("Ogólne", "Tygodnie z co najmniej 3 dniami treningowymi", S["weeks3"], "weeks"),
            ("Ogólne", "Łączny podniesiony ciężar (kg)", fmt(round(S["tonnage"])), "tonnage"),
            ("Ogólne", "Rekord XP w jeden dzień", f"{int(S['best_day'])} XP  ({S['best_day_date']})" if S["best_day"] else "—", "bestday"),
            ("Ogólne", "Pobite rekordy (łącznie)", S["records_broken"], "records"),
            ("Ogólne", "Różne wykonane ćwiczenia", S["distinct"], "explorer"),
            ("Ogólne", "Łączne XP", int(data["total_xp"]), "level"), ("Ogólne", "Poziom postaci", S["level"], "level"),
            ("Cardio", "Łączny czas cardio (min)", fmt(round(S["cardio_min"])), "cardio_min")]
    for name, ids, bid in (("Przebiegnięte km", RUN, "run_tot"), ("Przejechane rowerem km", BIKE, "bike_tot"),
                           ("Przepłynięte km", SWIM, "swim_tot"), ("Przejście / wędrówki km", WALK, "walk_tot"),
                           ("Ergometr wioślarski km", [338], "row_tot")):
        km = sum(S["per_ex"].get(i, {}).get("dist", 0) for i in ids) / 1000.0
        rows.append(("Cardio", name, f"{km:.1f}", bid))
    rows += [("Zadania", "Wykonane zadania (łącznie)", S["quests_done"], None),
             ("Zadania", "Wykonane zadania w tym tygodniu", S["quests_week"], None),
             ("Zadania", "Wykonane zadania dzisiaj", S["quests_today"], None),
             ("Zadania", "XP zdobyte za zadania", int(S["quests_xp"]), None)]
    rows += [("Dungeony", "Pokonane dungeony (łącznie)", S["clears"], "dg_total"),
             ("Dungeony", "Różne pokonane dungeony", S["dg_distinct"], "dg_var")]
    for i, tn in enumerate(TIER_NAMES):
        rows.append(("Dungeony", f"Pokonane dungeony: {tn}", S["clears_tier"][i], "dg_elite" if i == 5 else "dg_total"))
    for ex in EXERCISES:
        pe = S["per_ex"].get(ex.id)
        if pe and pe["reps_bw"] > 0:
            rows.append(("Powtórzenia bez ciężaru", ex.name, pe["reps_bw"], ex.id))
    return rows


def stat_link_text(data, link):
    """Tekst powiązanej odznaki w tabeli statystyk ("—" gdy brak)."""
    if link is None:
        return "—"
    if isinstance(link, int):
        res = best_badge_for_ex(data, link)
        return f"{res[0]['name']}: {TIER_NAMES[res[1]]}" if res else "—"
    t = best_tier(data, link)
    return TIER_NAMES[t] if t >= 0 else "—"


def exercise_stats_lines(data, ex_id, S=None):
    """Statystyki jednego ćwiczenia (linie tekstu) - None, gdy ćwiczenie nie było wykonywane."""
    S = S or compute_stats(data)
    ex = EX_BY_ID[ex_id]
    pe = S["per_ex"].get(ex.id)
    if pe is None:
        return None
    L_ = [ex.name, "",
          f"Serie: {pe['sets']}   ·   dni treningowe: {len(pe['days'])}",
          f"Powtórzenia łącznie: {pe['reps']}   ·   bez ciężaru: {pe['reps_bw']}",
          f"Podniesiony ciężar łącznie: {fmt(round(pe['tonnage']))} kg"]
    if pe["time"]:
        L_.append(f"Łączny czas: {fmt_time(pe['time'])}")
    if pe["dist"]:
        L_.append(f"Łączny dystans: {fmt_dist(pe['dist'])}")
    L_.append(f"XP z tego ćwiczenia: {int(pe['xp'])}")
    L_.append(f"Pierwszy trening: {pe['first']}   ·   ostatni: {pe['last']}")
    recs = data["records"].get(str(ex.id), {})
    if recs:
        L_.append("")
        L_ += [f"★ {rec_label(k)}: {rec_value(k, r['value'])}  ({r.get('date', '')})" for k, r in recs.items()]
    res = best_badge_for_ex(data, ex.id)
    L_.append("")
    L_.append(f"Najlepsza odznaka: {res[0]['name']} - {TIER_NAMES[res[1]]}" if res else "Najlepsza odznaka: —")
    return L_


# --------------------------------------------------------------------------------------
#  ZADANIA DZIENNE / TYGODNIOWE
#  Każde zadanie z ćwiczeniem ma wymóg liczony z Twojego rekordu (33-66%), więc serie "dla zaliczenia"
#  (np. deska przez sekundę) się nie liczą. v2.0: zadania z ćwiczeniem dotyczą partii ciała o NAJNIŻSZYCH poziomach
#  (Postać -> Atrybuty): dwa pierwsze - najsłabsze partie (nagroda x1.5), trzecie (gdy wypadnie ćwiczenie) - kolejna
#  słaba partia. Ćwiczenie: to, które na tę partię najczęściej wykonujesz; gdy brak - proste ćwiczenie podstawowe.
# --------------------------------------------------------------------------------------
MAIN_GROUPS = ["Klatka", "Plecy", "Barki", "Biceps", "Triceps", "Nogi", "Brzuch / Core"]
BASIC = {"Klatka": [26, 30], "Plecy": [94, 88], "Barki": [127], "Biceps": [77, 160], "Triceps": [184, 28],
         "Nogi": [238, 249, 255], "Brzuch / Core": [297, 285, 305]}
QUEST_V = 2


def group_weight(ex, g):
    return sum(w for k, w in ex.gw.items() if k in LEG) if g == "Nogi" else ex.gw.get(g, 0.0)


def group_level_key(data, g):
    """Poziom partii jak w Postać -> Atrybuty (poziom + postęp do następnego) - do wyboru najsłabszych partii."""
    lvl, into, need = level_info(group_total(data, g), .6 if g == "Nogi" else .3)
    return lvl + into / need


def quest_period(kind, today):
    if kind == "daily":
        return today.isoformat(), today.isoformat()
    start = today - timedelta(days=today.weekday())
    return start.isoformat(), (start + timedelta(days=6)).isoformat()


def quest_bounds(kind, start_iso):
    """Okres zestawu zadań o danym początku: (od, do) - dzień albo tydzień."""
    return start_iso, (start_iso if kind == "daily" else
                       (date.fromisoformat(start_iso) + timedelta(days=6)).isoformat())


def _serie(n):
    return "serię" if n == 1 else "serie" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "serii"


def quest_ref(data, ex, engine):
    """Punkt odniesienia: rekord z Twoich danych (a jeśli go brak - wzorzec ćwiczenia)."""
    recs = data["records"].get(str(ex.id), {})
    g = lambda k: (recs.get(k) or {}).get("value")
    hs = [s for h in data["history"] if h["ex"] == ex.id for s in h["sets"]]
    if ex.mode == "R":
        if ex.f > 0:
            return {"reps": g("reps") or max([s["reps"] for s in hs if not s.get("kg")] or [0])
                    or max(1, int(round(engine.model_reps(ex))))}
        return {"kg": g("weight") or max([s["kg"] for s in hs] or [0]) or engine.ref_1rm(ex) * .8}
    if ex.mode == "H":
        return {"t": g("time") or engine.ref_time(ex)}
    if ex.mode == "D":
        return {"d": g("dist") or ex.dref, "kg": g("weight") or 0.0}
    if ex.mode == "E":
        return {"d": g("dist") or ex.vref * 1800.0}
    return {"t": g("time") or 600.0}


def make_req(ex, ref, pct, bw):
    if ex.mode == "R":
        if ex.f > 0:      # min. 3 powt., chyba że Twoje możliwości są mniejsze - zadanie nie może ich przekraczać
            return {"reps": max(min(3, int(ref["reps"])), 1, int(math.ceil(pct * ref["reps"])))}
        return {"kg": max(2.5, round(pct * ref["kg"] / 2.5) * 2.5), "reps": 6}
    if ex.mode == "H":
        return {"t": max(10, int(round(pct * ref["t"] / 5.0) * 5))}
    if ex.mode == "D":
        r = {"d": max(10, int(round(pct * ref["d"] / 10.0) * 10))}
        if ex.wref > 0:
            r["kg"] = max(2.5, round(pct * (ref["kg"] or ex.wref * bw * .8) / 2.5) * 2.5)
        return r
    if ex.mode == "E":
        return {"d": max(500, int(round(pct * ref["d"] / 100.0) * 100))}
    return {"t": max(60, int(round(pct * ref["t"] / 30.0) * 30))}


def set_count(ex, s, req):
    """Ile serii zadania zalicza jedna seria. Seria będąca wielokrotnością wymogu liczy się wielokrotnie
    (np. 12 powt. przy wymogu 6 = 2 serie), więc jedna długa seria nigdy nie jest gorsza od kilku krótkich."""
    reps, kg, t, d = s.get("reps", 0) or 0, s.get("kg", 0) or 0, s.get("t", 0) or 0, s.get("d", 0) or 0
    if ex.mode == "R":
        return int(reps // max(1, req.get("reps", 1))) if kg >= req.get("kg", 0) else 0
    if ex.mode == "D":
        return int(d // max(1.0, req["d"])) if kg >= req.get("kg", 0) else 0
    if ex.mode == "E":
        ok = t > 0 and (not ex.vref or t >= d / (ex.vref * 2.5))
        return int(d // max(1.0, req["d"])) if ok else 0
    return int(t // max(1.0, req["t"]))


def set_meets(ex, s, req):
    return set_count(ex, s, req) >= 1


def req_text(ex, req, n):
    nm = ex.name
    if ex.mode == "R":
        t = f"Wykonaj {n} {_serie(n)}: {nm} - każda min. {req['reps']} powt."
        return t if ex.f > 0 else t + f" z ciężarem min. {fmt(req['kg'])} kg"
    if ex.mode == "H":
        return f"Wykonaj {n} {_serie(n)}: {nm} - każda min. {fmt_time(req['t'])}"
    if ex.mode == "D":
        return f"{nm}: {n} × min. {fmt(req['d'])} m" + (f" z ciężarem min. {fmt(req['kg'])} kg" if req.get("kg") else "")
    if ex.mode == "E":
        return f"{nm}: " + ("pokonaj" if n == 1 else f"{n} razy pokonaj") + f" min. {fmt_dist(req['d'])}"
    return f"{nm}: {n} × min. {fmt_time(req['t'])}"


def req_set(ex, req):
    s = dict(reps=0, kg=0.0, t=0.0, d=0.0)
    if ex.mode == "R":
        s.update(reps=req.get("reps", 1), kg=req.get("kg", 0.0))
    elif ex.mode == "D":
        s.update(d=req["d"], kg=req.get("kg", 0.0))
    elif ex.mode == "E":
        s.update(d=req["d"], t=req["d"] / ((ex.vref or 2.5) * .9))
    else:
        s.update(t=req["t"])
    return s


def quest_progress(q, data, since, until):
    k, tot, days = q["kind"], 0.0, {}
    sts = q.get("since_ts")
    only_ex = q.get("src") == "ex"       # v2.1.1: zadania „XP z ćwiczeń” - samo XP za serie (jak w kalendarzu)
    for h in data["history"]:
        if not (since <= h["date"] <= until) or (sts and h.get("ts", "") < sts):
            continue
        ex = EX_BY_ID.get(h["ex"])
        if ex is None:
            continue
        a = h["xp"] if only_ex else h["xp"] + h.get("bonus", 0)
        days[h["date"]] = days.get(h["date"], 0.0) + a
        if k == "xp":
            tot += a
        elif k == "ex_sets" and ex.id == q["ex"]:
            tot += sum(set_count(ex, s, q["req"]) for s in h["sets"])
        elif k == "minutes" and ex.mode in ("C", "D", "E"):
            tot += sum((s.get("t", 0) or 0) / 60.0 for s in h["sets"] if (s.get("t", 0) or 0) >= 180)
    if k == "days":
        return sum(1 for v in days.values() if v >= q.get("min_day_xp", 0))
    return tot


def _avg_day_xp(hist, today):
    since = (today - timedelta(days=28)).isoformat()
    by = {}
    for h in hist:
        if h["date"] >= since:
            by[h["date"]] = by.get(h["date"], 0.0) + h["xp"] + h.get("bonus", 0)
    return sum(by.values()) / len(by) if by else 60.0 * XP_UNIT


# v2.1.1: samoocena sprawności (profil "fitness", 1-5) dla początkujących. Mnoży trudność zadań liczonych z wzorca
# (ćwiczenie jeszcze niewykonywane / brak historii XP) - a przez to i nagrodę. Wpływ słabnie z każdym treningiem i znika
# po FIT_FADE wpisach: wtedy wymagania wynikają już z Twoich wyników. 3 (lub brak oceny) = bez zmian.
FIT_LEVELS = {1: .45, 2: .65, 3: 1.0, 4: 1.15, 5: 1.3}
FIT_FADE = 15
FIT_TEXT = {1: "Nie ćwiczę wcale", 2: "Ćwiczę sporadycznie", 3: "Ćwiczę 1-2 razy w tygodniu", 4: "Ćwiczę regularnie",
            5: "Trenuję intensywnie"}


def fitness_level(data):
    try:
        return min(5, max(1, int(data["profile"].get("fitness") or 3)))
    except (TypeError, ValueError):
        return 3


def fitness_factor(data):
    n = sum(1 for h in data["history"] if h.get("ex") in EX_BY_ID)
    w = max(0.0, 1.0 - n / FIT_FADE)
    return 1.0 + (FIT_LEVELS[fitness_level(data)] - 1.0) * w


def _own_ref(data, ex):
    """Czy punkt odniesienia zadania to Twoje wyniki (rekord albo wykonane serie), a nie wzorzec."""
    return str(ex.id) in data["records"] or any(h["ex"] == ex.id for h in data["history"])


def gen_quests(data, kind, today, engine, salt="", since_ts=None):
    daily = kind == "daily"
    start = today if daily else today - timedelta(days=today.weekday())
    rnd = random.Random(f"{kind}-{start.isoformat()}-{data['profile'].get('name', '')}-{salt}")
    bw = float(data["profile"]["weight"])
    hist = [h for h in data["history"] if h["ex"] in EX_BY_ID]
    freq = Counter(h["ex"] for h in hist)
    frequent = sorted(i for i, c in freq.items() if c >= 2)        # ćwiczenia robione co najmniej 2 razy
    order = sorted(MAIN_GROUPS, key=lambda g: (group_level_key(data, g), rnd.random()))   # najsłabsze partie najpierw
    pcts = [.33, .4, .5] if daily else [.5, .6, .66]
    used = set()
    fit = fitness_factor(data)                                     # 1.0 = bez zmian (ocena 3 albo dość treningów)
    easy = fit < .8                                                # początkujący: też mniej serii w zadaniu

    def ex_quest(ex_id, n, pct, hidden):
        ex = EX_BY_ID[ex_id]
        p = pct if _own_ref(data, ex) else pct * fit
        req = make_req(ex, quest_ref(data, ex, engine), p, bw)
        if ex.mode in ("C", "D", "E"):
            n = 1 if daily else 2
        est = engine.evaluate(ex, [req_set(ex, req) for _ in range(n)], today, ideal=True)["base"]
        xp = max(8.0 * XP_UNIT, est * (.5 + p)) * (1.5 if hidden else 1.0)
        return dict(kind="ex_sets", ex=ex_id, req=req, target=n, text=req_text(ex, req, n), diff=1 if p <= .4 else 2 if p <= .55 else 3,
                    xp=int(round(xp / 5.0) * 5), neglect=hidden, claimed=None, since_ts=since_ts)

    def n_sets():
        if easy:
            return rnd.choice([2, 3, 3]) if daily else rnd.choice([3, 4, 5])
        return rnd.choice([3, 3, 4]) if daily else rnd.choice([5, 6, 8])

    def doable(i):      # ćwiczenie podstawowe, które wzorzec uznaje za wykonalne dla Ciebie (min. 5 powt. / 15 s)
        ex = EX_BY_ID[i]       # (v2.1.1: wzorzec wg samooceny sprawności - początkujący dostają łatwiejsze ćwiczenia)
        return engine.ref_time(ex) * fit >= 15 if ex.mode == "H" else ex.mode != "R" or engine.model_reps(ex) * fit >= 5

    def group_pool(g):
        """Ćwiczenia na partię g: najczęściej przez Ciebie wykonywane (siłowe / izometria, partia min. 30% pracy),
        a gdy takich brak - podstawowe, które wzorzec uznaje za wykonalne."""
        mine = sorted((i for i in freq if i not in used and EX_BY_ID[i].mode in ("R", "H")
                       and group_weight(EX_BY_ID[i], g) >= .3), key=lambda i: (-freq[i], i))
        if mine:
            return mine[:3]
        basic = [i for i in BASIC[g] if i not in used] or BASIC[g]
        return [i for i in basic if doable(i)] or [max(basic, key=lambda i: engine.model_reps(EX_BY_ID[i])
                                                       if EX_BY_ID[i].mode == "R" else 99)]

    if easy:      # początkujący: najpierw partie, na które masz wykonalne ćwiczenie (podstawowe albo już robione)
        ok = lambda g: any(doable(i) for i in BASIC[g]) or any(group_weight(EX_BY_ID[i], g) >= .3 for i in freq)   # noqa: E731
        order = [g for g in order if ok(g)] + [g for g in order if not ok(g)]
    items, gs_used = [], []
    for g in (order[0], order[1] if not daily else order[rnd.choice([1, 2])]):
        e = rnd.choice(group_pool(g))
        used.add(e)
        gs_used.append(g)
        items.append(ex_quest(e, n_sets(), rnd.choice(pcts), True))
    # trzecie zadanie - losowy rodzaj; gdy wypadnie ćwiczenie - kolejna najsłabsza partia
    cardio = [i for i in frequent if EX_BY_ID[i].mode in ("C", "D", "E")]
    kinds = ["ex", "xp"] + (["minutes"] if cardio else []) + ([] if daily else ["days"])
    c, diff = rnd.choice(kinds), rnd.choice([1, 2, 3])
    avg = _avg_day_xp(hist, today) * (1.0 if hist else fit)       # bez historii: wzorzec dnia wg samooceny
    if c == "ex":
        g = next(x for x in order if x not in gs_used)
        items.append(ex_quest(rnd.choice(group_pool(g)), n_sets(), rnd.choice(pcts), False))
    elif c == "xp":
        lo = int((30 if daily else 150) * XP_UNIT * (fit if not hist else 1.0))
        tgt = max(lo, int(round(avg * (1 if daily else 3.0) * (.5, .8, 1.1)[diff - 1] / 10.0) * 10))
        items.append(dict(kind="xp", text=f"Zdobądź co najmniej {tgt} XP z ćwiczeń {'dzisiaj' if daily else 'w tym tygodniu'}",
                          target=tgt, diff=diff, xp=int(round(tgt * (.18 + .04 * diff) / 5.0) * 5), neglect=False, claimed=None,
                          since_ts=since_ts, src="ex"))
    elif c == "minutes":
        tgt = (10, 20, 30)[diff - 1] if daily else (30, 60, 100)[diff - 1]
        items.append(dict(kind="minutes", text=f"Zrób łącznie co najmniej {tgt} minut cardio (liczą się sesje od 3 min)",
                          target=tgt, diff=diff, xp=int(round(.12 * avg * (tgt / 10.0) * (1 + .15 * (diff - 1)) / 5.0) * 5), neglect=False,
                          claimed=None, since_ts=since_ts))
    else:
        n = (2, 3, 4)[diff - 1]
        mx = max(REG_MIN_XP, int(round(avg * .4 / 5.0) * 5))
        items.append(dict(kind="days", text=f"Trenuj w co najmniej {n} różne dni w tym tygodniu (każdy dzień min. {mx} XP z ćwiczeń)",
                          target=n, min_day_xp=mx, diff=diff, xp=int(round(.15 * avg * n * (1 + .1 * (diff - 1)) / 5.0) * 5),
                          neglect=False, claimed=None, since_ts=since_ts, src="ex"))
    return items


def regen_quests_if_fresh(data, today, engine):
    """Po zmianie samooceny sprawności: zadania od nowa, ale tylko gdy profil nie ma jeszcze treningów (nic nie przepada)."""
    if any(h.get("ex") in EX_BY_ID for h in data["history"]) or any(
            q.get("claimed") for qs in (data.get("quests") or {}).values() if isinstance(qs, dict) for q in qs.get("items", [])):
        return False
    data["quests"] = {}
    ensure_quests(data, today, engine)
    return True


def ensure_quests(data, today, engine):
    qd = data.setdefault("quests", {})
    changed = False
    for kind in ("daily", "weekly"):
        start = today if kind == "daily" else today - timedelta(days=today.weekday())
        cur = qd.get(kind)
        if not cur or cur.get("start") != start.isoformat() or cur.get("v") != QUEST_V:
            qd[kind] = {"start": start.isoformat(), "v": QUEST_V, "items": gen_quests(data, kind, today, engine)}
            changed = True
    return changed


def quest_groups(q):
    return dict(EX_BY_ID[q["ex"]].gw) if q.get("ex") in EX_BY_ID else None


def award_quests(engine, data, today):
    ensure_quests(data, today, engine)
    lines, xp = [], 0
    for kind in ("daily", "weekly"):
        since, until = quest_period(kind, today)
        for n, q in enumerate(data["quests"][kind]["items"]):
            if q.get("claimed") or quest_progress(q, data, since, until) < q["target"]:
                continue
            q["claimed"] = today.isoformat()
            # definicja zadania przy nagrodzie: po cofnięciu treningu da się sprawdzić, czy warunek jest nadal spełniony
            tag = dict(period=kind, start=since, until=until, i=n,
                       q={k: copy.deepcopy(q[k]) for k in ("kind", "ex", "req", "target", "min_day_xp", "since_ts", "text", "src")
                          if k in q})
            engine.award_bonus(f"Zadanie: {q['text']}", q["xp"], today, quest_groups(q), extra={"quest": tag})
            xp += q["xp"]
            lines.append((f"✔ Zadanie wykonane: {q['text']}  +{q['xp']} XP", GREEN))
    return lines, xp


# v2.0: usunięto ukryte rozszerzenie "plik klucza" (fitrpg_klucz.py obok programu był wykonywany i dodawał
# przelosowanie zadań) - program rozdawany innym osobom nie wykonuje żadnego kodu z plików obok siebie.


def star_png(size, color, hollow=False, ss=4):
    """Gwiazdka jako PNG z kanałem alfa (base64, wygładzone krawędzie) - bez dodatkowych bibliotek.
    hollow=True: sam kontur (gwiazdka "nie w ulubionych")."""
    import base64
    import struct
    import zlib
    rgb = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    n = size * ss
    c, R = n / 2.0, n * .49

    def poly(scale):
        return [(c + (R if k % 2 == 0 else R * .45) * scale * math.sin(math.pi * k / 5),
                 c + n * .03 - (R if k % 2 == 0 else R * .45) * scale * math.cos(math.pi * k / 5)) for k in range(10)]

    def inside(pts, x, y):
        res, j = False, len(pts) - 1
        for i in range(len(pts)):
            (xi, yi), (xj, yj) = pts[i], pts[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                res = not res
            j = i
        return res
    outer, inner = poly(1.0), poly(.56)
    raw = bytearray()
    for py in range(size):
        raw.append(0)
        for px in range(size):
            cov = sum(1 for sy in range(ss) for sx in range(ss)
                      if inside(outer, px * ss + sx + .5, py * ss + sy + .5)
                      and not (hollow and inside(inner, px * ss + sx + .5, py * ss + sy + .5)))
            raw += bytes((*rgb, int(round(255 * cov / ss ** 2))))

    def chunk(t, data):
        return struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b"")
    return base64.b64encode(png)


