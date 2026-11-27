# Svenska Dhamma-Ord

Ett svenskt ordförråd för Dhamma som en grupp munkar tar fram tillsammans.

**Läs sidan:** https://svenska-dhamma-ord.github.io/web-preview-1/

Det här är version 0.2, ett utkast. Sidan samlar förslagen från arbetsdokumentet i Google Docs på ett ställe, ordnade så att det är lätt att läsa, söka och jämföra:

- Varje ord har sina betydelser (ur Digital Pāḷi Dictionary) och under varje betydelse gruppens förslag: förstahandsval, andrahandsval och idéer.
- Där gruppen inte har något förslag står en översättning av DPD:s betydelse som utkast (de är inte särskilt märkta).
- Orden går att sortera alfabetiskt, efter kategori och avsnitt, efter nivå och efter pāli-ord, och att söka i.
- Kommentarerna ur dokumentet som sparats finns kvar där de hörde hemma.
- Längst ned på varje ord- och kategorisida finns en ruta för diskussion (ny i 0.2).

## Så deltar du

Längst ned på varje ordsida finns rutan **Diskussion**. Du loggar in med ditt GitHub-konto och kan läsa vad andra har skrivit om ordet, starta samtalet och svara. Diskussionerna är för dem som har blivit inbjudna, och ingen behöver svara: ett samtal får ligga hur länge som helst. Sidan ändrar inga ord eller förslag, utan är till för att prata om dem.

## Det här är inte med än

Del II i arbetsdokumentet, vokabulärens övriga språk, uttal, språkdata och DPD:s flikar med grammatik och exempel. De tas med i senare versioner, när gruppen har godkänt det.

## För den som vill bygga sidan själv

Sidan är vanliga HTML-filer i mappen `webb/`. Den byggs ur textfilerna i `data/` med Python 3 och PyYAML:

```sh
pip install pyyaml
python3 verktyg/validera.py      # kontrollerar datan
python3 -m unittest discover -s verktyg
python3 verktyg/bygg.py          # bygger webb/
python3 -m http.server -d webb   # öppna sedan http://localhost:8000
```

Ett ord är en fil i `data/ord/`, en kategori en fil i `data/kategorier/`. Använd inte filerna för att ändra ord utan att gruppen har sagt ja: allt är utkast.

## Källor

Digital Pāḷi Dictionary (DPD, version dpd.db v0.4.20261026, CC BY-NC-SA 4.0), SuttaCentral och gruppens arbetsdokument. Se sidan [Om](https://svenska-dhamma-ord.github.io/web-preview-1/om.html). Någon licens för SDO:s egen text är inte vald än.
