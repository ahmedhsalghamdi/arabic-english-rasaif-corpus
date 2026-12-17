/* الرصائف — the frame shared by the inner pages: masthead, navigation, language and night reading.
   The language and the night setting are the same ones the search page keeps, so a reader's choice follows them.
   A page declares itself on <body data-page="about">, and may add its own strings in window.PAGE_T = {ar:{…}, en:{…}}
   and a callback in window.onSiteLang(lang). Blocks for one language only carry data-lang="ar" or data-lang="en". */
(function () {
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  };
  const T = {
    ar: { site: 'الرَّصائف', sub: 'خزانةُ التراجم', nav_search: 'التفتيش', nav_analysis: 'الإحصاء', nav_lataif: 'لطائف الرصائف',
          nav_about: 'خبرُ الرصائف', nav_cite: 'الاستشهادُ والعزو', nav_aranjiyya: 'العَرَنجِيَّة', night: 'سِراجُ الليل', toggle: 'English',
          foot: 'الرصائف، خزانةُ التراجم', foot_r: 'قامَ عليها الترجمانُ الدكـتور أحمد بن حسن الغامدي', rights: y => `حقوقُ الصنعة محفوظةٌ للرصائف ولصاحبها، من سنة ٢٠٢١ إلى سنة ${y}م` },
    en: { site: 'Raṣāʾif', sub: 'A Corpus of Translations', nav_search: 'Search', nav_analysis: 'Analysis', nav_lataif: 'Laṭāʾif al-Raṣāʾif',
          nav_about: 'About', nav_cite: 'How to Cite', nav_aranjiyya: 'al-ʿAranjiyya', night: 'Night reading', toggle: 'العربية',
          foot: 'Raṣāʾif — a corpus of translations', foot_r: 'Curated by al-Turjumān Dr Ahmed Hassan Al-Ghamdi', rights: y => `© 2021–${y} Raṣāʾif and Ahmed Hassan Al-Ghamdi. All rights in the compilation reserved.` }
  };
  const NAV = [['index.html', 'search'], ['analysis.html', 'analysis'], ['lataif.html', 'lataif'], ['about.html', 'about'], ['cite.html', 'cite'], ['aranjiyya.html', 'aranjiyya']];
  const page = document.body.dataset.page || '';
  let lang = store.get('rasaif_lang') === 'en' ? 'en' : 'ar';
  let ART = {};
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const t = k => ((window.PAGE_T || {})[lang] || {})[k] ?? T[lang][k] ?? k;

  // the masthead
  const head = document.createElement('header');
  head.className = 'band';
  head.innerHTML = `<div class="topbar">
      <a class="mark" href="index.html" id="siteMark" lang="ar"></a>
      <nav class="nav" aria-label="nav">${NAV.map(([href, k]) => `<a href="${href}" data-k="nav_${k}"${k === page ? ' aria-current="page"' : ''}></a>`).join('')}</nav>
      <button class="lang" id="nightBtn" aria-pressed="false"><span aria-hidden="true">☾</span> <span data-k="night"></span></button>
      <button class="lang" id="langBtn" data-k="toggle"></button>
    </div>
    <div class="phead"><h1 id="pageTitle"></h1><p id="pageSub"></p></div>`;
  document.body.prepend(head);
  const foot = document.createElement('footer');
  foot.className = 'foot';
  foot.innerHTML = '<div><span data-k="foot"></span><span data-k="foot_r"></span></div><div class="rights"><span id="rights"></span></div>';
  document.body.append(foot);

  function drawTitle() {
    const ar = lang === 'ar';
    const m = document.getElementById('siteMark');
    m.innerHTML = ar && ART.mark ? ART.mark + `<span class="vh">${esc(t('site'))}</span>` : esc(t('site'));
    const h = document.getElementById('pageTitle'), key = 'p:' + page;
    h.innerHTML = ar && ART[key] ? ART[key] + `<span class="vh">${esc(t('title'))}</span>` : esc(t('title'));
  }
  function apply() {
    const ar = lang === 'ar';
    document.documentElement.lang = ar ? 'ar' : 'en';
    document.documentElement.dir = ar ? 'rtl' : 'ltr';
    document.body.classList.toggle('en', !ar);
    head.querySelectorAll('[data-k]').forEach(e => e.textContent = t(e.dataset.k));
    foot.querySelectorAll('[data-k]').forEach(e => e.textContent = t(e.dataset.k));
    const y = new Date().getFullYear(); document.getElementById('rights').textContent = t('rights')(lang === 'ar' ? y.toLocaleString('ar-EG', { useGrouping: false }) : y);
    document.querySelectorAll('[data-t]').forEach(e => e.textContent = t(e.dataset.t));
    document.querySelectorAll('[data-tp]').forEach(e => e.placeholder = t(e.dataset.tp));
    const sub = t('subtitle'); document.getElementById('pageSub').textContent = sub === 'subtitle' ? '' : sub;
    document.title = `${t('title')} — ${t('site')}`;
    drawTitle();
    if (typeof window.onSiteLang === 'function') window.onSiteLang(lang);
  }
  function setNight(on) {
    document.documentElement.classList.toggle('night', on);
    document.getElementById('nightBtn').setAttribute('aria-pressed', on);
    store.set('rasaif_night', on ? '1' : '');
  }
  document.getElementById('langBtn').addEventListener('click', () => { lang = lang === 'ar' ? 'en' : 'ar'; store.set('rasaif_lang', lang); apply(); });
  document.getElementById('nightBtn').addEventListener('click', () => setNight(!document.documentElement.classList.contains('night')));
  if (store.get('rasaif_night')) setNight(true);

  window.SITE = { get lang() { return lang; }, t, esc };
  apply();
  fetch('art-site.json').then(r => r.ok ? r.json() : {}).then(j => { ART = j; drawTitle(); }).catch(() => {});
})();
