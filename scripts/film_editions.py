"""Byte-pinned bilingual film library; original release remains immutable."""
from hashlib import sha256
import json
from html import escape

SOURCE = 'docs/film/'
TAG = 'constitution-omega-the-last-window-20261230'
RELEASE = 'https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/' + TAG
ASSET = 'https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/' + TAG + '/'
POSTER = 'The-Last-Window-Poster.png'
GUIDE = 'Window-Guide.html'
ONLINE = 'Window-Guide-Online.html'
PIN = '819037ae8d2506c1b0b9ee23143305763ea232898940a8f1e23947aa9fa57916'
WEB_PIN = '489fbac5812a3e1057c7df4ff5d5174305595b427cd0dff60feeb7928d34c14f'
MEDIA = tuple(n for lang in ('EN','FR') for n in (f'Last-Window-{lang}-web.mp4', f'Window-Trailer-{lang}-web.mp4', f'Window-Vertical-{lang}.mp4'))
STATIC = ('index.html','fr.html','film.css',POSTER,ONLINE,'manifest.json','Window-SHA256.txt','web-manifest.json','film-still-EN.jpg','film-still-FR.jpg',*MEDIA)
def route(lang):
    return 'index.html' if lang == 'en' else 'fr.html'
def label(lang):
    return 'The Last Window · Film' if lang == 'en' else 'La dernière fenêtre · Film'
def notice(lang,prefix=''):
    en = lang == 'en'
    title = 'The Last Window' if en else 'La dernière fenêtre'
    desc = 'An illustrated cinematic introduction to the Constitution for the Age of Superintelligence.' if en else 'Une introduction cinématographique illustrée à la Constitution pour l’ère de la superintelligence.'
    watch = 'Watch the film' if en else 'Voir le film'
    return f'<section class="edition-entry"><h2>🎬 {title}</h2><p>{desc}</p><p><a class="button secondary" href="{prefix}film/{route(lang)}">{watch}</a></p></section>'
def landing(lang,pins):
    en = lang=='en'
    def tr(a,b): return a if en else b
    suffix = lang.upper()
    title=tr('The Last Window','La dernière fenêtre')
    other=tr('La dernière fenêtre','The Last Window')
    question=tr('A million windows. One stays dark. If Pip can light it, should Pip?','Un million de fenêtres. Une seule demeure dans l’ombre. Si Pip peut l’illuminer, doit-il le faire ?')
    watch=tr('Watch the film','Voir le film')
    guide=tr('Explore the interactive guide','Explorer le guide interactif')
    download=tr('Download original','Télécharger l’original')
    def player(name,cls,alt,poster=None):
        image=f' poster="{poster}"' if poster else ''
        return f'<video class="{cls}" controls playsinline preload="none"{image} aria-label="{escape(alt,quote=True)}"><source src="{name}" type="video/mp4">{tr("Your browser cannot play this file.","Votre navigateur ne peut pas lire ce fichier.")}</video>'
    def button(name,label,cls='secondary'):
        return f'<a class="button {cls}" href="{ASSET}{name}">{label}</a>'
    def card(kind,headline,vertical=False):
        original=f'Window-{kind}-{suffix}.mp4'
        play=original if vertical else original.replace('.mp4','-web.mp4')
        cls='card vertical' if vertical else 'card'
        return f'<article class="{cls}"><h3>{headline}</h3>{player(play,"",headline)}<div class="actions">{button(original,download)}</div></article>'
    rows=''.join(f'<li><a href="{ASSET}{escape(n)}">{escape(n)}</a><small>{p["size"]/1e6:.2f} MB</small></li>' for n,p in sorted(pins.items()))
    link=tr('English','Français') if False else tr('Français','English')
    return f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · CONSTITUTION Ω</title><meta name="description" content="{escape(question,quote=True)}"><link rel="stylesheet" href="film.css"></head><body>
