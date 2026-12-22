#!/usr/bin/env python3
"""Liquid Weather — les langues du site.

Le site est écrit en français (index.html…) et en anglais (index-en.html…).
Ce script fabrique les onze autres langues de l'app à partir des pages anglaises
et de tools/i18n/strings.json, puis pose sur les treize versions :
  - le menu déroulant des langues (en-tête) et les liens de langue (pied de page) ;
  - les balises hreflang ;
  - la liste « Dans votre langue ».
Il met aussi à jour les empreintes ?v= des fichiers CSS et JS, et sitemap.xml.

On peut le relancer autant de fois qu'on veut :  python3 tools/i18n/build.py
Si un texte anglais du site n'a pas de traduction, il est listé à la fin.
"""
import hashlib, html, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = 'https://christopherjacquescj.github.io/liquid-weather-site/'
MAIL = 'supportliquidweatherapp@gmail.com'
PAGES = ['index', 'actualites', 'privacy', 'support']

# code, attribut lang, og:locale, nom dans la langue, sens d'écriture
LANGS = [
    ('fr', 'fr', 'fr_FR', 'Français', 'ltr'),
    ('en', 'en', 'en_US', 'English', 'ltr'),
    ('de', 'de', 'de_DE', 'Deutsch', 'ltr'),
    ('es', 'es', 'es_ES', 'Español', 'ltr'),
    ('it', 'it', 'it_IT', 'Italiano', 'ltr'),
    ('pt', 'pt', 'pt_PT', 'Português', 'ltr'),
    ('nl', 'nl', 'nl_NL', 'Nederlands', 'ltr'),
    ('tr', 'tr', 'tr_TR', 'Türkçe', 'ltr'),
    ('ru', 'ru', 'ru_RU', 'Русский', 'ltr'),
    ('ar', 'ar', 'ar_AR', 'العربية', 'rtl'),
    ('zh', 'zh-Hans', 'zh_CN', '简体中文', 'ltr'),
    ('ja', 'ja', 'ja_JP', '日本語', 'ltr'),
    ('ko', 'ko', 'ko_KR', '한국어', 'ltr'),
]
CODES = [l[0] for l in LANGS]
HTML_LANG = {l[0]: l[1] for l in LANGS}
OG = {l[0]: l[2] for l in LANGS}
NAME = {l[0]: l[3] for l in LANGS}
DIR = {l[0]: l[4] for l in LANGS}
TRANSLATED = [c for c in CODES if c not in ('fr', 'en')]
# les articles existent en 7 langues ; ailleurs, la page Actualités les montre en anglais
ARTICLE_LANGS = ['fr', 'en', 'es', 'de', 'it', 'pt', 'ar']

DATA = json.load(open(os.path.join(ROOT, 'tools', 'i18n', 'strings.json'), encoding='utf-8'))
T, SENT, NEWS = DATA['strings'], DATA['sentences'], DATA['news']
SENT['lang_label'].update(fr='Langue', en='Language')

# textes anglais qu'on ne traduit pas : noms propres, libellés des captures (en français), morceaux des phrases de SENT
KEEP = {'Liquid Weather', 'Français', 'English', 'App Store', 'iPhone', 'iPad', 'Apple Watch', 'Températures', 'Précipitations',
        'Résumé', 'Quelques Nuages', 'Thermomètre', 'Température', 'Vent', 'Nuages', 'Cumul neige', 'Lunaria', 'AROME', 'Météo-France',
        'ARPEGE', 'ICON', 'GFS', 'ECMWF', 'Español', 'Deutsch', 'Italiano', 'Português', 'Nederlands', 'Türkçe', 'Météo-France, DWD, NOAA',
        MAIL, 'christopherjacquescj.github.io/liquid-weather-site', 'christopherjacquescj.github.io/liquid-weather-site/', 'Modèles',
        'By email at', ', or from the Support page. We read everything.', 'Read our', 'privacy policy',
        'For privacy questions, please email', 'or see the', 'support page'}
KEEP |= {c.upper() for c in CODES}   # les codes affichés dans le menu des langues quand la place manque
missing = set()


def file_of(page, lang):
    return f'{page}.html' if lang == 'fr' else f'{page}-{lang}.html'


def url_of(page, lang):
    f = file_of(page, lang)
    return BASE + ('' if f == 'index.html' else f)


def read(name):
    return open(os.path.join(ROOT, name), encoding='utf-8').read()


