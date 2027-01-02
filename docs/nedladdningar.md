# Hämta prioriterat innehåll

Kör från projektroten. Python 3.9 eller senare räcker; inga extra Python-paket behövs. Skriptet laddar inte ner något utan `--download`.

```bash
python3 scripts/hamta_p1.py
```

Katalogen `config/p1.json` innehåller 22 originalfiler: tre ZIM-arkiv, tio vård-PDF:er, tre hushållsbroschyrer och sex kart-/dokumentationsfiler. Lätt svenska och engelska är tillval. Den separata företagsbroschyren är P2 och hämtas fortsatt med broschyrskriptet. Ingen P2- eller P3-källa följer med P1-hämtaren.

## Börja med små filer

```bash
python3 scripts/hamta_p1.py --download
```

Detta hämtar grundurvalets filer under 1 GB styck till `data/`. Det omfattar även svenska Wiktionary och Appropedia. Filer på minst 1 GB och valfria språkversioner visas som undantagna, inte som klara. Kör gärna vård och mindre kartlager först:

```bash
python3 scripts/hamta_p1.py --download --group vard --group kartor
```

Lägg till `--include-optional` för lätt svenska och engelska. Ange `--id r9` för en enda fil. Alla ID:n syns i standardkörningens plan.

## Stora filer på extern disk

Wikipedia ensam är budgeterad till omkring 130 GB. Kontrollera monterad volym och byt exempelsökvägen nedan till en riktig målplats med tillräckligt utrymme. Använd samma målplats vid varje fortsatt körning.

```bash
python3 scripts/hamta_p1.py --download --include-large --dest /Volumes/MINERVA/minerva-data
```

Skriptet kräver minst 2 GiB ledig marginal utöver det som återstår att hämta. Det går också att välja en enda stor källa:

```bash
python3 scripts/hamta_p1.py --download --include-large --group kunskap --dest /Volumes/MINERVA/minerva-data
```

Stora arkiv är versionsbundna till checklistans utgåvor. Om en länk ger 404: välj rätt motsvarande utgåva i Kiwix katalog och ändra både URL, filnamn och eventuell kontrollsummeadress i `config/p1.json`. Skriptet byter inte automatiskt till ett annat språk, ett mindre arkiv eller en annan utgåva.

## Avbrott och kontroll

Kör samma kommando igen efter ett avbrott. Data sparas strömmande som `.part`, tillsammans med en återupptagningspost. Om servern erbjuder stark ETag eller Last-Modified används Range och If-Range. Saknas en validator börjar hämtningen om. Om servern ignorerar Range skrivs delhämtningen om i stället för att två filer fogas ihop. En färdig gammal fil byts först när den nya har passerat kontrollen.

HTTP-/nätfel får upp till tre försök. Felaktiga intervall, brist på diskutrymme, HTML-felsidor och kontrollsummefel ger tydligt fel och en misslyckad körning. Vid en skadad `.part` kan den namngivna delhämtningen och dess `.part.json` tas bort manuellt för att börja om. En okänd eller ändrad fil markeras inte som verifierad bara för att filnamnet finns.

Efter varje lyckad hämtning sparas en `.minerva.json` bredvid filen med källa, slutlig hämtningsadress, språk, storlek, datum, lokal SHA-256 och licensnotis. För Kiwix krävs dessutom en matchande SHA-256 från utgivaren innan filen blir färdig. För andra filer dokumenterar den lokala kontrollsumman framtida förändringar; den är inte en oberoende kontrollsumma från utgivaren.

PDF-header och slutmarkör, ZIP-innehåll/CRC, GeoJSON-struktur, ZIM-header och grundläggande OSM PBF-header kontrolleras. Detta ersätter inte rendering av PDF, öppning i Kiwix eller kartprov. ZIP-filer extraheras inte automatiskt. GeoJSON-lagren konverteras inte; koordinatsystem och kartprogram behöver fortfarande kontrolleras.

En redan hämtad fil med matchande metadata hoppas över. Befintliga broschyrer från det tidigare skriptet får en lokal format-/hashkontroll och registreras som befintliga lokala filer, inte som en ny verifierad nätöverföring.

```bash
python3 scripts/hamta_p1.py --verify
```

`--verify` använder inte nätet. Det kontrollerar format och registrerade lokala kontrollsummor för det valda urvalet. Saknade filer ger fel. Använd samma `--dest`, `--group` och storleks-/tillvalsflaggor som vid hämtningen. Det kan ta lång tid att läsa om 130 GB. För att hämta en uppdaterad fil på en oförändrad URL, exempelvis OSM-utdraget:

```bash
python3 scripts/hamta_p1.py --download --include-large --id r77 --refresh
```

## Lokalt register och återstående arbete

```bash
python3 scripts/hamta_p1.py --export-index
```

Detta skapar `data/index.html` och `data/KALLOR-OCH-LICENSER.md` utan nätanrop. De skapas också efter en hämtning. Öppna den lokala HTML-filen för att se filer, källor, villkor och återstående manuellt arbete. Indexet är inte en webbserver och installerar inte Kiwix eller kartvisning.

Alla övriga P1-punkter finns i arbetslistan, inklusive:

- 50 utvalda 1177-artiklar med källänkar och stabila filnamn `vard/1177/r24.pdf` till `r73.pdf`. De kan automatiseras med den separata [1177-hämtaren](1177.md), som använder Chrome och kontrollerar text, bilder och PDF-rendering. Vid fel används originalwebbplatsens utskriftsfunktion och manuell granskning. Inga råa HTML-sidor eller automatiskt genererade medicinska sammanfattningar räknas som färdiga artiklar.
- Appar på telefonerna, Kiwix-läsare, systeminstallation och serverinställningar.
- Lantmäteriets beställningar, manuella närkartor, SL-kartor och lokala kontaktkort.
- Rätt manualer för den egna utrustningen, bipacksedlar och familjens egna dokument.

Manuella uppgifter markeras inte automatiskt klara. Spara inte personuppgifter i det delade registret eller under `data/`; använd det separata privata arkivet enligt projektplanen.

Katalogen är ett urval av källfiler, inte ett bevis på att hela Minerva fungerar offline. Följ [offlineprovet](offlineprov.md) och [licensinformationen](licenser.md) före spridning av en kopia. `data/` och dess metadata hålls utanför Git.

## Tester utan nätverk

```bash
python3 tests/check.py
python3 -m unittest discover -s tests -p 'test_*.py' -v
```