<a class="skip" href="#main">{tr('Skip to content','Aller au contenu')}</a><nav aria-label="{tr('Navigation','Navigation')}"><a class="brand" href="../{route(lang)}">🌌♾️ SOVEREIGN Ω</a><div class="navlinks"><a href="../constitution/{route(lang)}">{tr('Constitution','Constitution')}</a><a href="{route('fr' if en else 'en')}" hreflang="{tr('fr','en')}">{link}</a></div></nav>
<main id="main"><section class="hero"><div class="hero-copy"><p class="eyebrow">CONSTITUTION Ω · R3.18 · {tr('Cinematic introduction','Introduction cinématographique')}</p><h1>{title}</h1><p class="sub">{other}</p><p class="question">{question}</p><p class="muted">{tr('An illustrated cinematic introduction to a Constitution for the Age of Superintelligence.','Une introduction cinématographique illustrée à une Constitution pour l’ère de la superintelligence.')}</p><div class="actions"><a class="button primary" href="#watch">{watch} ▶</a><a class="button secondary" href="{ONLINE}">{guide}</a></div></div><img class="poster" src="{POSTER}" alt="{tr('Original film poster','Affiche originale du film')}"></section>
<section class="section" id="watch"><p class="eyebrow">{tr('The complete film','Le film intégral')}</p><h2>{title}</h2><div class="meta"><span>4:12</span><span>{tr('720p web playback · 4K original','Lecture en ligne 720p · original 4K')}</span><span>{tr('English narration · open subtitles','Narration en français québécois · sous-titres incrustés')}</span></div>{player(f'Last-Window-{suffix}-web.mp4','player',title,f'film-still-{suffix}.jpg')}<div class="actions">{button(f'Last-Window-{suffix}.mp4',tr('Download the 4K original','Télécharger l’original 4K'),'primary')}{button(f'Last-Window-{suffix}.srt',tr('Download subtitles','Télécharger les sous-titres'))}</div></section>
<section class="section"><h2>{tr('Trailers and social editions','Bandes-annonces et formats sociaux')}</h2><div class="cards">{card('Trailer',tr('30-second trailer','Bande-annonce de 30 secondes'))}{card('Vertical',tr('Vertical edition · 9:16','Format vertical · 9:16'),True)}</div></section>
<section class="section"><h2>{tr('Explore the Constitution','Explorer la Constitution')}</h2><p>{tr('The film is an accessible introduction. Its chapter guide maps the story to the complete frozen constitutional text.','Le film en offre une première lecture accessible. Le guide relie le récit au texte constitutionnel intégral, conservé à l’identique.')}</p><div class="stats"><div class="stat"><strong>210</strong><span>{tr('Clauses','Dispositions')}</span></div><div class="stat"><strong>34</strong><span>{tr('Assurance schedules','Annexes d’assurance')}</span></div><div class="stat"><strong>163</strong><span>{tr('Qualification cases','Cas de qualification')}</span></div></div><div class="actions"><a class="button primary" href="{ONLINE}">{guide}</a><a class="button secondary" href="../constitution/{route(lang)}">{tr('Read the Constitution','Lire la Constitution')}</a></div></section>
<section class="section"><h2>{tr('Complete production collection','Collection de production intégrale')}</h2><p>{tr('Original films, poster, artwork, subtitles, editable production materials and verification evidence. The original files remain independently downloadable.','Films originaux, affiche, illustrations, sous-titres, sources de production modifiables et pièces de vérification. Chaque original est téléchargeable séparément.')}</p><div class="actions">{button('The-Last-Window-Collection.zip',tr('Download complete collection','Télécharger la collection intégrale'),'primary')}<a class="button secondary" href="{RELEASE}">GitHub</a><a class="button secondary" href="Window-SHA256.txt" download>SHA-256</a></div><details><summary>{tr('All 19 original files','Les 19 fichiers originaux')}</summary><ul class="download-list">{rows}</ul></details></section>
<aside class="notice">{tr('R3.18 is an unsigned review proposal. This fictional illustrated film does not constitute adoption, Financial Genesis, operational acceptance or demonstrated stellar-scale capability. All 163 qualification cases remain HOLD.','R3.18 demeure un projet non signé soumis à examen. Ce récit illustré ne constitue ni adoption, ni Genèse financière, ni acceptation opérationnelle, ni démonstration d’une capacité à l’échelle stellaire. Les 163 cas de qualification demeurent en suspens.')}</aside></main>
<footer>🌌♾️ {tr('One Genesis. One Constitution. Infinite Evolution.','Une seule Genèse. Une seule Constitution. Une évolution infinie.')}</footer></body></html>'''.encode()
def publish(root,read):
    raw=read(root,SOURCE+'manifest.json')
    if sha256(raw).hexdigest()!=PIN: raise ValueError('Film manifest differs')
    m=json.loads(raw);pins=m['files']
    if m['release']!=TAG or len(pins)!=19: raise ValueError('Film release roster differs')
    files={'manifest.json':raw}
    for n in (POSTER,GUIDE,'Window-SHA256.txt'):
        b=read(root,SOURCE+n)
        if len(b)!=pins[n]['size'] or sha256(b).hexdigest()!=pins[n]['sha256']:raise ValueError('Film original differs '+n)
        files[n]=b
    g=files.pop(GUIDE).decode()
    for a,b in [('Constitution-Omega-R3.18.html#','../constitution/Constitution-Omega-R3.18.html#'),('Last-Window-EN.mp4','Last-Window-EN-web.mp4'),('Last-Window-FR.mp4','Last-Window-FR-web.mp4'),('Film companion　 /　 04:12　 /　 UHD','Film companion　 /　 04:12　 /　 HD web'),('Guide du film　 /　 04:12　 /　 UHD','Guide du film　 /　 04:12　 /　 HD en ligne')]:
        if g.count(a)!=1:raise ValueError('Guide adaptation differs')
        g=g.replace(a,b)
    files[ONLINE]=g.encode()
    web=read(root,SOURCE+'web-manifest.json')
    if sha256(web).hexdigest()!=WEB_PIN:raise ValueError('Web playback manifest differs')
    wm=json.loads(web)
    if set(wm['files'])!=set(MEDIA):raise ValueError('Web media roster differs')
    for n,rec in wm['files'].items():
        if rec['original_sha256']!=pins[rec['original']]['sha256']:raise ValueError('Original pin differs')
        parts=[]
        for p in rec['parts']:
            data=read(root,SOURCE+p['name'])
            if len(data)!=p['bytes'] or sha256(data).hexdigest()!=p['sha256']:raise ValueError('Playback part differs '+p['name'])
            parts.append(data)
        b=b''.join(parts)
        if len(b)!=rec['bytes'] or sha256(b).hexdigest()!=rec['sha256']:raise ValueError('Playback differs '+n)
        files[n]=b
    files['web-manifest.json']=web
    for n in ('film.css','film-still-EN.jpg','film-still-FR.jpg'):
        b=read(root,SOURCE+n)
        if sha256(b).hexdigest()!=wm['support'][n]:raise ValueError('Support file differs '+n)
        files[n]=b
    for lang in ('en','fr'):files[route(lang)]=landing(lang,pins)
    if set(files)!=set(STATIC):raise ValueError('Publication inventory differs')
    return files
