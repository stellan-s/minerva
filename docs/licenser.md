# Licenser och källangivelser

## Minervas egen kod

Minervas egen kod, checklista, skript och projektdokumentation omfattas av [MIT-licensen](../LICENSE). Behåll licenstexten och upphovsrättsnotisen vid återanvändning. Den gäller bara det egna projektmaterialet; nedladdade dokument, kartdata, uppslagsverk, bilder, program och annat tredjepartsmaterial omfattas av respektive rättighetshavares villkor.

## Nedladdat material

Källor och villkorssidor granskade 1 januari 2027. Tabellen är en översikt, inte en gemensam licens för biblioteket. Varje katalogpost i `config/p1.json` hänvisar till en licensnotis. Saknas bekräftad öppen licens står det uttryckligen `needs-review`; en nedladdningslänk innebär inte i sig fri rätt att publicera materialet vidare.

| Material | Villkor och vad som behöver följa med | Källa |
| --- | --- | --- |
| Wikipedia och Wiktionary i ZIM | Huvuddelen av texten är CC BY-SA 4.0, med undantag och separata villkor för media/importerat material. Bevara attribution, artikelhistorik, licensnotiser och medias egna källor. | [Wikimedias användarvillkor](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use) |
| Appropedia i ZIM | CC BY-SA 4.0 som huvudregel. Bevara författarkrediter och licensnotiser; särskilda delar kan ha andra villkor. | [Appropedias licenser](https://www.appropedia.org/Appropedia:Licensing) |
| OSM-utdrag från Geofabrik | ODbL 1.0. Ange © OpenStreetMap contributors och behåll licensinformationen; bearbetade databaser omfattas av licensens krav. | [Geofabriks villkor](https://www.geofabrik.de/data/download.html), [OSM copyright](https://www.openstreetmap.org/copyright) |
| Naturvårdsverkets leder och friluftsanordningar | Geodata publiceras med CC0. Ange gärna Naturvårdsverket som källa och behåll databeskrivning/metadata. Datans CC0-uppgift är inte ett generellt påstående om PDF-dokumentationens layout och illustrationer. | [Databeskrivning, avsnitt 1.2](https://geodata.naturvardsverket.se/nedladdning/friluftsliv/Leder_och_friluftsanordningar_beskrivning_av_oppna_data.pdf) |
| Lantmäteriets manuellt valda produkter | Produkter som uttryckligen är öppna data har CC0. Kontrollera den valda produktens villkor; utsträck inte det till alla tjänster och kartmaterial. | [Öppna data](https://www.lantmateriet.se/sv/geodata/vara-produkter/avgiftsfria-produkter/oppna-data/) |
| HLR-rådets handlingsplaner | A4-original kan hämtas. Policyn anger begränsningar för tryckning, spridning, försäljning och bearbetning. Bevara originalet; kontrollera tillstånd för planerad användning innan tryckning eller vidare spridning. | [Upphovsrättspolicy](https://www.hlr.nu/wp-content/uploads/2021/01/Upphovsratt-HLR-radet-201214.pdf), [material](https://www.hlr.nu/media/) |
| 1177 | Använd utskriftsfunktionen för det lokala urvalet. Webbplatsen anger särskilda villkor för text och bilder; bilder får inte återanvändas i andra sammanhang utan nödvändiga rättigheter. Lägg inte utskrifterna i det publika Git-repot. | [1177 om texter, bilder och utskrift](https://www.1177.se/Stockholm/om-1177/1177.se/om-1177.se/) |
| MCF-broschyrer, skyddsrumslagret och andra myndighets-/organisationsblad | Behåll originalens utgivare, titel, datum, illustrationer och rättighetsnotiser. Ingen generell öppen licens för dessa specifika filer har bekräftats i katalogen. Kontrollera villkoren hos varje utgivare före vidare spridning. | Respektive originalkälla finns per fil i `config/p1.json`; [broschyrkällor](beredskap.md) |
| Manualer, appar och installationsfiler | Respektive tillverkares eller programprojekts licens gäller. En appbutiksinstallation är inte automatiskt en fil som får kopieras till andra. | Respektive utgivare i checklistan |

Att spara original för hushållets offlinebruk och att distribuera ett färdigt bibliotek är skilda användningar. Innan en USB-kopia lämnas till andra eller material läggs på en publik server behöver villkoren för just de ingående filerna kontrolleras. Källor och kredittexter ersätter inte ett tillstånd där sådant behövs.

## Uppgifter som ska följa filerna

P1-hämtaren skapar en `.minerva.json` bredvid varje kontrollerad fil och ett lokalt `KALLOR-OCH-LICENSER.md`. Där finns källadress, titel, utgivare, språk, datum, storlek, lokal kontrollsumma och aktuell katalognotis om villkoren. För vissa källor finns dessutom utgivarens kontrollsumma. Filer som importeras från en befintlig lokal kopia märks som sådana.

Behåll också originalets inbyggda käll- och licensuppgifter. Fullständiga externa licenstexter hämtas inte automatiskt som egna filer av skriptet; behåll dem där de ingår i originalmaterialet och komplettera vid behov inför distribution. Den lokala Markdown-förteckningen går att läsa offline, medan dess externa länkar kräver internet.

Licensvalet MIT för Minerva ändrar inte någon av dessa tredjepartsvillkor.
