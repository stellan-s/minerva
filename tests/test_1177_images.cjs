// Prova bildvalet utan nätverk eller webbläsarstart. PDF-rendering provas i Python.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const code = fs.readFileSync(path.join(__dirname, '../scripts/print_1177.js'), 'utf8');
const ORIGINAL = 'https://www.1177.se/globalassets/example/photo.jpg?saved=2027-01-02';

function fixture({src = ORIGINAL, current = ORIGINAL + '&preset=preset_400',
  fallback = ORIGINAL, anchor = null, decodeError = false, excluded = false} = {}) {
  const attributes = new Map([['src', src], ['srcset', 'small.jpg 400w'], ['sizes', '315px'],
    ['data-src', current], ['data-srcset', 'small.jpg 400w']]);
  const styles = new Map();
  const holderStyles = new Map();
  let decoded = false;
  const sourceAttributes = new Map([['srcset', 'small.webp 400w'], ['data-srcset', 'small.webp 400w']]);
  const source = {removeAttribute: name => sourceAttributes.delete(name)};
  const root = {dataset: {}, parentElement: null,
    querySelector: name => name === 'h1' ? {innerText: 'Test article'} : root,
    querySelectorAll: name => name === 'img' ? [img] : []};
  const holder = {parentElement: root, style: {setProperty: (k,v) => holderStyles.set(k,v)},
    querySelector: () => fallback ? {textContent: fallback} : null};
  const img = {dataset: {}, parentElement: holder, complete: true, naturalWidth: 315, naturalHeight: 210,
    style: {setProperty: (k,v) => styles.set(k,v)},
    getAttribute: name => attributes.get(name) || null,
    removeAttribute: name => attributes.delete(name),
    get src() { return new URL(attributes.get('src'), 'https://www.1177.se/').href; },
    set src(value) { attributes.set('src', value); },
    get currentSrc() { return attributes.has('srcset') ? current : this.src; },
    closest(selector) {
      if (selector === '.c-image') return holder;
      if (selector === 'picture') return {querySelectorAll: () => [source]};
      if (selector === 'a[href]') return anchor ? {getAttribute: () => anchor} : null;
      return excluded ? {} : null;
    },
    async decode() {
      decoded = true;
      if (decodeError) throw new Error('original failed to load');
      this.naturalWidth = 2400;
      this.naturalHeight = 1600;
    },
  };
  const helper = vm.runInNewContext('(' + code + '\n)', {URL, setTimeout, clearTimeout,
    document: {baseURI: 'https://www.1177.se/', querySelector: () => root, querySelectorAll: () => []},
    getComputedStyle: () => ({display: 'block', visibility: 'visible'}),
    DOMParser: class { parseFromString(text) {
      return {querySelector: () => ({getAttribute: () => text})};
    }},
  });
  return {run: () => helper({operation: 'original-images'}), img, attributes, styles,
    holderStyles, sourceAttributes, decoded: () => decoded};
}

test('väljer sidans original och tar bort responsiva miniatyrer och oskärpefilter', async () => {
  const f = fixture({src: ORIGINAL + '&preset=low-res'});
  const result = await f.run();
  assert.equal(f.img.src, ORIGINAL);
  assert.equal(f.img.currentSrc, ORIGINAL);
  assert.equal(result[0].width, 2400);
  assert.equal(result[0].previous.width, 315);
  for (const attr of ['srcset', 'sizes', 'data-src', 'data-srcset']) assert.equal(f.attributes.has(attr), false);
  assert.equal(f.sourceAttributes.size, 0);
  assert.equal(f.styles.get('filter'), 'none');
  assert.equal(f.styles.get('transition'), 'none');
  assert.equal(f.holderStyles.get('filter'), 'none');
});

test('använder src när den är originalet men webbläsaren valt en liten srcset-bild', async () => {
  const f = fixture({fallback: null});
  await f.run();
  assert.equal(f.img.currentSrc, ORIGINAL);
  assert.equal(f.decoded(), true);
});

test('byter aldrig till en länk som pekar på en annan bild', async () => {
  const f = fixture({fallback: 'https://www.1177.se/globalassets/example/wrong.jpg',
    anchor: 'https://elsewhere.test/photo.jpg'});
  await f.run();
  assert.equal(f.img.src, ORIGINAL);
});

test('en ensam lågupplöst förhandsbild får inte godkännas som original', async () => {
  const low = ORIGINAL + '&preset=low-res';
  const f = fixture({src: low, current: low, fallback: null});
  await assert.rejects(f.run(), /Originaladress saknas/);
  assert.equal(f.decoded(), false);
  assert.equal(f.styles.has('filter'), false);
});

test('laddningsfel lämnas som fel och döljs inte genom att bara ta bort filtret', async () => {
  const f = fixture({decodeError: true});
  await assert.rejects(f.run(), /original failed to load/);
  assert.equal(f.styles.has('filter'), false);
});

test('SVG väljs som SVG och konverteras inte till en rasterbild', async () => {
  const svg = ORIGINAL.replace('photo.jpg', 'diagram.svg');
  const f = fixture({src: svg, current: svg + '&preset=preset_400', fallback: svg});
  const result = await f.run();
  assert.equal(result[0].original_url, svg);
  assert.equal(f.img.src, svg);
});

test('bilder i undantagna sidverktyg hämtas inte', async () => {
  const f = fixture({excluded: true});
  const result = await f.run();
  assert.equal(result.length, 0);
  assert.equal(f.decoded(), false);
});
