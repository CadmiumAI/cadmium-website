#!/usr/bin/env python3
"""Generates the company pages and keeps the nav and footer the same on every page.
Run from the repo root: python3 tools/build_pages.py"""
import json, os, re

R = '{R}'  # replaced by the path back to the site root on each page

# The modules, in the order the site shows them.
# key, page, name, kind, one line, in -> out, card picture, picture on a light ground?
MODULES = [
 ('pid', 'pid/', 'P&amp;ID tag extraction', 'P&amp;IDs', 'A P&amp;ID set read into the line list, valve list, instrument index and equipment list.', 'PDF or DWG in &middot; Excel out', 'product/pnid-traced.jpg', True),
 ('gad', 'gad/', 'GA drawing cleanup', 'GA drawings', 'Labels moved clear of the piping and of each other, and the drawing returned in its own format.', 'DGN or DWG in &middot; same format and PDF out', 'product/gad-after.jpg', True),
 ('iso', 'isometrics/', 'Piping isometrics', 'Isometrics', 'The 3D piping model drawn as finished, annotated isometrics on your title block, with the bill of materials.', 'Plant 3D or PCF in &middot; DWG, DXF and PDF out', 'product/iso-cadmium.jpg', False),
 ('lidar', 'lidar/', 'Lidar tagging', 'Lidar scans', 'A scan of an existing plant with every pipe, fitting and valve picked out and named.', 'Point cloud in &middot; labelled parts out', 'product/lidar-parts.jpg', False),
 ('equip', 'equipment/', 'Equipment 3D modelling', 'Vendor GAs', 'Vendor GAs and datasheets built into 3D equipment, with nozzles where the vendor put them.', 'Vendor GA in &middot; Plant 3D, E3D, S3D or STEP out', 'screens/equip-full.webp', False),
 ('carve', '3d-from-2d/', '3D from 2D', 'Legacy drawings', 'Plan and elevation views rebuilt into a solid, with conflicts between the views marked.', 'Drawn views in &middot; 3D model out', 'posters/3d-from-2d.png', False),
]
MOD = {m[0]: m for m in MODULES}

PHASES = {
  'feed': dict(
    n='FEED', title='Front-end engineering', short='Registers from the first P&amp;ID issue',
    h1='Start FEED with registers, not a stack of PDFs.',
    lead='Licensor packages and vendor P&amp;IDs arrive as drawings. Cadmium reads them into the line list, valve list, instrument index and equipment list, so estimates and reviews start from tables you can sort and check.',
    outcomes=[('About 2 minutes', 'to read a 34-sheet P&amp;ID set into four registers'), ('98%', 'tag accuracy on clean P&amp;IDs, reviewed by your engineers'), ('One workbook', 'every register in one Excel file, or each as CSV')],
    rows=[('Line list', 'Typed by hand from the drawings', 'Read from every sheet, with where each line starts and ends'), ('Valve list and instrument index', 'Counted and re-counted', 'Each tag tied to its line, with a link back to the sheet'), ('Equipment list', 'Compiled from the P&amp;IDs and datasheets', 'Read from the same pass'), ('A new revision', 'Checked again by hand', 'The new set read again in minutes')],
    module='pid', module2=None, media=('product/pnid-registers.jpg', 'Line list', 'Read from the P&amp;ID set'),
    lost='Retyping licensor packages, and re-checking counts every time a revision lands.'),
  'detailed': dict(
    n='Detailed engineering', title='Detailed engineering', short='Isometrics and GA drawings, ready to issue',
    h1='Issue-ready isometrics and GA drawings, without the clean-up.',
    lead='Isometrics and GA drawings take more drafting hours than almost anything else on a project. Cadmium draws finished isometrics from the 3D model, and clears the labels on the GAs your design tool exports.',
    outcomes=[('95%', 'less manual rework per isometric'), ('10 min', 'per isometric, including engineer review'), ('About 10 s', 'to clean up a GA sheet')],
    rows=[('Piping isometrics', 'Hours of clean-up per sheet', 'A finished sheet on your title block, in DWG and DXF'), ('Bill of materials', 'Rebuilt after each change', 'Drawn with every isometric, from the model'), ('Model changes', 'The same sheets cleaned up again', 'Isometrics drawn again from the new model'), ('GA drawings', 'Labels dragged clear one at a time', 'Labels cleared across the sheet, back in DGN or DWG'), ('Equipment models', 'Modelled by hand from vendor GAs', 'Built from the vendor GA, nozzles included')],
    module='iso', module2='gad', media=('product/iso-cadmium.jpg', 'Isometric', 'Drawn from the model'),
    lost='Cleaning up generated isometrics and GA drawings, and doing it again after every model change.'),
  'procurement': dict(
    n='Procurement', title='Procurement', short='Valve lists and quantities from the drawings',
    h1='Buy from registers that match the drawings.',
    lead='Buyers order valves, instruments and pipe from lists someone typed up from the P&amp;IDs and the model. Cadmium reads those lists straight from the drawings and draws the bill of materials with every isometric, so a revision shows up in the numbers.',
    outcomes=[('Every valve', 'listed with its line and the sheet it is on'), ('Per isometric', 'a bill of materials drawn from the model')],
    rows=[('Valve list', 'Typed up for each enquiry', 'Read from the P&amp;IDs, with size and line for each valve'), ('Instrument index', 'Compiled by hand for the vendors', 'Read from the same P&amp;ID pass'), ('Pipe and fittings', 'Exported, then corrected in Excel', 'The bill of materials on each isometric, from the model'), ('A revised issue', 'Compared by eye', 'The new set read again, and the lists downloaded fresh')],
    module='pid', module2='iso', media=('product/pnid-registers.jpg', 'Valve list', 'Read from the P&amp;ID set'),
    lost='Ordering from lists that were typed up by hand and fell behind the latest revision.'),
  'construction': dict(
    n='Fabrication &amp; construction', title='Fabrication &amp; construction', short='The current drawing, on any device',
    h1='The right drawing at the workface.',
    lead='Site crews lose time finding the current sheet. Cadmium Studio opens the same drawings and registers on a tablet or a phone, with no CAD licence, shared project by project.',
    outcomes=[('Any device', 'drawings and registers in the browser, on a tablet or phone'), ('No CAD licence', 'needed to open a sheet'), ('Shared by project', 'view or edit, as the project owner chooses')],
    rows=[('Piping isometrics', 'Printed, then superseded', 'The issued sheet, opened in the browser on site'), ('Registers', 'Excel files on someone&rsquo;s laptop', 'The same line and valve lists, on a phone'), ('Access', 'Limited to CAD seats', 'Anyone the project is shared with'), ('Existing plant', 'Measured again on site', 'Distances taken in the lidar scan')],
    module='studio', module2='iso', media=('product/studio-tablet.jpg', 'Cadmium Studio', 'On a tablet'),
    lost='Finding the current revision, and getting it in front of the crew without a CAD seat.'),
  'greenfield': dict(
    n='Greenfield', title='Greenfield projects', short='Start a new build from the first issue',
    h1='Building new? Put Cadmium on the first issue.',
    lead='A new plant is the one chance to get the documents right from the start. Cadmium reads the P&amp;IDs from the first licensor package, models equipment from each vendor GA as it arrives, and draws the isometrics and GAs again at every revision.',
    outcomes=[('From the first package', 'P&amp;IDs read into registers at the start of FEED'), ('Every revision', 'isometrics and GAs drawn again, not cleaned up again'), ('Native files', 'DWG, DXF, DGN, PDF and Excel your team already issues')],
    rows=[('Line and valve lists', 'Typed up from licensor drawings', 'Read from the P&amp;IDs from the first issue'), ('Equipment models', 'Placeholders until late in the job', 'Built from each vendor GA as it arrives'), ('Isometrics', 'Redrawn at every revision', 'Drawn again from the model at every revision'), ('GA drawings', 'Labels cleared by hand at every issue', 'Cleared in seconds, in DGN or DWG')],
    module='equip', module2='pid', media=None,
    lost='Typing, modelling and drafting by hand what could come straight from the documents.'),
  'brownfield': dict(
    n='Brownfield', title='Brownfield and revamps', short='Existing plants, from scans and old drawings',
    h1='Your plant exists. Now name every part of it.',
    lead='Revamps start from old drawings and lidar scans nobody has labelled. Cadmium reads legacy P&amp;IDs into registers, picks out every pipe, fitting and valve in the scan, and rebuilds 3D from 2D drawings.',
    outcomes=[('Every valve', 'found in the scan, with its type, size and stem direction'), ('Scanned to registers', 'legacy P&amp;IDs read from PDF'), ('Plan + elevation', 'to a 3D model')],
    rows=[('Lidar scans', 'Millions of points with no names', 'Pipes, elbows, tees, flanges, supports and valves, each labelled'), ('Valve survey', 'Walked down with a clipboard', 'Each valve found in the scan, with its type and size'), ('Legacy P&amp;IDs', 'Redrawn or retyped by hand', 'Read into line, valve and instrument lists'), ('3D of existing plant', 'Modelled from scratch', 'Rebuilt from plan and elevation drawings'), ('Site measurements', 'Taken again on site', 'Measured between any two points in the scan')],
    module='lidar', module2='pid', media=('product/lidar-parts.jpg', 'Lidar scan', 'Coloured by part'),
    lost='Labelling scans and redrawing old documents before the revamp engineering can even begin.'),
}

PROJECT_TYPES = ('greenfield', 'brownfield')
STAGES_ONLY = {k: p for k, p in PHASES.items() if k not in PROJECT_TYPES}
PHOTO_OF = dict(greenfield='pipeline-trench', feed='plant-stacks', detailed='welder-mask', procurement='pipeline-joints', construction='insulation-crew', brownfield='refinery-dusk')
STUDIO = ('studio', 'studio/', 'Cadmium Studio', 'Studio', '', '', 'product/studio-3d.jpg', False)

def mod_link(k):
    m = STUDIO if k == 'studio' else MOD[k]
    return m[2], m[1], m[6]

