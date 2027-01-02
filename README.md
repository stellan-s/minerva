# MINERVA

Ett eget svenskt offlinebibliotek för Raspberry Pi. Målet är att kunna hitta en handlingsplan, läsa en artikel eller öppna en karta även när internet ligger nere.

## Börja här

Öppna [index.html](index.html) i en webbläsare efter att du hämtat repot. Den fristående checklistan har 95 uppgifter, 50 länkar till 1177, en inköpskalkyl och möjlighet att spara en kopia med dina kryss. Priserna är exempel från 1 januari 2027.

Listan fungerar offline. Hämta och prova källmaterialet medan du har internet. Externa webbplatser, program och stora arkiv ingår inte i repot.

## Vad ingår i första versionen?

| Område | Prioriterat innehåll | Planerad plats |
| --- | --- | ---: |
| Kunskap | Engelska Wikipedia med bilder, svenska Wiktionary, Appropedia och egna manualer | 132 GB |
| Sjukvård | Svenska handlingsplaner, myndighetsblad och ett urval från 1177 | 0,5 GB |
| Kartor | Sverige, närkartor, leder och beredskapsinformation | 50 GB |
| Beredskap och hushållsblad | Kris- och krigsbroschyrer (P1), samt föreslagna blad om vatten, mat, hygien, värme och kommunikation | 0,1 GB |

Använd 500 GB som riktvärde för lagringen på huvudservern. En ny utgåva av engelska Wikipedia kan behöva ungefär 130 GB till medan den gamla finns kvar. En separat kopia av utvalt innehåll kan rymmas på 256 GB. Mät särskilt kartorna innan du fyller disken.

## Kris- och krigsbroschyrer

Checklistan har en egen P1-del för **Om krisen eller kriget kommer** på svenska, lätt svenska och engelska. Svenska är grundvalet; övriga versioner väljs efter behov. PDF-filerna är inte medföljande offlineinnehåll. Hämta myndighetens original enligt [källförteckningen](docs/beredskap.md) och spara under `data/beredskap/`. Prova dem på telefon och reserv-USB innan du bockar av.

Hämta de fyra listade broschyrerna från projektroten med `python3 scripts/hamta_broschyrer.py`. Skriptet kräver Python 3 och internet. Det sparar PDF-filer och en källogg under `data/beredskap/`.

På macOS använder skriptet `/etc/ssl/cert.pem` om Pythons standardlager saknar CA-certifikat. Certifikat och värdnamn verifieras fortfarande. Egna inställningar i `SSL_CERT_FILE` och `SSL_CERT_DIR` behålls.

Nedladdat innehåll hålls lokalt. `.gitignore` undantar både katalogen `data/` och alla PDF-filer (`*.pdf`), så broschyrerna följer inte med vid commit, push eller kloning av repot. Hämta dem separat på varje installation, eller kopiera dem från innehållsdisken eller en säkerhetskopia. Git versionshanterar checklistan, källförteckningen och skripten.

## Resten av P1-innehållet

Kör `python3 scripts/hamta_p1.py` för en plan utan nedladdning. Lägg till `--download` för originalfiler under 1 GB styck. Större filer kräver `--include-large`; välj gärna extern disk med `--dest /sokvag/till/innehall`. Wikipedia är budgeterad till omkring 130 GB. Skriptet kontrollerar ledigt utrymme och lämnar minst 2 GiB marginal.

Hämtaren använder `config/p1.json`: 22 originalfiler med käll- och licensuppgifter samt 70 kompletterande uppgifter, inklusive alla 50 utvalda 1177-utskrifter. Avbrott kan återupptas när servern stöder det. Befintliga färdiga filer bevaras tills en ersättare har kontrollerats. Kiwix-arkiven kontrolleras mot utgivarens SHA-256; övriga filer får formatkontroll och lokal SHA-256.

`--export-index` skapar en lokal filkatalog, en manuell arbetslista och `KALLOR-OCH-LICENSER.md` under målmappen, utan nätanrop. `--verify` kontrollerar det valda lokala urvalet. Saknade filer, ändrade filer och misslyckade hämtningar redovisas som sådana; ingenting bockas automatiskt av i checklistan. Appar, kartbeställningar, telefonkopior och egna dokument kräver egna steg.

Se [alla kommandon och begränsningar](docs/nedladdningar.md).

## Automatiska 1177-utskrifter

`scripts/hamta_1177.py` kan skriva ut de 50 valda artiklarna med text och bilder genom en separat Chrome-session. Det kräver Playwright och Popplers PDF-verktyg. Börja med [installationen och provet med tre artiklar](docs/1177.md). Därefter körs `.venv/bin/python scripts/hamta_1177.py --download` för hela urvalet.

Utskrifterna sparas i `data/vard/1177/`. Text, bildladdning och PDF-innehåll kontrolleras, alla sidor renderas och en förhandsvisning samt rapport sparas. Färdiga artiklar hoppas över nästa gång bara om PDF, söktext och kontrollunderlag finns kvar med matchande SHA-256. Misslyckade utskrifter räknas inte som klara. Visuell granskning och prov på telefon återstår även efter en tekniskt lyckad körning. Filmer ingår inte. Alla 50 har klarat en teknisk livekontroll. Efter att telefonprovet visat oskarpa bilder har skriptet ändrats för att välja originalbilder och ta bort lazy loading-filter. Bildartiklarna har skrivits om med originalbilder; användaren har bekräftat att även den sista felande artikeln, Brännskador, nu fungerar. Se teststatus i guiden. Vid framtida omkörning används `--download --refresh-images`.

## Tekniska manualer och felsökning

[Felsökningsguiden](docs/teknik.html) är en fristående HTML-fil för telefon och utskrift. Den täcker startfel, ström, SSD, nätverk, tjänster, filkontroll och återställning samt prioriterar originalmanualer att spara offline. Kopiera den till telefon och reservmedia så att den går att läsa när Pi:n är nere. Externa originalmanualer är ännu inte hämtade.

Fyll i [systemkortet](docs/systemkort-mall.md) privat under installationen med verkliga adresser, portar, tjänster och diskarnas UUID. Ett startklart reservmedium och en oberoende innehållskopia ska provas utan internet. Serverinstallationen och återställningsprovet återstår.

## Licens

Minervas egen kod och projektdokumentation har [MIT-licens](LICENSE). Nedladdat material behåller sina egna villkor; MIT gäller inte bibliotekets tredjepartsinnehåll. Se [licenser och källangivelser](docs/licenser.md). Bland annat har Wikipedia/Appropedia, OSM, myndighetsblad, HLR-rådet och 1177 olika krav.

## Projektstatus

Checklistan finns idag. Serverinstallationen, den gemensamma sökningen och kartvisningen är planerade. Projektet har inga beroenden till VIKING eller Project N.O.M.A.D.

- [Kris- och krigsbroschyrer: källor och lokala kopior](docs/beredskap.md)
- [Arkitektur och milstolpar](docs/plan.md)
- [Offlineprov och återställning](docs/offlineprov.md)
- [Källor till handlingsplaner](https://www.hlr.nu/media/)

För att kontrollera checklistan, kör `python3 tests/check.py` från projektroten. Testet kräver enbart Python 3 och arbetar lokalt.

Testa även hämtaren utan nätverk med `python3 -m unittest discover -s tests -p 'test_*.py' -v`.

## Integritet

Håll personuppgifter, vårdplaner, privata kartpunkter och säkerhetskopior utanför Git. Lägg hela innehållsbiblioteket på separat lagring. Källornas egna villkor gäller för hämtning och vidare spridning. Kontrollera alltid vilka filer som är på väg in i en commit.
