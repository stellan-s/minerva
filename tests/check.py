"""Kontrollera checklistans struktur utan nätverk."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse


class Checklist(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
        self.labels = []
        self.tasks = 0

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if 'id' in values:
            self.ids.append(values['id'])
        if tag == 'a':
            self.links.append(values['href'])
        if tag == 'label':
            self.labels.append(values['for'])
        if tag == 'input' and values.get('class') == 'task':
            self.tasks += 1
        if tag in ('script', 'img', 'iframe', 'link'):
            assert not (values.get('src') or values.get('href')), 'Extern resurs'


root = Path(__file__).resolve().parents[1]
page = Checklist()
page.feed((root / 'index.html').read_text(encoding='utf-8'))
assert page.tasks == 95
assert len(page.ids) == len(set(page.ids))
assert set(page.labels).issubset(page.ids)
for link in page.links:
    if link.startswith('#'):
        assert link[1:] in page.ids, f'Saknat ankare: {link}'
    elif not link.startswith('https://'):
        parts = urlparse(link)
        path = (root / parts.path).resolve()
        assert not parts.scheme and not parts.netloc, f'Oväntad länk: {link}'
        assert path.is_relative_to(root) and path.is_file(), f'Saknad lokal fil: {link}'
assert len({x for x in page.links if urlparse(x).netloc == 'www.1177.se'}) == 52
assert any('wikipedia_en_all_maxi_' in x for x in page.links)
print('OK · 95 uppgifter och 50 artiklar samt två regionala vårdsidor')