PHASE_ICON = {
 'feed': '<rect x="2.5" y="7.5" width="6" height="9" rx="2"/><path d="M8.5 12H11"/><circle cx="13.5" cy="12" r="2.5"/><path d="M16 12h2.5"/><path d="M18.5 5v14h3V5z"/>',
 'detailed': '<path d="M4 20.5V4l16.5 16.5z"/><path d="M8 16.5v-4l4 4z"/><path d="M4 8h2M4 12h1.5M4 16h2"/>',
 'procurement': '<path d="M2 6.5h12v10.5H2zM14 10h4l4 4v3h-8z"/><circle cx="7" cy="18" r="2" fill="var(--ic-bg,#fff)"/><circle cx="18" cy="18" r="2" fill="var(--ic-bg,#fff)"/>',
 'construction': '<path d="M2.5 18h19"/><path d="M4.5 18v-3a7.5 7.5 0 0 1 15 0v3"/><path d="M10 7.8V13M14 7.8V13"/>',
 'greenfield': '<path d="M6 21h12M12 21v-9"/><path d="M12 15c0-4-3-6.5-8-6.5 0 4 3 6.5 8 6.5z"/><path d="M12 12c0-4 3-7 8-7 0 4.5-3 7-8 7z"/>',
 'brownfield': '<path d="M3 21V11.5l6 3.5v-3.5l6 3.5V4h5.5v17z"/><path d="M7 18h2M12 18h2"/>',
}
def phase_icon(k):
    return f'<svg class="ni" viewBox="0 0 24 24" aria-hidden="true">{PHASE_ICON[k]}</svg>'

def drop(label, root, items, key, cur):
    def row(k, h, t, d):
        if k is None:
            return f'<em class="nav-sub">{t}</em>'
        cur_attr = ' class="is-current" aria-current="page"' if k == cur else ''
        if k in PHASE_ICON:
            cls = ' class="has-ic is-current" aria-current="page"' if k == cur else ' class="has-ic"'
            return f'<a href="{root}{h}"{cls}>{phase_icon(k)}<b>{t}</b><span>{d}</span></a>'
        return f'<a href="{root}{h}"{cur_attr}><b>{t}</b><span>{d}</span></a>'
    links = ''.join(row(*i) for i in items)
    on = ' is-current' if key in (cur or '') or any(k == cur for k, *_ in items) else ''
    return f'''<div class="nav-drop"><button class="nav-drop-btn{on}" type="button" aria-expanded="false">{label}</button><div class="nav-panel">{links}</div></div>'''

NAV_SHORT = dict(pid='P&amp;IDs into tag registers', gad='GA labels cleared, same file back', iso='The 3D model to a finished sheet', lidar='Every pipe, fitting and valve in a scan', equip='Vendor GAs to plant-ready models', carve='Models from plan and elevation')

def nav(root, cur):
    home = root or './'
    mods = [(k, h, n, NAV_SHORT[k]) for k, h, n, *_ in MODULES] + [('yours', '#yours', 'Yours?', 'The next module is the task you choose')]
    sol = [(k, f'phases/{k}/', p['title'], p['short']) for k, p in STAGES_ONLY.items()]
    sol += [(None, '', 'Project type', '')] + [(k, f'phases/{k}/', PHASES[k]['title'], PHASES[k]['short']) for k in PROJECT_TYPES]
    def link(h, t, k):
        c = ' class="is-current" aria-current="page"' if k == cur else ''
        return f'<a href="{root}{h}"{c}>{t}</a>'
    return f'''<header class="nav" id="nav">
  <div class="nav-inner wrap">
    <a class="nav-brand" href="{home}" aria-label="Cadmium — home">
      <img src="{root}cadmium-brand/icon/cadmium-icon.svg" alt="" width="30" height="30" />
      <b>Cadmium</b>
    </a>
    <nav class="nav-links" id="navLinks" aria-label="Main">
      <a class="nav-app-m" href="https://app.cadmium-ai.com"><svg class="nav-app-ic" viewBox="0 0 16 16" aria-hidden="true"><rect x="1.5" y="2.5" width="13" height="11" rx="1.5"/><path d="M1.5 5.5h13M6 5.5v8"/></svg>Sign in to Cadmium Studio</a>
      {drop('Modules', root, mods, 'x', cur)}
      {link('studio/', 'Studio', 'studio')}
      {drop('Project phases', root, sol, 'x', cur)}
      {link('security/', 'Security', 'security')}
      {link('company/', 'Company', 'company')}
    </nav>
    <div class="nav-actions">
      <button class="icon-btn nav-burger" id="navToggle" type="button" aria-label="Open menu" aria-expanded="false" aria-controls="navLinks">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>
      </button>
      <a class="btn btn--ghost btn--sm nav-app" href="https://app.cadmium-ai.com" title="Cadmium Studio: sign in"><svg class="nav-app-ic" viewBox="0 0 16 16" aria-hidden="true"><rect x="1.5" y="2.5" width="13" height="11" rx="1.5"/><path d="M1.5 5.5h13M6 5.5v8"/></svg><span class="nav-app-t">Sign in</span></a>
      <a class="btn btn--primary btn--sm" href="#contact">Start a pilot</a>
    </div>
  </div>
</header>'''

def footer(root):
    home = root or './'
    sol = ''.join(f'<a href="{root}phases/{k}/">{p["title"]}</a>' for k, p in PHASES.items())
    mods = ''.join(f'<a href="{root}{h}">{n}</a>' for k, h, n, *_ in MODULES)
    return f'''<footer class="footer footer--full">
  <div class="wrap">
    <div class="foot-grid">
      <div class="foot-brand">
        <a href="{home}" class="footer-brand" aria-label="Cadmium — home">
          <img src="{root}cadmium-brand/icon/cadmium-icon.svg" alt="" width="30" height="30" /><b>Cadmium</b>
        </a>
        <p>AI for engineering.</p>
      </div>
      <div><h4>Modules</h4>{mods}</div>
      <div><h4>Project phases</h4>{sol}</div>
      <div><h4>Company</h4><a href="{root}studio/">Cadmium Studio</a><a href="{root}teams/">Teams</a><a href="{root}security/">Security</a><a href="{root}company/">About</a><a href="https://app.cadmium-ai.com">Sign in to Cadmium Studio</a><a href="mailto:hello@cadmium-ai.com">hello@cadmium-ai.com</a><a href="{root}credits/">Photo credits</a></div>
    </div>
    <p class="footer-legal">&copy; <span id="year">2026</span> Cadmium &middot; cadmium-ai.com</p>
  </div>
</footer>'''

def head(title, desc, root, url):
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{title}</title>
<meta name="description" content="{desc}" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Fira+Sans:wght@300;400;500;600;700;800&family=Fira+Mono:wght@400;500;700&display=swap" rel="stylesheet" />
<link rel="stylesheet" href="{root}styles.css" />
<link rel="stylesheet" href="{root}site.css" />
<link rel="icon" href="{root}cadmium-brand/favicon/favicon.svg" type="image/svg+xml" />
<link rel="icon" href="{root}cadmium-brand/favicon/favicon.ico" sizes="any" />
<link rel="apple-touch-icon" href="{root}cadmium-brand/favicon/favicon-180.png" sizes="180x180" />
<meta name="color-scheme" content="light" />
<meta name="theme-color" content="#E9F1FB" />
<meta property="og:type" content="website" />
<meta property="og:url" content="https://cadmium-ai.com/{url}" />
<meta property="og:title" content="{title}" />
<meta property="og:description" content="{desc}" />
<meta property="og:image" content="https://cadmium-ai.com/cadmium-brand/icon/cadmium-icon-1024.png" />
<meta name="twitter:card" content="summary" />
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
'''

TRACKS = ['P&amp;IDs into line and valve lists', 'GA drawing cleanup', 'Isometrics from a 3D model', 'Lidar scans of an existing plant', 'Equipment models from vendor GAs', '3D from legacy drawings', 'A task of our own', 'Not sure yet']

def pilot(h2='Start your pilot.', lead='Cadmium Studio is live. We create accounts for your engineers, and they run it on drawings from one of your own past projects.'):
    opts = ''.join(f'<option>{t}</option>' for t in TRACKS)
    return f'''<section class="band band--cta" id="contact">
  <div class="wrap">
    <div class="cta-grid">
      <div class="stack">
        <p class="eyebrow">Pilot</p>
        <h2>{h2}</h2>
        <p class="lead">{lead}</p>
        <ol class="pilot-steps">
          <li><b>Get your accounts</b><span>Tell us who should have access. Each engineer gets an invitation by email.</span></li>
          <li><b>Sign in and upload</b><span>Upload P&amp;ID sheets, GA drawings, piping models or scans from a past project, and run the modules.</span></li>
          <li><b>Check the results</b><span>Your engineers compare each result with its source and with the work they issued.</span></li>
          <li><b>Review together</b><span>We go through the results with your team and agree what comes next.</span></li>
        </ol>
      </div>
      <form class="cta-form" id="contactForm" novalidate data-subject="Pilot request" data-default="" data-attach="">
        <div class="field"><label for="fName">Name</label><input id="fName" name="name" type="text" required placeholder="Jane Okoye" /></div>
        <div class="field"><label for="fCompany">Company</label><input id="fCompany" name="company" type="text" placeholder="Acme Engineering" /></div>
        <div class="field"><label for="fEmail">Work email</label><input id="fEmail" name="email" type="email" required placeholder="you@company.com" /></div>
        <div class="field"><label for="fTrack">Where would you start?</label>
          <select id="fTrack" name="track">{opts}</select></div>
        <div class="field"><label for="fNotes">About the project</label><textarea id="fNotes" name="notes" rows="3" placeholder="Refinery revamp: 40 P&amp;ID sheets, a lidar scan of the pipe rack, modelled in Plant 3D."></textarea></div>
        <button class="btn btn--primary" type="submit">Request a pilot</button>
        <p class="form-note" id="formNote">Opens your mail client addressed to <a href="mailto:hello@cadmium-ai.com" id="formMailLink">hello@cadmium-ai.com</a>.</p>
      </form>
    </div>
  </div>
</section>'''

LIGHTBOX = '''<div class="lightbox" id="lightbox" role="dialog" aria-modal="true" aria-label="Enlarged picture">
  <button class="lightbox-close" id="lightboxClose" type="button">Close &#10005;</button>
  <img id="lightboxImg" src="" alt="" />