def write(name, text):
    open(os.path.join(ROOT, name), 'w', encoding='utf-8').write(text)


# ---------- 1. traduire une page anglaise ----------
TOKEN = re.compile(r'(<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>|<!--.*?-->|<[^>]+>)', re.S)
ATTR = re.compile(r'\s(alt|aria-label|title|placeholder|content|data-[a-z0-9-]+)="([^"]*)"')


def tr(text, lang):
    """La traduction d'un texte anglais, ou None s'il n'est pas dans la table."""
    e = T.get(text)
    if e and lang in e:
        return e[lang]
    return None


def translate_nodes(src, lang, page):
    out = []
    for part in TOKEN.split(src):
        if part.startswith('<script'):
            out.append(translate_script(part, lang, page))
        elif part.startswith('<style') or part.startswith('<!--'):
            out.append(part)
        elif part.startswith('<'):
            def attr(m):
                v = tr(html.unescape(m.group(2)), lang)
                return m.group(0) if v is None else f' {m.group(1)}="{html.escape(v, quote=True)}"'
            out.append(ATTR.sub(attr, part))
        else:
            core = part.strip()
            if core:
                plain = html.unescape(core)
                v = tr(plain, lang)
                if v is not None:
                    part = part[:len(part) - len(part.lstrip())] + html.escape(v, quote=False) + part[len(part.rstrip()):]
                elif re.search(r'[A-Za-z]{2}', plain) and plain not in KEEP:
                    missing.add(plain)
            out.append(part)
    return ''.join(out)


def translate_script(tag, lang, page):
    m = re.match(r'(<script\b[^>]*>)(.*)(</script>)$', tag, re.S)
    head, body, tail = m.groups()
    if 'application/ld+json' in head:
        j = json.loads(body)
        if 'description' in j:
            j['description'] = tr(j['description'], lang) or j['description']
        j['url'] = url_of(page, lang)
        body = json.dumps(j, ensure_ascii=False, separators=(',', ':'))
    elif 'id="lw-news-cfg"' in head:
        j = json.loads(body)
        for k in j:
            if k in NEWS:
                j[k] = NEWS[k][lang]
        j['np_back'] = T['All news'][lang]
        j['news_error'] = T['The articles can’t load right now. Please try again in a moment.'][lang]
        j['np_title'] = T['Weather news — Liquid Weather'][lang]
        j['nav_news'] = T['News'][lang]
        j['np_pages'] = T['Pages'][lang]
        j['lang'] = HTML_LANG[lang]
        j['page'] = file_of('actualites', lang)
        body = json.dumps(j, ensure_ascii=False, separators=(',', ':'))
    return head + body + tail


def translate_sentences(s, lang, page):
    """Les phrases coupées par un lien : l'ordre des mots change d'une langue à l'autre."""
    mail = f'<a href="mailto:{MAIL}">{MAIL}</a>'
    jobs = {
        'index': [(f'<p>By email at {mail}, or from the Support page. We read everything.</p>',
                   '<p>' + SENT['faq_contact'][lang].replace('{mail}', mail) + '</p>')],
        'support': [('<p>Read our <a href="privacy-en.html">privacy policy</a>.</p>',
                     '<p>' + SENT['read_privacy'][lang].replace('{a}', '<a href="privacy-en.html">').replace('{/a}', '</a>') + '</p>')],
        'privacy': [(f'<p>For privacy questions, please email {mail} or see the <a href="support-en.html">support page</a>.</p>',
                     '<p>' + SENT['privacy_contact'][lang].replace('{mail}', mail).replace('{a}', '<a href="support-en.html">').replace('{/a}', '</a>') + '</p>')],
    }
    for old, new in jobs.get(page, []):
        assert s.count(old) == 1, (page, old[:40])
        s = s.replace(old, new)
    return s


def translate(page, lang):
    s = read(f'{page}-en.html')
    s = translate_nodes(s, lang, page)
    s = translate_sentences(s, lang, page)
    s = re.sub(r'\b(index|actualites|privacy|support)-en\.html', lambda m: file_of(m.group(1), lang), s)
    s, n = re.subn(r'<html lang="en"', f'<html lang="{HTML_LANG[lang]}"' + (' dir="rtl"' if DIR[lang] == 'rtl' else ''), s, count=1)
    assert n == 1
    s = s.replace('content="en_US"', f'content="{OG[lang]}"')
    s = re.sub(r'(id="news-rail" data-lang=")en"', lambda m: m.group(1) + HTML_LANG[lang] + '"', s)
    return s


