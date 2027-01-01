# Kris- och krigsbroschyrer

Minervas första version ska innehålla myndighetens originalbroschyrer som lokala PDF-filer. Svenska huvudversionen är P1. Välj lätt svenska och engelska efter hushållets behov. Äldre utgåvor är inte det primära materialet för aktuella råd.

## Källor

Källsidor kontrollerade 1 januari 2027. Utgivare: Myndigheten för civilt försvar (MCF, tidigare MSB). Datumet anger källkontroll, inte en genomförd nedladdning eller ett godkänt offlineprov.

| Prioritet | Titel och språk | Utgåva | Officiell källa | Föreslagen lokal fil |
| --- | --- | --- | --- | --- |
| P1 | Om krisen eller kriget kommer, svenska | MCF0212, november 2026, 32 sidor | [Publikationssida](https://www.mcf.se/sv/publikationer/om-krisen-eller-kriget-kommer/) · [PDF](https://rib.msb.se/filer/pdf/31582.pdf) | `data/beredskap/om-krisen-eller-kriget-kommer-sv.pdf` |
| P1 efter behov | Om krisen eller kriget kommer, lätt svenska | MCF0181, 2026, 32 sidor | [Publikationssida med nedladdning](https://www.mcf.se/sv/publikationer/om-krisen-eller-kriget-kommer-pa-latt-svenska/) | `data/beredskap/om-krisen-eller-kriget-kommer-latt-sv.pdf` |
| P1 efter behov | In case of crisis or war, engelska | Notera publikationsnummer och datum från den hämtade filen | [Publikationssida med nedladdning](https://www.mcf.se/sv/publikationer/om-krisen-eller-kriget-kommer-pa-engelska/) | `data/beredskap/in-case-of-crisis-or-war-en.pdf` |
| P2 | Beredskap för företag – Om krisen eller kriget kommer, svenska | MCF0001, 2026, 30 sidor | [Publikationssida med nedladdning](https://www.mcf.se/sv/publikationer/beredskap-for-foretag--om-krisen-eller-kriget-kommer/) | `data/beredskap/beredskap-for-foretag-sv.pdf` |

[Fler språk och tillgängliga format](https://www.mcf.se/sv/rad-till-privatpersoner/broschyren-om-krisen-eller-kriget-kommer/ladda-ner-broschyren-om-krisen-eller-kriget-kommer/). Spara bara de versioner hushållet behöver.

## Spara och prova

1. Skapa `data/beredskap/` i projektmappen, eller motsvarande på innehållsdisken. Hämta original-PDF från respektive officiell källa. Källänkarna i checklistan kräver internet.
2. Kontrollera titel, språk, publikationsnummer och datum inne i filen. Skriv upp ursprunglig PDF-adress, hämtningsdatum och filstorlek i en lokal `data/beredskap/kallor.txt`.
3. Öppna alla sidor och kontrollera att text och illustrationer finns. En webbsidesgenväg eller en inloggnings-/felsida räknas inte som hämtat material.
4. Kopiera PDF-filerna till varje telefon och reserv-USB. Stäng av wifi och mobildata och öppna filerna i en lokal PDF-läsare. Prova sökning och bokmärken. Skriv ut svenska huvudversionen.
5. Följ projektets halvårskontroll. Hämta nya versioner separat och byt först när de går att läsa offline. Uppdatera därefter telefoner, papper och reservkopia.

PDF-filer och `data/` är redan undantagna från Git. Originalen hämtas separat med `python3 scripts/hamta_broschyrer.py` och följer inte med vid kloning. Vid den lokala kontrollen 1 januari 2027 fanns alla fyra filer: rätt titlar och språk, 32 PDF-sidor vardera och totalt cirka 20,3 MB. Samtliga 128 sidor gick att rendera utan fel, texten gick att extrahera och visuella stickprov var läsbara. Kopior på telefon och reserv-USB återstår att prova. Broschyrerna räknas en gång inom de 100 MB som budgeterats för beredskap och hushållsblad. Företagsbroschyren är ett valfritt tillägg utanför grundurvalet.

## Bokmärken i svenska MCF0212

| Ämne | Tryckta sidor |
| --- | --- |
| Varningssystem | 10–11 |
| Skydda dig mot luftangrepp | 12–14 |
| Hemberedskap | 15–18 |
| Utrymning | 19 |
| Skyddsrum | 20–21 |
| Stoppa en blödning | 25 |

Sidnumren är kontrollerade mot innehållsförteckningen i svenska MCF0212. Använd inte samma sidnummer i andra språkversioner utan kontroll. Låt vårddelens hänvisning använda samma svenska originalfil.