</div>'''

def page(path, title, desc, cur, body, scripts='', closing=None):
    root = '../' * (path.count('/') + 1) if path else ''
    url = path + '/' if path else ''
    html = (head(title, desc, root, url) + nav(root, cur) + '\n<main id="main">\n' + body.replace('{R}', root) + '\n' + pilot(**(closing or {})) + '\n</main>\n' + footer(root) + '\n' + LIGHTBOX
            + f'\n<script src="{root}script.js"></script>\n<script src="{root}demos/motion.js"></script>\n<script src="{root}demos/mocks.js"></script>\n<script src="{root}demos/media.js"></script>\n' + scripts.replace('{R}', root) + '\n</body>\n</html>\n')
    os.makedirs(path or '.', exist_ok=True)
    open(os.path.join(path, 'index.html'), 'w').write(html)

# ── media helpers ───────────────────────────────────────────────────────
def shot(src, label, right, alt, cls='', zoom=True, cap=''):
    z = ' zoomable" tabindex="0' if zoom else ''
    c = f'<p class="vp-cap">{cap}</p>' if cap else ''
    return f'<figure class="viewport {cls}{z}"><figcaption class="vp-label"><b>{label}</b><span>{right}</span></figcaption><img class="vp-media" src="{R}assets/{src}" alt="{alt}" loading="lazy" /></figure>{c}'

def clip(name, label, right, alt, cap=''):
    c = f'<p class="vp-cap">{cap}</p>' if cap else ''
    return f'<figure class="viewport viewport--clip"><figcaption class="vp-label"><b>{label}</b><span>{right}</span></figcaption><video data-auto preload="none" muted loop playsinline poster="{R}assets/product/{name}-poster.jpg" aria-label="{alt}"><source src="{R}assets/product/{name}.mp4" type="video/mp4" /></video></figure>{c}'

KNOB = '<span class="ba-knob" aria-hidden="true"><svg viewBox="0 0 20 20"><path d="M7 5 2 10l5 5M13 5l5 5-5 5"/></svg></span>'
def bare(name, alt, kind='dark', poster=True):
    po = f' poster="{R}assets/product/{name}-poster.jpg"' if poster else ''
    return f'<figure class="clip-bare clip-bare--{kind}"><video data-auto preload="none" muted loop playsinline{po} aria-label="{alt}"><source src="{R}assets/product/{name}.mp4" type="video/mp4" /></video></figure>'

def ba(before, after, lt, rt, label, right, alt_b, alt_a, start=50, dark=False, cap='', bare_frame=False):
    c = f'<p class="vp-cap">{cap}</p>' if cap else ''
    if bare_frame:
        return f'''<figure class="ba-card"><div class="ba"><img src="{R}assets/{before}" alt="{alt_b}" loading="lazy" /><img src="{R}assets/{after}" alt="{alt_a}" loading="lazy" />
        <span class="ba-tag ba-tag--l">{lt}</span><span class="ba-tag ba-tag--r">{rt}</span>
        <input type="range" min="0" max="100" step="0.5" value="{start}" aria-label="Slide to compare {lt.lower()} with {rt}" />{KNOB}</div></figure>{c}'''
    return f'''<figure class="viewport"><figcaption class="vp-label"><b>{label}</b><span>{right}</span></figcaption>
      <div class="ba{' ba--dark' if dark else ''}"><img src="{R}assets/{before}" alt="{alt_b}" loading="lazy" /><img src="{R}assets/{after}" alt="{alt_a}" loading="lazy" />
        <span class="ba-tag ba-tag--l">{lt}</span><span class="ba-tag ba-tag--r">{rt}</span>
        <input type="range" min="0" max="100" step="0.5" value="{start}" aria-label="Slide to compare {lt.lower()} with {rt}" />{KNOB}</div></figure>{c}'''

def rows_table(rows, head=('Task', 'Today', 'With Cadmium')):
    body = ''.join(f'<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>' for a, b, c in rows)
    return f'<div class="table-wrap"><table class="ltable"><thead><tr><th>{head[0]}</th><th>{head[1]}</th><th>{head[2]}</th></tr></thead><tbody>{body}</tbody></table></div>'

def proof_light(items):
    outs = ''.join(f'<div class="pf"><b>{a}</b><span>{b}</span></div>' for a, b in items)
    return f'<section class="proof proof--light"><div class="wrap proof-row proof-row--{len(items)}">{outs}</div></section>'

def sub_hero(photo, eyebrow, h1, lead, media, actions=None):
    acts = actions if actions is not None else '<a class="btn btn--on-dark" href="#contact">Start a pilot</a><a class="btn btn--line-dark" href="https://app.cadmium-ai.com">Open Cadmium Studio</a>'
    return f'''<section class="sub-hero has-photo" style="background-image:url('{R}assets/photos/{photo}.jpg')"><div class="wrap">
    <div class="sub-grid">
      <div>
        <p class="eyebrow">{eyebrow}</p>
        <h1>{h1}</h1>
        <p class="lead">{lead}</p>
        <div class="hq-actions">{acts}</div>
      </div>
      <div>{media}</div>
    </div>
  </div></section>'''

def mod_cards(skip=None):
    cards = ''
    for k, h, n, kind, line, io, pic, light in MODULES:
        if k == skip:
            continue
        cards += f'''<a class="mod" href="{R}{h}"><div class="mod-pic{' mod-pic--light' if light else ''}"><img src="{R}assets/{pic}" alt="" loading="lazy" /></div>
        <div class="mod-body"><span class="mod-k">{kind}</span><h3>{n}</h3><p>{line}</p><span class="mod-io">{io}</span></div></a>'''
    yours_href = '#yours' if skip is None else f'{R}#yours'
    cards += f'''<a class="mod mod--yours" href="{yours_href}"><span class="mod-plus" aria-hidden="true">+</span>
        <div class="mod-body"><span class="mod-k">Your module</span><h3>Yours?</h3><p>A task your teams still do by hand on every project can become the next module.</p></div><span class="mod-io">Your files in &middot; your result out</span></a>'''
    return f'<div class="mods">{cards}</div>'

# ── files in, files out ─────────────────────────────────────────────────
ICONS = json.load(open('tools/file_icons.json'))
def chips(s, out=False):
    def one(x):
        name = x.replace('&nbsp;', ' ')
        if name in ICONS:
            return f'<svg class="fi" viewBox="0 0 40 50" role="img" aria-label="{name}">{ICONS[name]}</svg>'
        return f'<span class="fmt{" fmt--out" if out else ""}">{x}</span>'
    return '<span class="fset">' + ''.join(one(x) for x in s.split()) + '</span>'
ARROW = '<svg class="farrow" viewBox="0 0 64 16" aria-hidden="true"><path d="M0 8h58M51 2l7 6-7 6"/></svg>'
FILES = [
 ('pid', 'PDF DWG', 'XLSX CSV', 'Excel'),
 ('gad', 'DGN DWG DXF', 'DGN DWG DXF PDF', 'MicroStation, AutoCAD'),
 ('iso', 'DWG PCF IDF DXF IGES STEP', 'DWG DXF PDF', 'AutoCAD'),
 ('lidar', 'E57 RCS LAS LAZ PTS COPC', 'LAS LAZ', 'QGIS, CloudCompare, ArcGIS Pro, FME'),
 ('equip', 'PDF DWG', 'Plant&nbsp;3D E3D S3D STEP IGES', 'Your design tool'),
]
def files_table():
    rows = ''.join(f'<tr><td><span class="mod-k">{MOD[k][3]}</span>{MOD[k][2]}</td><td>{chips(a)}</td><td class="farrow-td">{ARROW}</td><td>{chips(b, True)}</td><td>{c}</td></tr>' for k, a, b, c in FILES)
    return f'<div class="table-wrap"><table class="ltable ltable--files"><thead><tr><th>Module</th><th>You upload</th><th></th><th>You download</th><th>Opens in</th></tr></thead><tbody>{rows}</tbody></table></div>'

FILES_BAND = f'''<section class="band" id="files">
  <div class="wrap">
    <p class="eyebrow">Your existing workflow</p>
    <h2>Upload the files you already have. Download the files you already issue.</h2>
    <p class="lead lead--wide">Cadmium takes the files your CAD tools already produce and returns the formats your teams already issue. Plant 3D, AutoCAD, MicroStation and Excel stay as they are.</p>
    {files_table()}
    <div class="notes3">
      <div><b>The same file comes back</b><span>A GA drawing returns as the DGN or DWG you uploaded, with only its annotation changed.</span></div>
      <div><b>Your title block and standards</b><span>Isometrics are drawn on your own template, to your drafting standards.</span></div>
      <div><b>Registers as a workbook</b><span>The line list and the valve, instrument and equipment lists download as one Excel file, or as CSV.</span></div>
    </div>
  </div>
