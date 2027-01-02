# Minerva: systemkort

Tom mall. Kopiera till `privat/systemkort.md` och fyll i efter installationen. `privat/` är undantaget från Git. Spara den ifyllda kopian på telefon, reservmedia och papper. Förvara lösenord och privata SSH-nycklar separat; ange här bara var behörig person hittar dem.

## Installation

| Uppgift | Verkligt värde |
| --- | --- |
| Senast uppdaterat av / datum | Ej ifyllt |
| Pi-modell och revision | Ej ifyllt |
| Nätaggregat, kabel och kylning | Ej ifyllt |
| OS-utgåva och arkitektur | Ej ifyllt |
| Värdnamn och SSH-användare | Ej ifyllt |
| Lokal IP-adress och nätmask | Ej ifyllt |
| Routermodell, lokal adress och var inloggning finns | Ej ifyllt |
| Adressreservation i routern / nätverksinställning | Ej ifyllt |
| Bibliotekets fullständiga lokala webbadress | Ej ifyllt |
| Kiwix fullständiga lokala webbadress | Ej ifyllt |

## Diskar och tjänster

| Del | Modell/UUID eller tjänstenamn | Montering/sökväg/port | Testdatum |
| --- | --- | --- | --- |
| Startmedium | Ej ifyllt | Ej ifyllt | Ej provat |
| Innehållsdisk | Ej ifyllt | Ej ifyllt | Ej provat |
| Backupdisk och förvaringsplats | Ej ifyllt | Ej ifyllt | Ej provat |
| Provstartat reservmedium för Pi 5 | Ej ifyllt | Ej ifyllt | Ej provat |
| Provstartat reservmedium för Pi 4 | Ej ifyllt | Ej ifyllt | Ej provat |
| Webbtjänst | Ej ifyllt | Ej ifyllt | Ej provat |
| Kiwix-tjänst | Ej ifyllt | Ej ifyllt | Ej provat |

## Underlag att spara privat

- Faktiska systemd-enheter och eventuella drop-ins (visas av `systemctl cat TJANST.service`).
- Webbserverns konfiguration, Kiwix startkommando och bibliotekssökväg.
- `/etc/fstab`, eventuell bootkonfiguration och relevanta nätverksinställningar. Nätverksfiler kan innehålla hemligheter.
- Paketversioner (`dpkg-query -W`), Kiwix-version, Minervas Git-commit och datum för biblioteksuppdatering.
- Var kända fungerande OS-avbilder, installationsprogram och offlinepaket med beroenden finns. En paketlista räcker inte för återinstallation utan nät.
- Exakta steg som faktiskt användes för att återställa på reservmediet, inklusive monteringar och behörigheter.

## Återställningsprov

| Datum | Hårdvara och medier | Prov utan internet och originaldisk | Resultat / kvarstående fel |
| --- | --- | --- | --- |
| Ej provat | Ej ifyllt | Kallstart, PDF och ZIM med bild från telefon | Ej ifyllt |

## Driftlogg

Anteckna symptom, loggutdrag, en ändring i taget och resultat. Spara aldrig hemligheter i publika felrapporter.