# ---------- 2. ce qui est commun aux treize versions ----------
GLOBE = ('<svg class="lang-globe" viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round">'
         '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.8 3 2.8 15 0 18M12 3c-2.8 3-2.8 15 0 18"/></svg>')
CHEVRON = ('<svg class="lang-chev" viewBox="0 0 12 8" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="1.8" '
           'stroke-linecap="round" stroke-linejoin="round"><path d="M1.5 1.5 6 6l4.5-4.5"/></svg>')
# La barre du haut s'ajuste à son contenu : tant qu'il dépasse, on passe au niveau suivant (voir css/site.css, « fit1 » à « fit6 »).
# Le script est posé juste après l'en-tête pour agir avant le premier affichage ; js/site.js le relance quand la fenêtre change.
FIT = ('<!--fit--><script>(function(){var n=document.querySelector(".nav"),i=n&&n.querySelector(".nav-in");if(!i)return;'
       'function f(){var k;for(k=1;k<7;k++)n.classList.remove("fit"+k);for(k=1;k<7&&i.scrollWidth>i.clientWidth+1;k++)n.classList.add("fit"+k)}'
       'window.LWfitNav=f;f()})()</script><!--/fit-->')


def lang_menu(page, lang):
    opts = ''.join(f'<option value="{file_of(page, c)}" lang="{HTML_LANG[c]}"{" selected" if c == lang else ""}>{NAME[c]}</option>' for c in CODES)
    return (f'<!--lang--><label class="lang-pick">{GLOBE}<span class="lang-cur" aria-hidden="true"><span class="lang-name">{NAME[lang]}</span>'
            f'<span class="lang-code">{lang.upper()}</span></span>{CHEVRON}'
            f'<select class="lang-sel" aria-label="{SENT["lang_label"][lang]}" autocomplete="off">{opts}</select></label><!--/lang-->')


def foot_langs(page, lang):
    def one(c):
        cur = ' aria-current="page"' if c == lang else ''
        d = ' dir="rtl"' if DIR[c] == 'rtl' else ''
        return f'<li><a href="{file_of(page, c)}" lang="{HTML_LANG[c]}" hreflang="{HTML_LANG[c]}"{d}{cur}>{NAME[c]}</a></li>'
    return (f'<!--foot-langs--><nav class="wrap foot-langs" aria-label="{SENT["lang_label"][lang]}"><ul>'
            + ''.join(one(c) for c in CODES) + '</ul></nav><!--/foot-langs-->\n')