</section>'''

# ── home ────────────────────────────────────────────────────────────────
# A small animated picture of each phase's work.
VIG = {
 # A process flow diagram being sketched, then flow through it.
 'feed': """<svg viewBox="0 0 180 96"><g class="d l">
   <rect style="--d:0s" pathLength="1" x="12" y="36" width="22" height="42" rx="10"/>
   <circle style="--d:.9s" pathLength="1" cx="62" cy="60" r="8"/>
   <circle style="--d:1.5s" pathLength="1" cx="98" cy="60" r="10"/>
   <path style="--d:1.7s" pathLength="1" d="M88 60l5-6 5 12 5-12 5 6"/>
   <rect style="--d:2.2s" pathLength="1" x="130" y="12" width="18" height="72" rx="9"/>
   <path style="--d:2.6s" pathLength="1" d="M130 28h18M130 40h18M130 52h18M130 64h18"/></g>
   <g class="d s"><path style="--d:.6s" pathLength="1" d="M34 60h20"/><path style="--d:1.2s" pathLength="1" d="M70 60h18"/><path style="--d:1.9s" pathLength="1" d="M108 60h22"/><path style="--d:2.9s" pathLength="1" d="M148 22h24M166 17l6 5-6 5"/><path style="--d:3s" pathLength="1" d="M148 74h24M166 69l6 5-6 5"/></g></svg>""",
 # An isometric sheet drawing itself: frame, line, dimensions, callouts, title block.
 'detailed': """<svg viewBox="0 0 180 96"><g class="d l"><rect style="--d:0s" pathLength="1" x="8" y="6" width="164" height="84"/><path style="--d:.3s" pathLength="1" d="M120 90V70h52M120 78h52M146 70v20"/></g>
   <g class="d s"><path style="--d:.7s;--t:1s" pathLength="1" d="M20 72 56 52V26l36 21 26-15"/></g>
   <g class="d r"><path style="--d:1.8s" pathLength="1" d="M14 64 50 44M50 40l4 3M12 61l4 3"/><path style="--d:2.2s" pathLength="1" d="M62 18l30 17M60 21l3-5M90 38l3-5"/></g>
   <g class="p"><circle style="--d:2.7s" cx="30" cy="48" r="5"/><circle style="--d:2.9s" cx="44" cy="30" r="5"/><circle style="--d:3.1s" cx="106" cy="52" r="5"/></g></svg>""",
 # A purchase order is ticked off, and the truck leaves with the pipe.
 'procurement': """<svg viewBox="0 0 180 96"><path class="road" d="M0 88H180"/>
   <g class="truck"><rect class="bed" x="62" y="56" width="66" height="8"/><rect class="pipe" x="64" y="48" width="62" height="7" rx="3.5"/><rect class="pipe" x="66" y="41" width="58" height="7" rx="3.5"/><path class="cab" d="M130 64V44h16l10 11v9z"/><path class="glass" d="M135 48h9l6 7h-15z"/><circle class="wh" cx="76" cy="72" r="7"/><circle class="wh" cx="116" cy="72" r="7"/><circle class="wh" cx="146" cy="72" r="7"/></g>
   <g class="l solid"><rect x="8" y="8" width="44" height="66" rx="2"/></g>
   <g class="rows"><rect style="--d:.2s" x="14" y="17" width="32" height="4"/><rect style="--d:.6s" x="14" y="28" width="32" height="4"/><rect style="--d:1s" x="14" y="39" width="32" height="4"/><rect style="--d:1.4s" x="14" y="50" width="32" height="4"/></g>
   <text class="po" x="30" y="68" text-anchor="middle">PO</text>
</svg>""",
 # A tower crane sets a pipe spool on the rack.
 'construction': """<svg viewBox="0 0 180 96"><g class="rack"><path d="M104 92V62M172 92V62M100 62h76M100 74h76M126 92V62M150 92V62"/></g>
   <g class="crane"><path d="M34 92V10M26 92h16M12 14h156M12 14v6M34 6l-20 8M34 6l60 8"/><rect x="8" y="20" width="12" height="9"/></g>
   <g class="tr"><rect class="trolley" x="54" y="13" width="12" height="4"/><rect class="cable" x="59.4" y="17" width="1.2" height="20"/>
   <g class="load"><path d="M46 44h28v10"/><path class="hook" d="M60 37l-10 7M60 37l10 7"/></g></g></svg>""",
}

def lifecycle():
    btns = ''.join(f'''<button type="button" class="lc-node" role="tab" data-phase="{k}" id="lc-{k}" aria-selected="false" aria-controls="lcPanel">
          <span class="lc-vig" aria-hidden="true">{VIG[k]}</span><i>{i+1:02d}</i><b>{p["n"]}</b></button>''' for i, (k, p) in enumerate(STAGES_ONLY.items()))
    panels = ''
    for k, p in STAGES_ONLY.items():
        n1, h1, pic = mod_link(p['module'])
        rows = ''.join(f'<li>{r[0]}</li>' for r in p['rows'])
        more = ''
        if p.get('module2'):
            n2, h2, _ = mod_link(p['module2'])
            more = f'<a class="lc-more" href="{h2}">{n2} &rarr;</a>'
        out = ''.join(f'<div class="lc-out"><b>{a}</b><span>{b}</span></div>' for a, b in p['outcomes'])
        panels += f'''<div class="lc-panel" data-panel="{k}" hidden>
          <div class="lc-col"><h3>{p["title"]}</h3><p>{p["lost"]}</p><a class="btn btn--primary btn--sm" href="phases/{k}/">See this phase</a></div>
          <div class="lc-col"><h4>Deliverables</h4><ul>{rows}</ul></div>
          <div class="lc-col"><h4>Results</h4>{out}</div>
          <div class="lc-col"><h4>Modules used</h4><a class="lc-shot" href="{h1}"><img src="assets/{pic}" alt="" loading="lazy" /><span>{n1} &rarr;</span></a>{more}</div>
        </div>'''
    bgs = ''.join(f'<img class="lc-bg" data-bg="{k}" src="assets/photos/{PHOTO_OF[k]}.jpg" alt="" decoding="async" />' for k in STAGES_ONLY)
    return f'''<section class="band" id="lifecycle">
  <div class="wrap">
    <p class="eyebrow">Across the project</p>
    <h2>From FEED to the workface.</h2>
    <p class="lead lead--wide">Pick a phase to see the deliverables, where the hours go, and which modules take them off your team.</p>
    <div class="lc" id="lc" data-inview>
      <div class="lc-line" role="tablist" aria-label="Project phases">{btns}</div>
      <div id="lcPanel" class="lc-panels" role="tabpanel"><div class="lc-bgs" aria-hidden="true">{bgs}</div>{panels}</div>
    </div>
    <p class="lc-note">The same phases apply to any project: <a href="phases/greenfield/">greenfield new builds &rarr;</a> &ensp; <a href="phases/brownfield/">brownfield and revamps &rarr;</a></p>
  </div>
</section>'''

HOURS = f'''<section class="band" id="hours">
  <div class="wrap">
    <p class="eyebrow">Where the hours go</p>
    <h2>A project is built from documents that are still redrawn and retyped by hand.</h2>
    <div class="steps hours">
      <div class="step"><h3>P&amp;IDs</h3><p>Line lists, valve lists and instrument indexes are typed out sheet by sheet, and re-checked every time a revision lands.</p></div>
      <div class="step"><h3>GA drawings</h3><p>Labels come out of the design tool piled on each other and on the piping. A drafter drags them clear one at a time.</p></div>
      <div class="step"><h3>Isometrics</h3><p>Generated isometrics are cleaned up by hand, and cleaned up again after every model change.</p></div>
      <div class="step"><h3>Lidar scans</h3><p>A scan of an existing plant is millions of points with no names. Someone has to pick out each pipe, fitting and valve.</p></div>
    </div>
    <div class="field-grid">
      <figure class="fg-a"><img src="assets/photos/insulation-crew.jpg" alt="Two workers in hard hats fabricating pipe insulation on a table at a process plant, pipework and steel behind them." loading="lazy" /></figure>
      <figure class="fg-b"><img src="assets/photos/welder-mask.jpg" alt="A welder in a mask running a TIG weld on a small-bore pipe spool." loading="lazy" /></figure>
      <figure class="fg-c"><img src="assets/photos/pipeline-trench.jpg" alt="Large-diameter coated pipeline strung along an open trench through woodland." loading="lazy" /></figure>
    </div>
    <p class="vp-cap">Every issued sheet is used on site. Crews cut, fit and weld from what engineering issues, so a wrong or late drawing costs you there.</p>
  </div>
</section>'''

MODS_BAND = f'''<section class="band band--alt" id="modules">
  <div class="wrap">
    <p class="eyebrow">The modules</p>
    <h2>Each task is a module in Cadmium Studio.</h2>
    <p class="lead lead--wide">An engineer uploads a file your project already produces, runs the module, checks the result and downloads it in the format your team works in.</p>
    {mod_cards()}
  </div>
</section>'''

WALK = [
 ('pid', 'P&amp;IDs', 'From a P&amp;ID set to the tag registers.',
  'Upload the set as one PDF or as DWG files. Cadmium reads every sheet, finds the line numbers, valves, instruments and equipment, works out which line each item sits on, and follows each line to where it starts and ends.',
  [('34 sheets', 'read in about 2 minutes'), ('4 registers', 'in one Excel workbook'), ('98%', 'tag accuracy on clean P&amp;IDs')],
  lambda: bare('pnid', 'A P&amp;ID set is read sheet by sheet: lines traced in colour and tags boxed, then the line list fills in beside the drawing.'),
  'pid/', 'See P&amp;ID tag extraction'),
 ('gad', 'GA drawings', 'GA drawings, annotated and ready to issue.',
  'A GA exported from the design tool arrives with hundreds of labels piled on each other and on the piping. Cadmium moves them clear, removes the duplicates and chains the dimensions, and returns the drawing in its own format.',
  [('About 10 s', 'a sheet, including the preview'), ('DGN in, DGN out', 'only the annotation changes'), ('1:1 PDF', 'with your line weights')],
  lambda: ba('product/gad-before.jpg', 'product/gad-after.jpg', 'As exported', 'Cadmium', 'GA drawing cleanup', 'Drag to compare', 'Part of a GA drawing as exported from the design tool, with line labels stacked on each other and on the piping.', 'The same part of the drawing after Cadmium: every label readable, each with a leader to its pipe.', bare_frame=True),
  'gad/', 'See GA drawing cleanup'),
 ('iso', 'Isometrics', 'Stop redrawing your isometrics.',
  'A project needs hundreds of isometrics, and each one takes hours to clean up after it comes out of AutoCAD. Cadmium takes the 3D piping model to a finished, annotated isometric on your title block, with the bill of materials.',
  [('95%', 'less manual rework per isometric'), ('10 min', 'a sheet, including engineer review'), ('Native DWG', 'real CAD entities, editable')],
  lambda: bare('iso', 'A 3D piping model turns into its centreline, then into a finished isometric with dimensions, tags and callouts.', 'paper'),
  'isometrics/', 'See piping isometrics'),
 ('lidar', 'Lidar scans', 'A lidar scan with every pipe, fitting and valve named.',
  'A scan of an existing plant arrives as millions of unlabelled points. Cadmium separates the piping from the floor, structure and handrails, and names each part: pipe, elbow, tee, reducer, flanged joint, support and valve.',
  [('3D segmentation', 'piping apart from steel and floor'), ('Every valve', 'with its type, size and stem direction'), ('Measured', 'between any two points you pick')],
  lambda: bare('lidar', 'A lidar scan of a pipe skid, coloured by part. Valves are clicked one by one and each gets a card with its type, size and operator, then the scan opens in Cadmium Studio with the counts.'),
  'lidar/', 'See lidar tagging'),
]
def walk():
    bar = ''.join(f'<a href="#w-{k}"><i>{i+1:02d}</i>{t}</a>' for i, (k, t, *_) in enumerate(WALK))
    steps = ''
    for i, (k, t, h, p, facts, media, href, cta) in enumerate(WALK):
        fx = ''.join(f'<div><b>{a}</b><span>{b}</span></div>' for a, b in facts)
        light = ' walk-step--light' if k in ('gad', 'iso') else ''
        steps += f'''<article class="walk-step{' flip' if i % 2 else ''}{light}" id="w-{k}">
        <div class="walk-copy"><span class="walk-k">Module {i+1} &middot; {MOD[k][2]}</span><h3>{h}</h3><p>{p}</p><div class="walk-facts">{fx}</div><a href="{href}">{cta} &rarr;</a></div>
        <div>{media()}</div>
      </article>'''
    return f'''<section class="walk walk--dark" id="walk">
  <div class="wrap"><p class="eyebrow">See them run</p><h2>Four modules, on real drawings and scans.</h2></div>
  <nav class="walk-bar" aria-label="Modules"><div class="wrap">{bar}</div></nav>
  <div class="wrap">{steps}</div>
