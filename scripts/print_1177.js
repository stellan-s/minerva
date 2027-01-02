// DOM-hjälp för de offentliga artiklarna. Inga medicinska texter skrivs om.
({operation, source, timestamp}) => {
  const main = document.querySelector('main, [role="main"]');
  const article = [...document.querySelectorAll('article')].find(x => x.querySelector('h1'));
  // 1177 har även delning, sidnavigation och relaterade artiklar i <main>.
  // Avgränsa originalartikeln innan skärm- och printläget jämförs.
  const root = main?.querySelector('.article-main-content__inner') || article || main;
  if (!root || !root.querySelector('h1')) throw new Error('Ingen artikel med huvudrubrik hittades');
  root.dataset.minervaArticle = 'true';
  const shown = el => {
    for (let p = el; p; p = p.parentElement) {
      const style = getComputedStyle(p);
      if (style.display === 'none' || ['hidden', 'collapse'].includes(style.visibility)) return false;
    }
    return true;
  };
  const included = el => !el.closest('.c-share, .anchor-nav, .c-articleheader__language-toggles, [data-minerva-source], '
    + 'script, style, noscript, template');
  const contentShown = el => included(el) && shown(el);
  const textOf = el => {
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const parts = [];
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (contentShown(node.parentElement) && node.textContent.trim()) {
        parts.push(node.textContent.trim());
      }
    }
    return parts.join(' ');
  };
  const images = () => [...root.querySelectorAll('img')].filter(img => contentShown(img)
    && !(img.getAttribute('width') === '1' && img.getAttribute('height') === '1'));
  const imageGeometry = img => {
    const rect = img.getBoundingClientRect();
    let left = rect.left, right = rect.right, top = rect.top, bottom = rect.bottom;
    for (let parent = img.parentElement; parent && root.contains(parent); parent = parent.parentElement) {
      const style = getComputedStyle(parent);
      const bounds = parent.getBoundingClientRect();
      if (['hidden', 'clip', 'scroll', 'auto'].includes(style.overflowX)) {
        left = Math.max(left, bounds.left); right = Math.min(right, bounds.right);
      }
      if (['hidden', 'clip', 'scroll', 'auto'].includes(style.overflowY)) {
        top = Math.max(top, bounds.top); bottom = Math.min(bottom, bounds.bottom);
      }
    }
    return {visible_width: Math.max(0, right - left), visible_height: Math.max(0, bottom - top)};
  };
  if (operation === 'expand') {
    let clicked = 0;
    for (const details of root.querySelectorAll('details')) {
      if (included(details)) details.open = true;
    }
    for (const button of root.querySelectorAll('button[aria-expanded="false"][aria-controls]')) {
      const panel = document.getElementById(button.getAttribute('aria-controls'));
      if (included(button) && panel && root.contains(panel)) { button.click(); clicked++; }
    }
    return {clicked};
  }
  if (operation === 'prepare') {
    for (const img of root.querySelectorAll('img')) {
      if (!included(img)) continue;
      img.loading = 'eager';
      const src = img.getAttribute('data-src');
      const srcset = img.getAttribute('data-srcset');
      if (src) img.setAttribute('src', src);
      if (srcset) img.setAttribute('srcset', srcset);
    }
    return {height: document.documentElement.scrollHeight};
  }
  if (operation === 'original-images') {
    // Gör detta efter scrollningen, när 1177:s lazy loading har fått arbeta.
    // Behåll bildens fil och välj originaladressen från sidans egen HTML.
    // Ett laddat lågupplöst förhandsfoto är inte en färdig artikelbild.
    return Promise.all(images().map(async img => {
      const current = new URL(img.currentSrc || img.src, document.baseURI);
      const holder = img.closest('.c-image');
      const noscript = holder?.querySelector('noscript');
      const fallback = noscript ? new DOMParser().parseFromString(
        noscript.textContent, 'text/html').querySelector('img')?.getAttribute('src') : null;
      const candidates = [fallback, img.closest('a[href]')?.getAttribute('href'),
        img.getAttribute('data-src'), img.getAttribute('src')].filter(Boolean);
      const original = candidates.map(src => new URL(src, document.baseURI)).find(url =>
        (url.protocol === 'https:' || url.protocol === 'data:')
        && url.origin === current.origin && url.pathname === current.pathname
        && !url.searchParams.has('preset'));
      if (!original) throw new Error('Originaladress saknas för artikelbild: ' + current.href);
      const previous = {url: current.href, width: img.naturalWidth, height: img.naturalHeight};
      for (const source of img.closest('picture')?.querySelectorAll('source') || []) {
        source.removeAttribute('srcset');
        source.removeAttribute('data-srcset');
      }
      for (const attribute of ['srcset', 'sizes', 'data-src', 'data-srcset']) {
        img.removeAttribute(attribute);
      }
      img.loading = 'eager';
      img.dataset.minervaOriginalSource = original.href;
      img.src = original.href;
      let timer;
      try {
        await Promise.race([img.decode(), new Promise((_, reject) => {
          timer = setTimeout(() => reject(new Error('Tidsgräns för originalbild: ' + original.href)), 15000);
        })]);
      } finally {
        clearTimeout(timer);
      }
      if (!img.complete || !img.naturalWidth || !img.naturalHeight) {
        throw new Error('Originalbild kunde inte laddas: ' + original.href);
      }
      // Även blur(0px) kan rasterisera SVG i Chrome. Ta bort filtret helt,
      // tillsammans med övergången från webbplatsens oskarpa förhandsbild.
      for (const element of [img, holder].filter(Boolean)) {
        element.style.setProperty('transition', 'none', 'important');
        element.style.setProperty('animation', 'none', 'important');
        element.style.setProperty('filter', 'none', 'important');
      }
      return {original_url: original.href, width: img.naturalWidth,
        height: img.naturalHeight, previous};
    }));
  }
  if (operation === 'export-print') {
    // Kopiera bara den redan kontrollerade originalartikeln. Inga sammanfattningar,
    // inga nya medicinska formuleringar och inga skript från webbplatsen.
    const clone = root.cloneNode(true);
    const originals = [root, ...root.querySelectorAll('*')];
    const copies = [clone, ...clone.querySelectorAll('*')];
    for (let index = 0; index < originals.length; index++) {
      const original = originals[index], copy = copies[index];
      if (original !== root && (!contentShown(original)
        || original.closest('.show-for-sr')
        || ['SCRIPT','STYLE','LINK','IFRAME','VIDEO','AUDIO','OBJECT','EMBED','SOURCE'].includes(original.tagName))) {
        copy.remove();
        continue;
      }
      for (const attr of [...copy.attributes]) {
        if (['class', 'style', 'srcset', 'sizes'].includes(attr.name) || /^on/i.test(attr.name)) {
          copy.removeAttribute(attr.name);
        }
      }
      if (original.tagName === 'IMG') copy.setAttribute('src', original.currentSrc || original.src);
      if (original.tagName === 'A') {
        const href = original.getAttribute('href');
        if (href && /^(https?:|#)/i.test(new URL(href, document.baseURI).href)) {
          copy.setAttribute('href', new URL(href, document.baseURI).href);
        } else copy.removeAttribute('href');
      }
    }
    clone.className = 'article-main-content__inner';
    return clone.outerHTML;
  }
  if (operation === 'stamp') {
    root.querySelector('[data-minerva-source]')?.remove();
    const note = document.createElement('p');
    note.dataset.minervaSource = 'true';
    note.textContent = `Källa: 1177 · ${source} · Sparad ${timestamp}. `
      + 'Utskrift av originalartikeln. Länkar och inbäddade filmer kan kräva internet.';
    root.appendChild(note);
  }
  const blocks = [...root.querySelectorAll('h1,h2,h3,h4,h5,h6,p,li,td,th,figcaption, '
    + '.c-articlefooter__content')]
    .filter(contentShown)
    .map(x => ({tag: x.tagName.toLowerCase(), text: textOf(x)}))
    .filter(x => x.text);
  const imgs = images().map(img => ({
    ...imageGeometry(img),
    id: img.dataset.minervaImage || (img.dataset.minervaImage = String(
      root.dataset.minervaImageCounter = String(Number(root.dataset.minervaImageCounter || 0) + 1))),
    url: img.currentSrc || img.src, alt: img.alt || '',
    original_url: img.dataset.minervaOriginalSource || null,
    loaded: img.complete && img.naturalWidth > 0 && img.naturalHeight > 0
      && (!img.dataset.minervaOriginalSource
        || (img.currentSrc || img.src) === img.dataset.minervaOriginalSource),
    blurred: [img, img.closest('.c-image')].filter(Boolean).some(el =>
      [...getComputedStyle(el).filter.matchAll(/blur\(([^)]+)\)/g)]
        .some(match => parseFloat(match[1]) > 0)),
    low_resolution_placeholder: new URL(img.currentSrc || img.src, document.baseURI)
      .searchParams.get('preset') === 'low-res',
    width: img.naturalWidth, height: img.naturalHeight,
    vector: /\.svg(?:[?#]|$)/i.test(img.currentSrc || img.src)
      || (img.currentSrc || img.src).startsWith('data:image/svg+xml'),
  }));
  const backgrounds = [...new Set([root, ...root.querySelectorAll('*')].filter(contentShown)
    .flatMap(el => [...getComputedStyle(el).backgroundImage.matchAll(/url\(["']?(.*?)["']?\)/g)]
      .map(match => match[1])))];
  const closed = [...root.querySelectorAll('button[aria-expanded="false"][aria-controls]')]
    .filter(button => included(button)
      && root.contains(document.getElementById(button.getAttribute('aria-controls'))));
  return {
    title: root.querySelector('h1').innerText.trim(), blocks, images: imgs, backgrounds,
    language: document.documentElement.lang,
    article_layout: root.matches('.article-main-content__inner'),
    closed_sections: closed.length,
    embedded_objects: root.querySelectorAll('iframe,video,audio,object,embed').length,
    inline_vectors: [...root.querySelectorAll('svg')].filter(contentShown).length,
    text: textOf(root),
  };
}
