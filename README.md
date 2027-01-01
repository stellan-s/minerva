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

## Projektstatus

Checklistan finns idag. Serverinstallationen, den gemensamma sökningen och kartvisningen är planerade. Projektet har inga beroenden till VIKING eller Project N.O.M.A.D.

- [Kris- och krigsbroschyrer: källor och lokala kopior](docs/beredskap.md)
- [Arkitektur och milstolpar](docs/plan.md)
- [Offlineprov och återställning](docs/offlineprov.md)
- [Källor till handlingsplaner](https://www.hlr.nu/media/)

För att kontrollera checklistan, kör `python3 tests/check.py` från projektroten. Testet kräver enbart Python 3 och arbetar lokalt.

## Integritet

Håll personuppgifter, vårdplaner, privata kartpunkter och säkerhetskopior utanför Git. Lägg hela innehållsbiblioteket på separat lagring. Källornas egna villkor gäller för hämtning och vidare spridning. Kontrollera alltid vilka filer som är på väg in i en commit.