</section>'''

STUDIO_BAND = f'''<section class="band band--dark has-flow" id="studio" data-flow>
  <div class="wrap studio-grid">
    <div>
      <p class="eyebrow">Cadmium Studio</p>
      <h2>Nothing to install. It opens in the browser, even on your phone.</h2>
      <p class="lead">Cadmium Studio is a web address. An engineer uploads a file, runs a module, checks the result against the source, adjusts it and downloads it.</p>
      <div class="trust-grid">
        <div><b>Results you can edit</b><span>Move, retype or delete labels, dimensions and balloons before download.</span></div>
        <div><b>Native files out</b><span>DWG, DXF, DGN, PDF and Excel, for AutoCAD, MicroStation and Excel.</span></div>
        <div><b>Tablet and phone</b><span>The same drawings and registers open on site, with no CAD licence.</span></div>
        <div><b>The engineer signs off</b><span>Cadmium prepares the work. A qualified engineer signs off each result.</span></div>
      </div>
      <div class="hq-actions" style="margin-top:28px"><a class="btn btn--on-dark btn--sm" href="studio/">Tour Cadmium Studio</a><a class="btn btn--line-dark btn--sm" href="https://app.cadmium-ai.com">Sign in</a></div>
    </div>
    <div class="devices" aria-label="Cadmium Studio on a desktop, a tablet and a phone">
      <div class="dv-desk"><img src="assets/product/studio-3d.jpg" width="1800" height="1125" alt="Cadmium Studio in a desktop browser, showing a 3D piping model with its properties." loading="lazy" /></div>
      <div class="dv-tab"><img src="assets/product/studio-tablet.jpg" width="1800" height="1252" alt="The same project on a tablet." loading="lazy" /></div>
      <div class="dv-phone"><img src="assets/product/studio-phone.jpg" width="900" height="1948" alt="A line list on a phone." loading="lazy" /></div>
    </div>
  </div>
</section>'''

YOURS_BAND = f'''<section class="band band--alt" id="yours">
  <div class="wrap yours-grid">
    <div>
      <p class="eyebrow">Module 5 &middot; Yours?</p>
      <h2>The next module is the task you choose.</h2>
      <p class="lead">Each module started as a task engineers repeat by hand on every project. If your teams have another, we build a module for it and add it to your workspace.</p>
      <h4 class="mod-k" style="margin-top:24px">A good candidate</h4>
      <ul class="ticks">
        <li>Is done by hand many times on every project</li>
        <li>Follows your standards, or rules a drafter could explain</li>
        <li>Starts from files you already have</li>
        <li>Gives a result an engineer can check against the source</li>
      </ul>
    </div>
    <div class="steps steps--5" style="margin-top:6px">
      <div class="step"><h3>Choose</h3><p>Your lead engineer names the task and shows what a finished result looks like.</p></div>
      <div class="step"><h3>Samples</h3><p>You share a few inputs, with the results your team issued from them.</p></div>
      <div class="step"><h3>Build</h3><p>We build the module and run it on those samples until its output matches yours.</p></div>
      <div class="step"><h3>Review</h3><p>Your engineers run it on new files and check the results against their own work.</p></div>
      <div class="step"><h3>Use</h3><p>The module appears in Cadmium Studio beside the others.</p></div>
    </div>
  </div>
</section>'''

SEC_BAND = '''<section class="band band--dark has-flow" id="trust" data-flow>
  <div class="wrap">
    <p class="eyebrow">Deployment and security</p>
    <h2>Cadmium Cloud, or your own infrastructure.</h2>
    <div class="trust-grid">
      <div><b>Cadmium Cloud</b><span>hosted in India, nothing to install</span></div>
      <div><b>Your cloud</b><span>your AWS, Azure or Google Cloud account</span></div>
      <div><b>Your data centre</b><span>on a server inside your network, offline</span></div>
      <div><b>No third-party AI</b><span>drawings never go to an outside AI service</span></div>
    </div>
    <a class="btn btn--line-dark btn--sm" href="security/" style="margin-top:22px">Read about security</a>
  </div>
</section>'''

PF = lambda b, s, viz: f'<div class="pf"><b>{b}</b><span>{s}</span>{viz}</div>'
BARS = lambda a, w: f'<div class="pf-viz"><em>{a}</em><i><u style="--w:100%" class="slow"></u></i><em>Cadmium</em><i><u style="--w:{w}%"></u></i></div>'
home = f'''<section class="hq hq--photo" id="top">
  <div class="hq-photo" aria-hidden="true"></div>
  <div class="wrap hq-copy">
    <div>
      <p class="eyebrow">AI for engineering</p>
      <h1>Engineering deliverables, without the rework.</h1>
      <p class="lead">Cadmium reads P&amp;IDs, GA drawings, 3D piping models and lidar scans, and produces the registers, sheets and labelled scans your engineers would otherwise prepare by hand. They review the result.</p>
      <div class="hq-actions">
        <a class="btn btn--on-dark" href="#contact">Start a pilot</a>
        <a class="btn btn--line-dark" href="#modules">See the modules</a>
      </div>
    </div>
  </div>
<div class="proof proof--over" aria-label="Results"><div class="wrap proof-row">
  {PF('<span class="count" data-to="34">34</span> sheets', 'of P&amp;IDs read into four registers in about 2 minutes', BARS('By hand', 3))}
  {PF('~<span class="count" data-to="10">10</span> s', 'to clear every label on a GA sheet', BARS('Drafter', 4))}
  {PF('<span class="count" data-to="95">95</span>%', 'less manual rework per isometric', BARS('Manual', 5))}
  {PF('Every valve', 'named in a lidar scan, with its type and size', '<div class="pf-viz pf-file"><code>Globe valve &middot; NPS 2&frac12;</code><code>Elbow &middot; Tee &middot; Flange</code></div>')}
</div></div>
</section>

{HOURS}
{MODS_BAND}
{walk()}
{STUDIO_BAND}
{FILES_BAND}
{YOURS_BAND}
{lifecycle()}
{SEC_BAND}'''
page('', 'Cadmium — AI for engineering',
     'Cadmium reads P&amp;IDs, GA drawings, 3D piping models and lidar scans, and produces the registers, sheets and labelled scans engineers would otherwise prepare by hand.', 'home', home,
     '''<script>
  (function () { var h = location.hash.slice(1);
    if (['problem', 'compare', 'product', 'viewer', 'savings'].indexOf(h) >= 0) location.replace('isometrics/#' + h); })();