def common(s, page, lang):
    # hreflang : les treize versions, et le français par défaut
    s = re.sub(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*">\n', '', s)
    alts = ''.join(f'<link rel="alternate" hreflang="{HTML_LANG[c]}" href="{url_of(page, c)}">\n' for c in CODES)
    alts += f'<link rel="alternate" hreflang="x-default" href="{url_of(page, "fr")}">\n'
    s, n = re.subn(r'(<link rel="canonical" href="[^"]*">\n)', lambda m: m.group(1) + alts, s, count=1)
    assert n == 1, (page, lang, 'canonical')
    # le menu des langues, dans l'en-tête
    s, n = re.subn(r'<!--lang-->.*?<!--/lang-->|<a class="lang" href="[^"]*" lang="[^"]*" hreflang="[^"]*">[^<]*</a>',
                   lambda m: lang_menu(page, lang), s, count=1, flags=re.S)
    assert n == 1, (page, lang, 'menu')
    # le script qui ajuste la barre, juste après l'en-tête
    s = re.sub(r'<!--fit-->.*?<!--/fit-->\n?', '', s, flags=re.S)
    s, n = re.subn(r'(</header>\n)', lambda m: m.group(1) + FIT + '\n', s, count=1)
    assert n == 1, (page, lang, 'en-tête')
    # le pied de page : l'ancien lien vers l'autre langue s'en va, la rangée des langues arrive
    s = re.sub(r'<li><a href="index(?:-en)?\.html" lang="(?:fr|en)" hreflang="(?:fr|en)">(?:Français|English)</a></li>\n', '', s)
    s = re.sub(r'<!--foot-langs-->.*?<!--/foot-langs-->\n', '', s, flags=re.S)
    s, n = re.subn(r'(<p class="wrap legal">)', lambda m: foot_langs(page, lang) + m.group(1), s, count=1)
    assert n == 1, (page, lang, 'pied')
    # « Dans votre langue »
    langs = '<ul class="langs">' + ''.join(
        f'<li lang="{HTML_LANG[c]}"{" dir=\"rtl\"" if DIR[c] == "rtl" else ""}>{NAME[c]}</li>' for c in CODES) + '</ul>'
    s = re.sub(r'<ul class="langs">.*?</ul>', lambda m: langs, s, flags=re.S)
    # données structurées
    def ld(m):
        j = json.loads(m.group(2))
        if 'inLanguage' in j:
            j['inLanguage'] = [HTML_LANG[c] for c in CODES]
        return m.group(1) + json.dumps(j, ensure_ascii=False, separators=(',', ':')) + m.group(3)
    s = re.sub(r'(<script type="application/ld\+json">)(.*?)(</script>)', ld, s, flags=re.S)
    return s


# le français et l'anglais annonçaient 7 langues : l'app en parle 13
SEVEN = {
    'index.html': [('sans abonnement, en 7 langues,', 'sans abonnement, en 13 langues,'), ('(7 langues disponibles)', '(13 langues disponibles)'),
                   ('Les 7 langues de l’app', 'Les 13 langues de l’app'), ('Toute l’app est disponible en 7 langues.', 'Toute l’app est disponible en 13 langues.')],
    'index-en.html': [('no subscription, in 7 languages,', 'no subscription, in 13 languages,'), ('(7 languages available)', '(13 languages available)'),
                      ('All 7 app languages', 'All 13 app languages'), ('The whole app is available in 7 languages.', 'The whole app is available in 13 languages.')],
}
# les tables de traduction disent déjà 13 : on fait correspondre les clés anglaises d'origine
ALIAS = {
    'Liquid Weather brings together the world’s best weather models in a liquid-glass interface. Free, no ads, no subscription, in 13 languages, with 10 days of hour-by-hour forecasts.':
        'Liquid Weather brings together the world’s best weather models in a liquid-glass interface. Free, no ads, no subscription, in 7 languages, with 10 days of hour-by-hour forecasts.',
    'Real screenshots of the app, shown in French (13 languages available). Data as of the capture day.':
        'Real screenshots of the app, shown in French (7 languages available). Data as of the capture day.',
    'Real screenshots, with the app in French (13 languages available). The Hourly and Risks tabs exist only on iPad.':
        'Real screenshots, with the app in French (7 languages available). The Hourly and Risks tabs exist only on iPad.',
    'Your city and units come from your iPhone. All 13 app languages are there too.':
        'Your city and units come from your iPhone. All 7 app languages are there too.',
    'The whole app is available in 13 languages.': 'The whole app is available in 7 languages.',
}
for new, old in ALIAS.items():
    if old in T and new not in T:
        T[new] = T[old]


def versions(s):
    """?v= : les huit premiers caractères du md5 du fichier, pour que le navigateur recharge ce qui a changé."""
    def v(m):
        p = os.path.join(ROOT, m.group(1))
        return m.group(1) + '?v=' + hashlib.md5(open(p, 'rb').read()).hexdigest()[:8] if os.path.exists(p) else m.group(0)
    return re.sub(r'\b((?:css|js)/[a-z.]+\.(?:css|js))\?v=[0-9a-f]+', v, s)


def main():
    for name, pairs in SEVEN.items():
        s = read(name)
        for old, new in pairs:
            s = s.replace(old, new)
        write(name, s)
    made = 0
    for page in PAGES:
        for lang in TRANSLATED:
            write(file_of(page, lang), translate(page, lang))
            made += 1
    for page in PAGES:
        for lang in CODES:
            f = file_of(page, lang)
            write(f, versions(common(read(f), page, lang)))
    write('404.html', versions(read('404.html')))
    urls = ''.join(f'<url><loc>{url_of(p, c)}</loc></url>' for p in PAGES for c in CODES)
    write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + '</urlset>\n')
    print(f'{made} pages traduites, {len(PAGES) * len(CODES)} pages mises à jour.')
    if missing:
        print('Textes anglais sans traduction :')
        for m in sorted(missing):
            print('  -', m)
        sys.exit(1)


if __name__ == '__main__':
    main()