</script>
<script src="demos/home.js"></script>''')

# ── project phases ──────────────────────────────────────────────────────
for k, p in PHASES.items():
    n1, h1, _ = mod_link(p['module'])
    also2 = ''
    if p.get('module2'):
        n2, h2, _ = mod_link(p['module2'])
        also2 = f' &ensp; <a href="{R}{h2}">{n2} &rarr;</a>'
    others = ''.join(f'<a href="{R}phases/{o}/" class="{"on" if o == k else ""}">{phase_icon(o)}{q["n"]}</a>' for o, q in (STAGES_ONLY if k not in PROJECT_TYPES else {t: PHASES[t] for t in PROJECT_TYPES}).items())
    if p['media']:
        src, lab, right = p['media']
        media = shot(src, lab, right, '')
    else:
        media = f'<div data-mock="equip" data-root="{R}"></div>'
    body = f'''<section class="sub-hero has-photo" style="background-image:url('{R}assets/photos/{PHOTO_OF[k]}.jpg')"><div class="wrap">
    <nav class="phase-rail" aria-label="{'Project types' if k in PROJECT_TYPES else 'Project phases'}">{others}</nav>
    <div class="sub-grid">
      <div>
        <p class="eyebrow">{'Project type' if k in PROJECT_TYPES else p["title"]}</p>
        <h1>{p["h1"]}</h1>
        <p class="lead">{p["lead"]}</p>
        <div class="hq-actions"><a class="btn btn--on-dark" href="#contact">Start a pilot</a><a class="btn btn--line-dark" href="{R}{h1}">See {n1}</a></div>
      </div>
      <div>{media}</div>
    </div>
  </div></section>
  {proof_light(p["outcomes"])}
  <section class="band"><div class="wrap">
    <p class="eyebrow">Deliverables</p>
    <h2>What changes on the job.</h2>
    {rows_table(p["rows"], ('Deliverable', 'Today', 'With Cadmium'))}
    <p class="also">Modules used in this phase: <a href="{R}{h1}">{n1} &rarr;</a>{also2}</p>
  </div></section>'''
    title = re.sub('<[^>]+>', '', p['title'])
    page(f'phases/{k}', f'{title} — Cadmium', p['lead'], k, body)

# ── Cadmium Studio ──────────────────────────────────────────────────────
STUDIO_SHOTS = [('pnid', 'P&amp;ID registers', 'product/studio-pnid.jpg', 'Feed preparation P&amp;ID', 'Line list beside the sheet'),
                ('gad', 'GA drawing', 'product/studio-gad.jpg', 'GA-PLAN-06', 'Cleaned, ready to download'),
                ('iso', 'Isometric', 'product/studio-iso.jpg', 'DM water section', 'Isometric on the title block'),
                ('3d', '3D model', 'product/studio-3d.jpg', 'Carbonation system piping', 'The model the isometrics come from')]
tabs = ''.join(f'<button type="button" role="tab" data-shot="{k}" aria-selected="{"true" if i == 0 else "false"}" class="{"on" if i == 0 else ""}">{t}</button>' for i, (k, t, *_) in enumerate(STUDIO_SHOTS))
pics = ''.join(f'<div data-pic="{k}"{"" if i == 0 else " hidden"}>{shot(src, lab, right, "Cadmium Studio: " + t)}</div>' for i, (k, t, src, lab, right) in enumerate(STUDIO_SHOTS))
studio = f'''{sub_hero('pipeline-joints', 'Cadmium Studio', 'Nothing to install. It opens in the browser.',
  'Cadmium Studio is where every module runs. An engineer uploads a file, runs a module, checks the result against the source, adjusts it and downloads it, from a desktop, a tablet or a phone.',
  shot('product/studio-3d.jpg', 'app.cadmium-ai.com', 'Cadmium Studio', 'Cadmium Studio in the browser: a project explorer, a 3D piping model and its properties.', zoom=True),
  '<a class="btn btn--on-dark" href="https://app.cadmium-ai.com">Open Cadmium Studio</a><a class="btn btn--line-dark" href="#contact">Start a pilot</a>')}
  {proof_light([('Results you can edit', 'labels, dimensions and balloons, before download'), ('Native files out', 'DWG, DXF, DGN, PDF and Excel'), ('Tablet and phone', 'no CAD licence on site'), ('The engineer signs off', 'every register, sheet and scan')])}
  <section class="band"><div class="wrap">
    <p class="eyebrow">Upload, check, download</p>
    <h2>Every module, in one place.</h2>
    <p class="lead lead--wide">Inputs on one side, outputs on the other, and the source a click away. Select a row in a register and the drawing opens at that tag.</p>
    <div data-shots><div class="shot-tabs" role="tablist" aria-label="Screens">{tabs}</div>{pics}</div>
  </div></section>
  <section class="band band--alt"><div class="wrap">
    <p class="eyebrow">Results you can edit</p>
    <h2>Adjust it before you issue it.</h2>
    <div class="walk-step" style="border:0;padding-block:20px 0">
      <div class="walk-copy"><p>Cadmium prepares the result. Your engineer still has the last word: a label dragged somewhere else keeps its leader, and the change is kept as a manual edit when the sheet is printed for issue.</p>
        <ul><li>Move, retype or delete labels, dimensions and balloons</li><li>Compare the result with its source, side by side</li><li>Download the same DGN or DWG you uploaded, plus a 1:1 PDF</li></ul></div>
      <div>{shot('product/gad-edit.jpg', 'GA-PLAN-06', 'Label moved &middot; saved as a manual edit', 'A GA drawing open in Cadmium Studio with a label being moved by hand.')}</div>
    </div>
  </div></section>
  <section class="band band--dark"><div class="wrap studio-grid">
    <div>
      <p class="eyebrow">On site</p>
      <h2>The same drawings, on a tablet or a phone.</h2>
      <p class="lead">Studio is a web page, so the sheets and registers open wherever someone has a browser. Nobody on site needs a CAD licence to read the current drawing.</p>
    </div>
    <div class="devices" style="padding:0 0 0 18%">
      <div class="dv-desk" style="border-radius:16px;border:8px solid #1b2232"><img src="{R}assets/product/studio-tablet.jpg" width="1800" height="1252" alt="Cadmium Studio on a tablet." loading="lazy" /></div>
      <div class="dv-phone" style="left:0;bottom:-6%;width:27%"><img src="{R}assets/product/studio-phone.jpg" width="900" height="1948" alt="A line list in Cadmium Studio on a phone." loading="lazy" /></div>
    </div>
  </div></section>
  <section class="band"><div class="wrap yours-grid">
    <div>
      <p class="eyebrow">Sharing</p>
      <h2>A private workspace for each engineer.</h2>
      <p class="lead">A new project is visible only to the engineer who created it. To show the work, or to work on it with colleagues, the owner shares the project.</p>
      <div class="levels" style="grid-template-columns:1fr;gap:12px">
        <div class="level"><div class="avs"><i>RM</i></div><h3>Only you</h3><p>Every new project starts private.</p></div>
        <div class="level"><div class="avs"><i>RM</i><i>AR</i><i>VS</i></div><h3>Chosen colleagues</h3><p>The owner adds people by name and chooses who can view and who can edit.</p></div>
        <div class="level"><div class="avs"><i>RM</i><i>AR</i><i>VS</i><i>SI</i><i>AN</i><i>+40</i></div><h3>Your whole organisation</h3><p>The owner lets everyone in the organisation view, or everyone edit.</p></div>
      </div>
    </div>
    <div>{shot('product/share.jpg', 'Share project', 'Unit 300 &middot; Demo plant', 'The share dialog in Cadmium Studio, with the organisation set to view and two colleagues added by name.')}</div>
  </div></section>
  {FILES_BAND.replace('band" id="files"', 'band band--alt" id="files"', 1).replace('src="assets/', 'src="{R}assets/')}
  <section class="band"><div class="wrap">
    <p class="eyebrow">Modules</p>
    <h2>What runs in Studio today.</h2>
    {mod_cards(skip='none')}
  </div></section>'''
page('studio', 'Cadmium Studio — Cadmium', 'Cadmium Studio runs in the browser: upload a P&amp;ID, GA drawing, piping model or lidar scan, check the result against its source, edit it and download native files.', 'studio', studio,
     closing=dict(h2='Get accounts for your engineers.'))

# The platform page became the Studio page.
os.makedirs('platform', exist_ok=True)
open('platform/index.html', 'w').write('<!DOCTYPE html><meta charset="utf-8"><title>Moved</title><link rel="canonical" href="/studio/"><meta http-equiv="refresh" content="0; url=../studio/"><a href="../studio/">This page has moved.</a>\n')

# ── lidar tagging ───────────────────────────────────────────────────────
PARTS = [('Pipe', '#3b82f6'), ('Elbow', '#22d3ee'), ('Tee / branch', '#a3e635'), ('Reducer', '#f59e0b'), ('Flanged joint', '#f97316'), ('Support', '#a78bfa'),
         ('Valve, actuated', '#ef4444'), ('Valve, handwheel', '#ec4899'), ('Valve, lever', '#facc15'), ('Valve, no operator', '#10b981'), ('Floor', '#64748b'), ('Structure', '#94a3b8'), ('Handrail', '#cbd5e1')]
parts = ''.join(f'<span style="--c:{c}">{n}</span>' for n, c in PARTS)
lidar = f'''{sub_hero('refinery-dusk', 'Lidar tagging', 'A lidar scan with every pipe, fitting and valve named.',
  'A scan of an existing plant arrives as millions of unlabelled points. Cadmium separates the piping from the floor, structure and handrails, and names each part: pipe, elbow, tee, reducer, flanged joint, support and valve.',
  bare('lidar', 'A lidar scan of a pipe skid, coloured by part, with valves clicked one by one and their details shown.', 'fade'))}
  {proof_light([('3D segmentation', 'piping separated from floor, structure and handrails'), ('Valve and fitting detection', 'each valve with its type, pipe size and stem direction'), ('Measured in the scan', 'the distance between any two points you pick')])}
  <section class="band"><div class="wrap">
    <p class="eyebrow">What it finds</p>
    <h2>Millions of points, each with a name.</h2>
    <p class="lead lead--wide">Every point in the scan is given a part. Switch between the scan&rsquo;s own colours and the parts, pick a valve to see what it is, or measure between two points.</p>
    <div class="pics2">
      {shot('product/lidar-scan.jpg', 'In scan colour', 'A lever valve on a 5-inch pipe', 'A lidar scan in its own colours, with one lever valve and its pipe highlighted in yellow.')}
      {shot('product/lidar-parts.jpg', 'Coloured by part', 'Pipes, fittings and valves', 'The same kind of scan coloured by part: pipes, elbows, tees, flanged joints, supports and valves each in their own colour.')}
    </div>
    <div class="parts" aria-label="Parts Cadmium labels">{parts}</div>
  </div></section>
  <section class="band band--alt"><div class="wrap">
    <p class="eyebrow">Deliverables</p>
    <h2>What changes on the job.</h2>
    {rows_table([('Piping in a scan', 'Picked out by hand in point-cloud software', 'Separated from floor, structure and handrails'), ('Fittings', 'Traced and counted one by one', 'Elbows, tees, reducers, flanges and supports, labelled'), ('Valve survey', 'Walked down on site', 'Each valve with its type, pipe size and stem direction'), ('Site measurements', 'Taken again with a tape', 'Measured between any two points in the scan'), ('Hand-over to your tools', 'Exported and relabelled', 'Labelled points for QGIS, CloudCompare, ArcGIS Pro or FME')])}
  </div></section>
  <section class="band"><div class="wrap">
    <p class="eyebrow">Files</p>
    <h2>The scans you already have.</h2>
    <div class="notes3">
      <div><b>You upload</b><span>{chips('E57 RCS LAS LAZ PTS COPC')}</span></div>
      <div><b>You download</b><span>Labelled points, plus the parts and valves as a register.</span></div>
      <div><b>Opens in</b><span>QGIS, CloudCompare, ArcGIS Pro and FME, or in Cadmium Studio in the browser.</span></div>
    </div>
    <p class="also">Also for existing plants: <a href="{R}phases/brownfield/">brownfield and revamps &rarr;</a> &ensp; <a href="{R}pid/">P&amp;ID tag extraction &rarr;</a> &ensp; <a href="{R}3d-from-2d/">3D from 2D &rarr;</a></p>
  </div></section>'''
page('lidar', 'Lidar tagging — Cadmium', 'Cadmium segments lidar scans of existing plants into pipes, elbows, tees, reducers, flanged joints, supports and valves, with each valve&rsquo;s type, size and stem direction.', 'lidar', lidar,
     closing=dict(h2='Have a scan nobody has labelled?', lead='Send us a scan of part of an existing plant. We run it with your team, so your engineers can check the parts and valves against what they know is there.'))

# ── GA drawing cleanup ──────────────────────────────────────────────────
gad_rows = [('Label placement', 'Dragged clear one at a time', 'Solved across the whole sheet, clear of piping and dimensions'), ('Duplicate notes', 'Found and deleted by eye', 'Removed automatically'), ('Matchline dimensions', 'Rebuilt by the drafter', 'Chained in your drafter&rsquo;s style'), ('Margin entries', 'Typed up the sheet edge', 'Moved and aligned for you'), ('Last changes', 'Back into the CAD tool', 'Moved by hand in the browser, kept as manual edits'), ('Issue set', 'Exported and checked by hand', 'The same DGN or DWG, and a 1:1 PDF')]
gad = f'''{sub_hero('insulation-crew', 'GA drawing cleanup', 'GA drawings, annotated and ready to issue.',
  'A GA exported from the design tool arrives with hundreds of labels piled on each other and on the piping. Cadmium moves them clear, removes the duplicates and chains the dimensions, and returns the drawing in its own format, DGN or DWG.',
  ba('product/gad-before.jpg', 'product/gad-after.jpg', 'As exported', 'Cadmium', 'GA-PLAN-06', 'Drag to compare', 'Part of a GA drawing as exported, with labels stacked on each other and on the piping.', 'The same area after cleanup: every label readable, with a leader to its pipe.'))}
  {proof_light([('About 10 s', 'a sheet, including the preview'), ('DGN in, DGN out', 'only the annotation in your file is changed'), ('1:1 PDF', 'with your line weights and line styles')])}
  <section class="band"><div class="wrap">
    <div class="walk-step" style="border:0;padding-block:0">
      <div class="walk-copy"><span class="walk-k">From upload to issue</span><h3>Drop in the DGN. Download the DGN.</h3>
        <p>Upload the drawing as your design tool exported it. Cadmium reads the annotation layer, places every label clear of the piping, dimensions and other labels, and draws a leader back to its pipe. Nothing else in the file is touched.</p>
        <ul><li>Every label readable, each with a leader to its pipe</li><li>Duplicates removed, dimensions chained at the matchlines</li><li>Margin entries in your drafter&rsquo;s style</li></ul></div>
      <div><figure class="clip-bare clip-bare--card"><video data-auto preload="none" muted loop playsinline poster="{R}assets/product/gad-run.jpg" aria-label="A DGN is dropped in, the piled-up labels are shown close up, and the cleaned sheet wipes across."><source src="{R}assets/product/gad-run.mp4" type="video/mp4" /></video></figure></div>
    </div>
  </div></section>
  <section class="band band--alt"><div class="wrap">
    <div class="walk-step flip" style="border:0;padding-block:0">
      <div class="walk-copy"><span class="walk-k">In Cadmium Studio</span><h3>Your drafter still has the last word.</h3>
        <p>Open the cleaned drawing in the browser and drag any label somewhere else. Its leader follows, and the change is kept as a manual edit when the sheet is printed to the issue.</p>
        <ul><li>Before and after, split or side by side</li><li>Manual edits kept through a re-run</li><li>Download DGN, DWG, DXF or PDF</li></ul></div>
      <div>{shot('product/gad-edit.jpg', 'GA-PLAN-06', 'Label moved &middot; saved as a manual edit', 'A GA drawing in Cadmium Studio with a label being moved by hand.')}</div>
    </div>
  </div></section>
  <section class="band"><div class="wrap">
    <p class="eyebrow">Deliverables</p>
    <h2>What changes on the job.</h2>
    {rows_table(gad_rows)}
  </div></section>'''
page('gad', 'GA drawing cleanup — Cadmium', 'Cadmium cleans up the GA drawings your design tool exports: labels moved clear of the piping, duplicates removed and dimensions chained, back in DGN or DWG with a 1:1 PDF.', 'gad', gad,
     closing=dict(h2='Send us a GA as it comes out of the design tool.'))

# ── equipment 3D modelling ──────────────────────────────────────────────
eq_rows = [
 ('Vessels and drums', 'Modelled by hand from vendor PDFs', 'Built from the vendor GA'),
 ('Exchangers, pumps and packages', 'Placeholder blocks until late in the job', 'Accurate envelopes from the first vendor issue'),
 ('Nozzles', 'Typed in from the schedule, then checked', 'Size, rating and orientation read from the drawing'),
 ('Vendor revisions', 'Compared and remodelled by hand', 'Differences found, model updated'),
 ('Delivery', 'Rebuilt for each design tool', 'Plant 3D, E3D, S3D, SolidWorks, STEP or IGES')]
page('equipment', 'Equipment 3D modelling — Cadmium', 'Cadmium turns vendor GAs and datasheets into accurate 3D equipment models with nozzles, for AutoCAD Plant 3D, AVEVA E3D, Hexagon S3D, SolidWorks, STEP and IGES.', 'equip',
 f'''<section class="sub-hero has-photo" style="background-image:url('{R}assets/photos/plant-stacks.jpg')"><div class="wrap">
    <div class="sub-grid">
      <div>
        <p class="eyebrow">Equipment 3D modelling</p>
        <h1>From vendor GA to plant-ready model.</h1>
        <p class="lead">Every item of equipment arrives as a vendor GA, and someone has to model it. Cadmium reads the GA and builds the 3D equipment, with nozzles where the vendor put them.</p>
        <div class="hq-actions"><a class="btn btn--on-dark" href="#contact">Start a pilot</a></div>
      </div>
      <div data-mock="equip" data-root="{R}"></div>
    </div>
  </div></section>
  {proof_light([('Vendor GA in', 'drawings and datasheets, native or scanned'), ('Connectable nozzles', 'with size, rating and orientation, ready for piping'), ('Your design tool', 'Plant 3D, E3D, S3D, SolidWorks, or neutral STEP and IGES')])}
  <section class="band"><div class="wrap">
    <p class="eyebrow">Deliverables</p>
    <h2>What changes on the job.</h2>
    {rows_table(eq_rows)}
    <p class="also">Next to it in Studio: <a href="{R}isometrics/">Piping isometrics &rarr;</a> &ensp; <a href="{R}3d-from-2d/">3D from 2D &rarr;</a></p>
  </div></section>''', closing=dict(h2='Send us a vendor GA.'))

# ── teams ───────────────────────────────────────────────────────────────
ROLES = [
 ('Piping and design leads', 'Your designers stop cleaning up drawings.', ['Finished isometrics on your drafting standard', 'GA drawings back in DGN or DWG, labels cleared', 'Review time spent on engineering, not layout'], 'phases/detailed/'),
 ('Process and instrument engineers', 'Registers you check instead of type.', ['Line, valve, instrument and equipment lists from the P&amp;IDs', 'Every tag linked back to its sheet', 'Read again in minutes when a revision lands'], 'pid/'),
 ('Brownfield and site teams', 'An existing plant you can search.', ['Pipes, fittings and valves named in the lidar scan', 'Distances measured in the scan, not on site', 'Drawings and registers on a tablet or phone'], 'lidar/'),
 ('Digital and IT', 'Something you can actually approve.', ['Cadmium Cloud, your own cloud account, or your data centre', 'No third-party AI service sees your drawings', 'Projects private until their owner shares them'], 'security/'),
]
ROLE_PHOTO = ['welder-mask', 'plant-stacks', 'refinery-dusk', 'pipeline-joints']
cards = ''
for (t, h, pts, href), ph in zip(ROLES, ROLE_PHOTO):
    lis = ''.join(f'<li>{x}</li>' for x in pts)
    cards += f'<article class="role"><img src="{R}assets/photos/{ph}.jpg" alt="" loading="lazy" /><p class="eyebrow">{t}</p><h3>{h}</h3><ul>{lis}</ul><a href="{R}{href}">Read more &rarr;</a></article>'
page('teams', 'Teams — Cadmium', 'What Cadmium changes for piping leads, process engineers, brownfield and site teams, and digital teams at EPC contractors.', 'teams',
 f'''<section class="sub-hero has-photo" style="background-image:url('{R}assets/photos/pipefitters.jpg')"><div class="wrap">
    <p class="eyebrow">Teams</p>
    <h1>The same modules, a different day for each team.</h1>
    <p class="lead lead--wide">Designers, engineers, site teams and IT each need something different from Cadmium.</p>
  </div></section>
  <section class="band band--alt"><div class="wrap"><div class="roles">{cards}</div></div></section>''')

# ── security ────────────────────────────────────────────────────────────
FAQ = [
 ('Are our drawings sent to ChatGPT, Claude, Gemini or another AI service?', 'No. Cadmium does not use any third-party AI provider. Your drawings are processed by Cadmium&rsquo;s own software, in Cadmium Cloud or in your own environment.'),
 ('Is our data used to train models?', 'No. Your files are used only to produce your results.'),
 ('Where is our data stored?', 'In Cadmium Cloud, drawings and results are stored and processed in India. With your own cloud or data centre, they stay inside your tenancy or your network.'),
 ('Can it run without internet access?', 'Yes. The data-centre edition runs with no internet connection. New versions arrive as an installer that your IT team applies.'),
 ('Who can see a project?', 'Only the engineer who created it, until the owner shares it with named colleagues or with the organisation, to view or to edit.'),
 ('What if someone deletes a file by mistake?', 'In Cadmium Cloud every stored file keeps its earlier versions, and a deleted file can be recovered for 30 days.'),
 ('Will you complete our security questionnaire?', 'Yes. We respond to vendor security reviews and can walk your team through our controls under NDA.'),
]
faq = ''.join(f'<details class="faq"><summary>{q}</summary><p>{a}</p></details>' for q, a in FAQ)
page('security', 'Security — Cadmium', 'Cadmium Cloud hosted in India, your own cloud account, or your data centre. Encrypted in transit and at rest, no third-party AI, and never used for training.', 'security',
 f'''<section class="sub-hero has-flow" data-flow><div class="wrap">
    <p class="eyebrow">Security</p>
    <h1>Your client&rsquo;s drawings stay under your control.</h1>
    <p class="lead lead--wide">EPC projects run under strict confidentiality terms. Cadmium runs where your contract says it must: in Cadmium Cloud, in your own cloud account, or on a server inside your network.</p>
  </div></section>
  <section class="band band--dark"><div class="wrap">
    <div class="trust-grid">
      <div><b>No third-party AI</b><span>never sent to an outside AI service</span></div>
      <div><b>Never used for training</b><span>only used to produce your results</span></div>
      <div><b>Not shared</b><span>no other customer sees your drawings</span></div>
      <div><b>TLS and AES-256</b><span>encrypted in transit and at rest</span></div>
    </div>
  </div></section>
  <section class="band"><div class="wrap">
    <p class="eyebrow">Deployment</p>
    <h2>Cadmium Cloud, or your own infrastructure.</h2>
    <div class="boundary" data-inview aria-hidden="true"><svg viewBox="0 0 1000 170">
      <rect class="b-zone" x="210" y="14" width="580" height="142" rx="10"/><text x="228" y="38">Your environment</text>
      <g class="b-box"><rect x="256" y="66" width="130" height="58" rx="6"/><text x="321" y="100" text-anchor="middle">Drawings</text></g>
      <g class="b-box b-core"><rect x="436" y="66" width="130" height="58" rx="6"/><text x="501" y="100" text-anchor="middle">Cadmium</text></g>
      <g class="b-box"><rect x="616" y="66" width="130" height="58" rx="6"/><text x="681" y="100" text-anchor="middle">Deliverables</text></g>
      <path class="b-flow" d="M386 95H436M566 95H616"/>
      <path class="b-block" d="M790 95H880"/><path class="b-x" d="M806 83l24 24M830 83l-24 24"/><text x="890" y="100">Nothing leaves</text>
    </svg></div>
    <div class="tenets">
      <div class="tenet"><p class="mod-k">SaaS</p><h3>Cadmium Cloud</h3><p>We host it, in India. Your team signs in at app.cadmium-ai.com. Nothing for your IT team to install or keep up to date. Every stored file keeps its earlier versions, and a deleted file can be recovered for 30 days.</p></div>
      <div class="tenet"><p class="mod-k">BYOC</p><h3>Your cloud</h3><p>The same software, running in your own AWS, Azure or Google Cloud account. Drawings and results stay inside your tenancy, under your own network and access rules. New versions arrive as releases that your team applies.</p></div>
      <div class="tenet"><p class="mod-k">On-premises</p><h3>Your data centre</h3><p>The same software, installed on a server inside your network. It runs with no internet connection, staff sign in with their company accounts, and drawings never leave your network.</p></div>
    </div>
  </div></section>
  <section class="band band--alt"><div class="wrap">
    <p class="eyebrow">Access</p>
    <h2>Private until the owner shares it.</h2>
    <div class="levels">
      <div class="level"><div class="avs"><i>RM</i></div><h3>Only you</h3><p>Every new project starts private to the engineer who created it.</p></div>
      <div class="level"><div class="avs"><i>RM</i><i>AR</i><i>VS</i></div><h3>Chosen colleagues</h3><p>The owner adds people by name, and chooses who can view and who can edit.</p></div>
      <div class="level"><div class="avs"><i>RM</i><i>AR</i><i>VS</i><i>SI</i><i>+40</i></div><h3>Your whole organisation</h3><p>The owner lets everyone in the organisation view, or everyone edit.</p></div>
    </div>
  </div></section>
  <section class="band"><div class="wrap">
    <p class="eyebrow">Questions security teams ask</p>
    <h2>Common questions.</h2>
    <div class="faqs">{faq}</div>
  </div></section>''')

# ── company ─────────────────────────────────────────────────────────────
TEAM = [
 ('fariz', 'Fariz Rahman', 'Chief Executive Officer', ['10 years of machine learning engineering', 'Oil and gas, electronics, medical imaging and point clouds', 'Machine learning at Quilter, Activeloop, Weights &amp; Biases and Skymind', 'Open-source contributor to Keras and Deeplearning4j']),
 ('fayaz', 'Fayaz Rahman', 'Chief Technology Officer', ['Machine learning engineering for electronics design automation', 'Automated PCB layout at Quilter', 'Led the open-source team for Deep Lake at Activeloop', 'MS, Computer Science (AI and Data Science)']),
 ('jaseem', 'Muhammed Jaseem', 'Head of Engineering', ['Process and piping engineering', 'Sugar refinery work in Jakarta; brownfield changes from lidar scan data', 'P&amp;IDs and plot plans for biogas plants in India', 'BTech, Chemical Engineering']),
]
people = ''.join(f'<article class="person"><img src="{R}assets/team/{k}.jpg" alt="{n}" loading="lazy" /><h3>{n}</h3><span class="mod-k">{r}</span><ul>{"".join(f"<li>{x}</li>" for x in pts)}</ul></article>' for k, n, r, pts in TEAM)
page('company', 'Company — Cadmium', 'Cadmium builds AI for engineering, so engineers spend their time on engineering.', 'company',
 f'''<section class="sub-hero has-photo" style="background-image:url('{R}assets/photos/flange-weld.jpg')"><div class="wrap">
    <p class="eyebrow">Company</p>
    <h1>Engineers should spend their time on engineering.</h1>
    <p class="lead lead--wide">A plant is designed, bought and built from documents that are still redrawn and retyped by hand. We started Cadmium to take that work away, one task at a time: the P&amp;ID registers, the GA drawing, the isometric and the lidar scan.</p>
  </div></section>
  <section class="band band--alt"><div class="wrap">
    <p class="eyebrow">How we build</p>
    <h2>Engineers have to be able to trust it.</h2>
    <div class="tenets">
      <div class="tenet"><h3>Output you can edit</h3><p>Results are native CAD entities and structured data that fit how your team works, never flattened images you have to redraw.</p></div>
      <div class="tenet"><h3>Answers you can check</h3><p>Everything links back to its source, so an engineer can see where each tag, label and part came from.</p></div>
      <div class="tenet"><h3>The engineer signs off</h3><p>Cadmium prepares the registers, sheets and labelled scans. Each is signed off by a qualified engineer, and our tools are built around that review.</p></div>
    </div>
  </div></section>
  <section class="band"><div class="wrap">
    <p class="eyebrow">Who we are</p>
    <h2>Machine learning, and plant engineering.</h2>
    <div class="team">{people}</div>
  </div></section>''')

# ── credits ─────────────────────────────────────────────────────────────
CREDITS = json.load(open('tools/photo_credits.json'))
rows = ''.join(f'<tr><td><img src="{R}assets/photos/{c["file"]}" alt="" loading="lazy" /></td><td><a href="{c["page"]}" rel="noopener">{c["title"]}</a></td><td>{c["author"]}</td><td>{c["license"]}{", cropped" if c["cropped"] else ""}, resized</td></tr>' for c in CREDITS)
page('credits', 'Photo credits — Cadmium', 'Sources and licences for the photographs on this site.', 'credits',
 f'''<section class="band"><div class="wrap">
    <p class="eyebrow">Photo credits</p>
    <h2>Photographs on this site.</h2>
    <p class="lead lead--wide">From Wikimedia Commons. The people and places shown are not customers of Cadmium and do not endorse it.</p>
    <div class="table-wrap"><table class="ltable credits"><thead><tr><th></th><th>Title and source</th><th>Author</th><th>Licence</th></tr></thead><tbody>{rows}</tbody></table></div>
  </div></section>''')

# ── shared chrome on the three hand-written module pages ────────────────
for path, cur in (('isometrics', 'iso'), ('3d-from-2d', 'carve'), ('pid', 'pid')):
    f = os.path.join(path, 'index.html')
    s = open(f).read()
    s = re.sub(r'<header class="nav" id="nav">.*?</header>', lambda m: nav('../', cur), s, flags=re.S)
    s = re.sub(r'<footer class="footer.*?</footer>', lambda m: footer('../'), s, flags=re.S)
    closing = {'isometrics': dict(h2='See it on your own line.'),
               '3d-from-2d': dict(h2='Have drawings with no model?', lead='Bring real drawings under NDA. We run them with your team, so your engineers can judge the model against what they know of the plant.'),
               'pid': dict(h2='Sitting on a stack of P&amp;IDs?', lead='Upload sheets from a past project. Your engineers check the registers against the ones they typed up.')}[path]
    s = re.sub(r'<section class="band band--cta" id="contact">.*?</section>', lambda m: pilot(**closing), s, flags=re.S)
    if path == 'isometrics' and 'class="subnav"' not in s:
        s = s.replace('<main id="main">', '''<nav class="subnav" aria-label="On this page"><div class="wrap"><b>Isometrics</b><a href="#compare">Comparison</a><a href="#product">How it works</a><a href="#viewer">3D model</a><a href="#savings">Savings</a></div></nav>
<main id="main">''', 1)
    s = re.sub(r"<script>\s*(/\*.*?\*/\s*)?\(function\(\)\{try\{var t=localStorage.*?</script>\s*", "", s, flags=re.S)
    if 'name="color-scheme"' not in s:
        s = s.replace('<meta name="theme-color"', '<meta name="color-scheme" content="light" />\n<meta name="theme-color"', 1)
    s = re.sub(r'<meta name="theme-color" content="[^"]*"', '<meta name="theme-color" content="#E9F1FB"', s)
    if 'demos/motion.js' not in s:
        s = s.replace('<script src="../script.js"></script>', '<script src="../script.js"></script>\n<script src="../demos/motion.js"></script>')
    if 'id="lightbox"' not in s:
        s = s.replace('</footer>', '</footer>\n' + LIGHTBOX, 1)
    if 'demos/media.js' not in s:
        s = re.sub(r'(<script src="\.\./demos/motion\.js[^"]*"></script>)', r'\1\n<script src="../demos/media.js"></script>', s, count=1)
    open(f, 'w').write(s.replace('{R}', '../'))

# The phase pages used to live under /solutions/.
for k in (k for k in PHASES if k != 'greenfield'):
    os.makedirs(f'solutions/{k}', exist_ok=True)
    open(f'solutions/{k}/index.html', 'w').write(f'<!DOCTYPE html><meta charset="utf-8"><title>Moved</title><link rel="canonical" href="/phases/{k}/"><meta http-equiv="refresh" content="0; url=../../phases/{k}/"><a href="../../phases/{k}/">This page has moved.</a>\n')

# Version the stylesheets and scripts so a push reaches browsers straight away.
import glob, hashlib
STYLES = ('styles.css', 'site.css')
SCRIPTS = ('script.js',) + tuple(sorted(q.replace(os.sep, '/') for q in glob.glob('demos/*.js')))
tags = {n: hashlib.md5(open(n, 'rb').read()).hexdigest()[:8] for n in STYLES + SCRIPTS}
for f in glob.glob('**/index.html', recursive=True):
    s = open(f, encoding='utf-8').read()
    for attr, names in (('href', STYLES), ('src', SCRIPTS)):
        for n in names:
            v = tags[n]
            s = re.sub(attr + r'="((?:\.\./)*)' + re.escape(n) + r'(\?v=\w+)?"',
                       lambda m: f'{attr}="{m.group(1)}{n}?v={v}"', s)
    open(f, 'w', encoding='utf-8').write(s)
print('ok')
