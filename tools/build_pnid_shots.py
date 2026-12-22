#!/usr/bin/env python3
"""Builds the P&ID product screenshots from a synthetic drawing.
PID-300-001 (Demo plant, feed storage) is drawn here, the same plant as pnid.mp4:
customer drawings must never be published.
Needs Chrome and PyAV. Run from the repo root: python tools/build_pnid_shots.py"""
import os, struct, subprocess, sys, tempfile
from html import escape

OUT = 'assets/product'
CHROME = next((p for p in (r'C:\Program Files\Google\Chrome\Application\chrome.exe',
                           r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
                           '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
                           '/usr/bin/google-chrome', '/usr/bin/chromium') if os.path.exists(p)), None)

# ── the plant ────────────────────────────────────────────────────────────
TRAINS = [
    dict(t='T-101', p='P-101', n=1, svc='PW', s=('150', '100'), spec='A1A', to='V-101', bypass=True),
    dict(t='T-102', p='P-102', n=3, svc='PW', s=('150', '100'), spec='A1A', to='V-101'),
    dict(t='T-103', p='P-103', n=5, svc='CW', s=('200', '150'), spec='B1A', to='PID-300-002', tt=True, bypass=True),
    dict(t='T-104', p='P-104', n=7, svc='DM', s=('100', '80'), spec='A1A', to='PID-300-003', tt=True),
]
COLORS = ['#c9b400', '#2a5bd7', '#d6452c', '#2fae4a', '#8e3fd1', '#e07b1a', '#d6336c', '#1a9fa3', '#6b8e23',
          '#c2185b', '#3f51b5', '#00897b', '#f4511e', '#7cb342', '#5e35b1', '#039be5', '#b8860b', '#9c27b0']
LINES = {}   # id -> dict(no, frm, to, valves, inst)
def line(lid, no, frm, to):
    LINES[lid] = dict(no=no, frm=frm, to=to, valves=[], inst=[], color=COLORS[len(LINES) % len(COLORS)])

for i, tr in enumerate(TRAINS):
    n, s1, s2 = tr['n'], *tr['s']
    tr['ls'], tr['ld'] = f'L{n}s', f'L{n}d'
    line(tr['ls'], f"{s1}-{tr['svc']}-1{n:02d}-{tr['spec']}", tr['t'], tr['p'] + 'A')
    line(tr['ld'], f"{s2}-{tr['svc']}-1{n + 1:02d}-{tr['spec']}", tr['p'] + 'A', tr['to'])
    if tr.get('bypass'):
        line(f'L{n}b', None, f'FV-1{n:02d}', LINES[tr['ld']]['no'])
line('L109', '150-PW-109-A1A', 'V-101', 'PID-300-002')
line('L110', '50-DR-110-A1A', '150-PW-109-A1A', 'Drain')
line('L111', '80-FL-111-A1A', 'V-101', 'Flare header')
line('L112', '25-N-112-A1A', 'N2 header', 'V-101')
for i, tr in enumerate(TRAINS):
    line(f'L{113 + i}', f'50-DR-{113 + i}-A1A', tr['t'], 'Drain')

INK = '#1b1b1b'

class Sheet:
    """Collects the drawing in layers so lines sit under symbols and tags on top."""
    def __init__(s, traced):
        s.traced, s.lines, s.sym, s.tags = traced, [], [], []

    def run(s, lid, pts):
        d = 'M' + ' L'.join(f'{x} {y}' for x, y in pts)
        if s.traced:
            s.lines.append(f'<path d="{d}" fill="none" stroke="{LINES[lid]["color"]}" stroke-width="2.6" stroke-linejoin="round"/>')
        else:
            s.lines.append(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="1.2"/>')

    def tag(s, x, y, t, lid=None, kind='valve', anchor='middle', size=7.2):
        w = len(t) * size * .6 + 5
        x0 = x - w / 2 if anchor == 'middle' else (x - 2.5 if anchor == 'start' else x - w + 2.5)
        if s.traced and kind != 'note':
            if kind == 'equip':
                s.tags.append(f'<rect x="{x0:.1f}" y="{y - size - 1:.1f}" width="{w:.1f}" height="{size + 4.5:.1f}" fill="#eef0f4" stroke="#2b3345" stroke-width="1.3"/>')
            elif lid:
                c = LINES[lid]['color']
                s.tags.append(f'<rect x="{x0:.1f}" y="{y - size - 1:.1f}" width="{w:.1f}" height="{size + 4.5:.1f}" fill="#fff" stroke="{c}" stroke-width="1.3"/>')
        s.tags.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{INK}">{escape(t)}</text>')

    def own(s, lid, t, key='valves'):
        if lid and t not in LINES[lid][key]:
            LINES[lid][key].append(t)

    def gate(s, x, y, lid, t, vert=False, below=False, check=False):
        if vert:
            s.sym.append(f'<path d="M{x - 5} {y - 8}h10l-10 16h10z" fill="#fff" stroke="{INK}" stroke-width="1.1"/>')
            s.tag(x - 9, y + 3, t, lid, anchor='end')
        else:
            if check:
                s.sym.append(f'<path d="M{x - 8} {y - 5}v10l14-5z" fill="#fff" stroke="{INK}" stroke-width="1.1"/><path d="M{x + 7} {y - 6}v12" stroke="{INK}" stroke-width="1.6"/>')
            else:
                s.sym.append(f'<path d="M{x - 8} {y - 5}v10l16-10v10z" fill="#fff" stroke="{INK}" stroke-width="1.1"/>')
            s.tag(x, y + 15 if below else y - 9, t, lid)
        s.own(lid, t)

    def control(s, x, y, lid, t, below=False):
        s.sym.append(f'<path d="M{x - 8} {y - 5}v10l16-10v10z" fill="#fff" stroke="{INK}" stroke-width="1.1"/>'
                     f'<path d="M{x} {y}v-12" stroke="{INK}" stroke-width="1.1"/><path d="M{x - 7} {y - 12}a7 6 0 0 1 14 0z" fill="#fff" stroke="{INK}" stroke-width="1.1"/>')
        s.tag(x, y + 15 if below else y - 17, t, lid)
        s.own(lid, t)

    def bubble(s, x, y, a, b, lid, tap=None):
        if tap:
            s.sym.append(f'<path d="M{x} {y + 11}V{tap}" stroke="{INK}" stroke-width=".9" stroke-dasharray="3 2"/>')
        ring = LINES[lid]['color'] if s.traced else INK
        s.sym.append(f'<circle cx="{x}" cy="{y}" r="11" fill="#fff" stroke="{ring}" stroke-width="{1.6 if s.traced else 1.1}"/><path d="M{x - 11} {y}h22" stroke="{INK}" stroke-width=".8"/>'
                     f'<text x="{x}" y="{y - 2.5}" font-size="6.6" text-anchor="middle" fill="{INK}">{a}</text><text x="{x}" y="{y + 7.5}" font-size="6.6" text-anchor="middle" fill="{INK}">{b}</text>')
        s.own(lid, f'{a}-{b}', 'inst')

    def offsheet(s, x, y, t, left=False):
        p = f'M{x} {y - 8}h62l8 8-8 8h-62z' if not left else f'M{x} {y}l8-8h62v16h-62z'
        s.sym.append(f'<path d="{p}" fill="#fff" stroke="{INK}" stroke-width="1.1"/><text x="{x + 35}" y="{y + 2.6}" font-size="6.6" text-anchor="middle" fill="{INK}">{t}</text>')

    def funnel(s, x, y):
        s.sym.append(f'<path d="M{x - 6} {y}l6 8 6-8" fill="none" stroke="{INK}" stroke-width="1.1"/><path d="M{x - 8} {y}h16" stroke="{INK}" stroke-width="1.1"/>')

    def svg(s, view=(0, 0, 1400, 990), extra=''):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{" ".join(map(str, view))}" preserveAspectRatio="xMinYMin slice" style="display:block;width:100%;height:100%" '
                f'font-family="Arial,Helvetica,sans-serif" {extra}><rect x="-2000" y="-2000" width="6000" height="6000" fill="#fff"/>'
                + ''.join(s.frame) + ''.join(s.lines) + ''.join(s.sym) + ''.join(s.tags) + '</svg>')


def draw(traced):
    S = Sheet(traced)
    F = [f'<rect x="20" y="20" width="1360" height="950" fill="none" stroke="{INK}" stroke-width="1.6"/>',
         f'<rect x="40" y="40" width="1320" height="910" fill="none" stroke="{INK}" stroke-width="1"/>']
    for k in range(8):
        x = 40 + k * 165
        F.append(f'<path d="M{x} 20v20M{x} 950v20" stroke="{INK}" stroke-width=".8"/><text x="{x + 82}" y="34" font-size="10" text-anchor="middle" fill="{INK}">{k + 1}</text><text x="{x + 82}" y="964" font-size="10" text-anchor="middle" fill="{INK}">{k + 1}</text>')
    for k, L in enumerate('ABCDEF'):
        y = 40 + k * 151.7
        F.append(f'<path d="M20 {y:.0f}h20M1360 {y:.0f}h20" stroke="{INK}" stroke-width=".8"/><text x="30" y="{y + 80:.0f}" font-size="10" text-anchor="middle" fill="{INK}">{L}</text><text x="1370" y="{y + 80:.0f}" font-size="10" text-anchor="middle" fill="{INK}">{L}</text>')
    # title block
    F.append(f'<g stroke="{INK}" stroke-width="1" fill="none"><rect x="1010" y="860" width="350" height="90"/><path d="M1010 884h350M1010 908h350M1010 928h350M1250 908v42M1180 928v22"/></g>'
             f'<g font-size="9" fill="{INK}"><text x="1018" y="877" font-size="11" font-weight="bold">DEMO PLANT · FEED STORAGE</text><text x="1018" y="900">PIPING &amp; INSTRUMENTATION DIAGRAM</text>'
             f'<text x="1018" y="922">UNIT 300</text><text x="1258" y="922">SCALE: NTS</text><text x="1018" y="943">PID-300-001</text><text x="1188" y="943">REV B</text><text x="1258" y="943">SHEET 1 OF 3</text></g>'
             f'<g font-size="8" fill="{INK}"><text x="60" y="902">NOTES</text><text x="60" y="916">1. LINE NUMBER: SIZE (NB) – SERVICE – SEQUENCE – PIPING CLASS.</text>'
             f'<text x="60" y="929">2. ALL INSTRUMENTS IN DCS UNLESS NOTED.</text><text x="60" y="942">3. PUMPS A/B: ONE DUTY, ONE STANDBY.</text></g>')
    S.frame = F

    for i, tr in enumerate(TRAINS):
        y, n, ls, ld = 150 + i * 190, tr['n'], tr['ls'], tr['ld']
        p = tr['p']
        # tank
        S.sym.append(f'<path d="M60 {y + 75}V{y - 40}Q105 {y - 78} 150 {y - 40}V{y + 75}Z" fill="#fff" stroke="{INK}" stroke-width="1.4"/>')
        S.tag(105, y + 18, tr['t'], kind='equip', size=8.5)
        S.tag(105, y + 92, 'FEED STORAGE TANK', kind='note', size=6.4)
        S.tag(105, y + 102, f'CAP. {[120, 120, 180, 60][i]} m³', kind='note', size=6.4)
        # suction
        S.run(ls, [(150, y), (270, y)]); S.run(ls, [(270, y - 30), (270, y + 30)])
        S.run(ls, [(270, y - 30), (334, y - 30)]); S.run(ls, [(270, y + 30), (334, y + 30)])
        S.tag(210, y - 5, LINES[ls]['no'], ls, size=6.8)
        S.gate(300, y - 30, ls, f'HV-1{n:02d}A')
        S.gate(300, y + 30, ls, f'HV-1{n:02d}B', below=True)
        for k, (cy, sfx) in enumerate(((y - 30, 'A'), (y + 30, 'B'))):
            S.sym.append(f'<circle cx="350" cy="{cy}" r="16" fill="#fff" stroke="{INK}" stroke-width="1.3"/><path d="M343 {cy - 8}l14 8-14 8z" fill="none" stroke="{INK}" stroke-width="1"/>')
            S.tag(350, cy - 21 if k == 0 else cy + 27, p + sfx, kind='equip')
        # discharge
        S.run(ld, [(366, y - 30), (470, y - 30)]); S.run(ld, [(366, y + 30), (470, y + 30)])
        S.run(ld, [(470, y - 30), (470, y + 30)])
        end = 1060 if tr['to'] == 'V-101' else 1230
        S.run(ld, [(470, y), (end, y)])
        S.gate(410, y - 30, ld, f'NRV-1{n:02d}A', check=True)
        S.gate(410, y + 30, ld, f'NRV-1{n:02d}B', check=True, below=True)
        S.gate(515, y, ld, f'HV-1{n + 1:02d}')
        S.sym.append(f'<path d="M566 {y - 6}v12M574 {y - 6}v12" stroke="{INK}" stroke-width="1.2"/>')
        S.bubble(570, y - 45, 'FT', f'1{n:02d}', ld, tap=y - 6)
        S.control(650, y, ld, f'FV-1{n:02d}')
        S.sym.append(f'<path d="M581 {y - 45}H650V{y - 26}" fill="none" stroke="{INK}" stroke-width=".9" stroke-dasharray="3 2"/>')
        if tr.get('bypass'):
            lb = f'L{n}b'
            S.run(lb, [(612, y), (612, y + 30), (688, y + 30), (688, y)])
            S.gate(650, y + 30, lb, f'HV-1{n:02d}C', below=True)
        S.bubble(735, y - 45, 'PT', f'1{n:02d}', ld, tap=y)
        if tr.get('tt'):
            S.bubble(795, y - 45, 'TT', f'1{n:02d}', ld, tap=y)
        S.tag(900, y - 5, LINES[ld]['no'], ld, size=6.8)
        if end == 1230:
            S.offsheet(1230, y, tr['to'])
        # tank drain
        ldr = f'L{113 + i}'
        S.run(ldr, [(150, y + 62), (220, y + 62), (220, y + 68)])
        S.gate(185, y + 62, ldr, f'HV-{113 + i}', below=True)
        S.funnel(220, y + 70)
        S.tag(230, y + 78, LINES[ldr]['no'], ldr, anchor='start', size=6.4)

    # surge drum
    S.sym.append(f'<rect x="1060" y="105" width="70" height="310" rx="35" fill="#fff" stroke="{INK}" stroke-width="1.4"/>')
    S.tag(1095, 262, 'V-101', kind='equip', size=8.5)
    S.tag(1095, 280, 'FEED SURGE', kind='note', size=6); S.tag(1095, 289, 'DRUM', kind='note', size=6)
    # outlet, drain
    S.run('L109', [(1095, 415), (1095, 455), (1230, 455)])
    S.control(1170, 455, 'L109', 'LV-101', below=True)
    S.offsheet(1230, 455, 'PID-300-002')
    S.tag(1265, 478, LINES['L109']['no'], 'L109', size=6.4)
    S.run('L110', [(1120, 455), (1120, 500)])
    S.gate(1120, 478, 'L110', 'HV-110', vert=True)
    S.funnel(1120, 502)
    S.tag(1128, 513, LINES['L110']['no'], 'L110', anchor='start', size=6.4)
    S.bubble(1180, 330, 'LT', '101', 'L109')
    S.sym.append(f'<path d="M1130 330H1169M1180 341V438" fill="none" stroke="{INK}" stroke-width=".9" stroke-dasharray="3 2"/>')
    # relief to flare
    S.run('L111', [(1095, 105), (1095, 90)]); S.run('L111', [(1103, 78), (1230, 78)])
    S.sym.append(f'<path d="M1089 90h12l-6-10z" fill="#fff" stroke="{INK}" stroke-width="1.1"/><path d="M1095 80l8-6v12z" fill="#fff" stroke="{INK}" stroke-width="1.1"/>'
                 f'<path d="M1095 80v-6l-4-2 8-3-8-3 4-2v-3" fill="none" stroke="{INK}" stroke-width=".9"/>')
    S.tag(1086, 86, 'PSV-101', 'L111', anchor='end'); S.own('L111', 'PSV-101')
    S.offsheet(1230, 78, 'FLARE')
    S.tag(1170, 72, LINES['L111']['no'], 'L111', size=6.4)
    # nitrogen blanket
    S.run('L112', [(1230, 180), (1130, 180)])
    S.offsheet(1230, 180, 'N2 HEADER', left=True)
    S.control(1195, 180, 'L112', 'PCV-101', below=True)
    S.bubble(1150, 145, 'PI', '101', 'L112', tap=180)
    return S


# ── registers ────────────────────────────────────────────────────────────
def rows():
    out = []
    for lid, L in sorted(LINES.items(), key=lambda kv: (kv[1]['no'] is None, int(kv[1]['no'].split('-')[2]) if kv[1]['no'] else 0)):
        out.append((L['no'] or 'Unnumbered', L['frm'], L['to'], ', '.join(L['valves']), ', '.join(L['inst']), L['color']))
    return out

def counts():
    v = sum(len(L['valves']) for L in LINES.values())
    ins = sum(len(L['inst']) for L in LINES.values())
    return dict(lines=len(LINES), valves=v, inst=ins, equip=13, other=9, unnumbered=sum(1 for L in LINES.values() if not L['no']))


# ── screens ──────────────────────────────────────────────────────────────
HEAD = '''<!doctype html><meta charset="utf-8"><link href="https://fonts.googleapis.com/css2?family=Fira+Sans:wght@400;500;600&family=Fira+Mono:wght@400;500&display=block" rel="stylesheet">
<style>*{box-sizing:border-box;margin:0;padding:0}html,body{width:100%;height:100%;overflow:hidden}body{font-family:'Fira Sans',sans-serif;-webkit-font-smoothing:antialiased}
.mono{font-family:'Fira Mono',monospace}svg.i{width:1em;height:1em;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round;vertical-align:-.12em}
.row{display:flex;align-items:center}.dot{width:7px;height:7px;border-radius:50%;background:#e5484d;display:inline-block}
</style>'''
ICON = dict(
    folder='<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    doc='<path d="M6 3h8l4 4v14H6z"/><path d="M9 12h6M9 16h6"/>',
    split='<rect x="3" y="4" width="18" height="16" rx="1"/><path d="M12 4v16M7 9v6"/>',
    dl='<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    chev='<path d="M6 9l6 6 6-6"/>', filt='<path d="M4 5h16l-6 7v6l-4 2v-8z"/>',
    search='<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>', menu='<path d="M4 7h16M4 12h16M4 17h16"/>',
    sort='<path d="M4 7h16M4 12h16M4 17h16"/><circle cx="9" cy="7" r="1.6"/><circle cx="15" cy="12" r="1.6"/><circle cx="8" cy="17" r="1.6"/>',
    fit='<path d="M4 4v16M20 4v16M9 8v8M15 8v8"/>', x='<path d="M6 6l12 12M18 6L6 18"/>', play='<path d="M7 5l12 7-12 7z"/>',
    layers='<path d="M12 4l9 5-9 5-9-5z"/><path d="M3 14l9 5 9-5"/>', back='<path d="M15 5l-7 7 7 7"/>', info='<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>',
    hist='<path d="M4 12a8 8 0 1 0 3-6.2"/><path d="M4 4v4h4M12 8v4l3 2"/>', more='<circle cx="6" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="18" cy="12" r="1"/>',
)
def ic(k, style=''): return f'<svg class="i" viewBox="0 0 24 24" style="{style}">{ICON[k]}</svg>'
NAME = 'Feed storage P&amp;ID'

def ruler(width, start, dark=False):
    c = '#6b7280' if not dark else '#7d8597'
    bg = '#f3f4f6' if not dark else '#1a1f2b'
    out = [f'<svg width="{width}" height="18" style="display:block;background:{bg};font-family:Fira Sans">']
    px = 6.4
    v, x = start, 22.0
    out.append(f'<text x="3" y="13" font-size="7.5" fill="{c}">mm</text>')
    while x < width:
        h = 10 if v % 50 == 0 else (6 if v % 10 == 0 else 3)
        out.append(f'<path d="M{x:.1f} 18v-{h}" stroke="{c}" stroke-width=".8"/>')
        if v % 50 == 0:
            out.append(f'<path d="M{x:.1f} 0v18" stroke="{c}" stroke-width=".6"/><text x="{x + 3:.1f}" y="10" font-size="8.5" fill="{c}">{v}</text>')
        x += px; v += 5
    out.append('</svg>')
    return ''.join(out)

def vruler(height, start, dark=False):
    c = '#6b7280' if not dark else '#7d8597'
    bg = '#f3f4f6' if not dark else '#1a1f2b'
    out = [f'<svg width="18" height="{height}" style="display:block;background:{bg};font-family:Fira Sans">']
    v, y = start, 4.0
    while y < height:
        h = 10 if v % 50 == 0 else (6 if v % 10 == 0 else 3)
        out.append(f'<path d="M18 {y:.1f}h-{h}" stroke="{c}" stroke-width=".8"/>')
        if v % 50 == 0:
            out.append(f'<text transform="translate(9 {y - 3:.1f}) rotate(-90)" font-size="8.5" fill="{c}">{v}</text>')
        y += 6.4; v -= 5
    out.append('</svg>')
    return ''.join(out)

def review_bar(dark=False, chips=2):
    C = counts()
    fg, mut, bd, bg = (('#1f2937', '#6b7280', '#d1d5db', '#fff') if not dark else ('#d6dae3', '#8b93a5', '#363d4d', '#1e2431'))
    ch = [f'{C["unnumbered"]} unnumbered pipe runs', '3 tags to confirm', '1 off-sheet line to check'][:chips]
    chip = ''.join(f'<span class="row" style="gap:7px;border:1px solid {bd};background:{bg};border-radius:5px;padding:3px 8px;margin-left:6px;color:{fg}"><span style="color:{mut}">‹</span><span class="dot"></span>{t}<span style="color:{mut}">›</span></span>' for t in ch)
    return f'<div class="row" style="font-size:11.5px;color:{fg};padding:0 10px;height:30px;white-space:nowrap"><b style="font-weight:400">{C["lines"]} lines traced</b><span style="color:{mut};margin-left:10px">To review</span>{chip}</div>'

def sheet_view(svg, w, h, ruler_start, v_start, dark=False, zoom=None):
    bg = '#e5e7eb' if not dark else '#11151d'
    btn = ('#fff', '#d1d5db', '#374151') if not dark else ('#252b38', '#3a4252', '#c9ced8')
    z = ''
    if zoom:
        z = f'<div class="row" style="position:absolute;bottom:10px;right:14px;background:#1f2532;color:#e5e7eb;border-radius:8px;padding:6px 12px;gap:16px;font-size:12px;box-shadow:0 4px 12px rgba(0,0,0,.3)"><span>–</span><span>{zoom}</span><span>+</span></div>'
    return (f'<div style="position:relative;width:{w}px;height:{h}px;overflow:hidden;background:{bg}">'
            f'<div style="position:absolute;left:0;top:0;width:{w}px">{ruler(w, ruler_start, dark)}</div>'
            f'<div style="position:absolute;left:0;top:18px">{vruler(h - 18, v_start, dark)}</div>'
            f'<div style="position:absolute;left:18px;top:18px;right:0;bottom:0;overflow:hidden">{svg}</div>'
            f'<div class="row" style="position:absolute;left:30px;top:30px;width:26px;height:26px;justify-content:center;border-radius:6px;background:{btn[0]};border:1px solid {btn[1]};color:{btn[2]};font-size:14px;box-shadow:0 1px 3px rgba(0,0,0,.12)">{ic("filt")}</div>{z}</div>')

def table(rw, cols, widths, dark=False, sel=(0, 0), first=2, fs=12, rowh=22, total_rows=None):
    if not dark:
        bg, fg, mut, grid, hd, hbg, selc, selbg = '#fff', '#1f2937', '#9ca3af', '#e5e7eb', '#111827', '#f3f4f6', '#16a34a', '#dcfce7'
    else:
        bg, fg, mut, grid, hd, hbg, selc, selbg = '#171b24', '#d6dae3', '#6b7385', '#2a303d', '#e5e7eb', '#1d222d', '#22c55e', '#1c3a2a'
    letters = 'ABCDEFG'
    gutter = 34
    th = f'<tr style="height:{rowh - 4}px;background:{hbg}"><td style="width:{gutter}px"></td>' + ''.join(
        f'<td style="width:{w}px;text-align:center;font-size:{fs - 3}px;color:{mut if k != sel[1] else selc};{"background:" + selbg + ";border-bottom:2px solid " + selc if k == sel[1] else ""}">{letters[k]}</td>' for k, w in enumerate(widths)) + '</tr>'
    th += f'<tr style="height:{rowh + 6}px;background:{bg}"><td></td>' + ''.join(
        f'<td style="padding:0 8px;font-weight:600;color:{hd};font-size:{fs}px"><div class="row" style="justify-content:space-between"><span>{c}</span>{"" if k == len(cols) - 1 else "<span style=\'border:1px solid " + grid + ";border-radius:3px;padding:0 2px;color:" + mut + ";font-size:" + str(fs - 2) + "px\'>" + ic("chev") + "</span>"}</div></td>' for k, c in enumerate(cols)) + '</tr>'
    trs = []
    n = total_rows or len(rw)
    for r in range(n):
        cells = rw[r] if r < len(rw) else [''] * len(cols)
        num = first + r
        is_sel = r == sel[0]
        g = f'<td style="text-align:center;color:{selc if is_sel else mut};font-size:{fs - 2}px;{"background:" + selbg if is_sel else ""}">{num}</td>'
        tds = ''
        for k, c in enumerate(cells[:len(cols)]):
            st = f'padding:0 8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:{widths[k]}px;'
            txt = escape(c)
            if c in ('Unnumbered',) or (k in (1, 2) and c in ('Drain', 'Flare header', 'N2 header')):
                st += f'color:{mut};font-style:italic;'
            if is_sel and k == sel[1]:
                st += f'outline:2px solid {selc};outline-offset:-2px;'
            tds += f'<td class="mono" style="{st}">{txt}</td>'
        trs.append(f'<tr style="height:{rowh}px">{g}{tds}</tr>')
    return (f'<table style="border-collapse:collapse;table-layout:fixed;background:{bg};color:{fg};font-size:{fs}px" class="tb">'
            f'<style>.tb td{{border-right:1px solid {grid};border-bottom:1px solid {grid}}}</style>{th}{"".join(trs)}</table>')

def sheet_tabs(dark=False, fs=11.5):
    C = counts()
    fg, mut, acc, bd = (('#374151', '#9ca3af', '#15803d', '#e5e7eb') if not dark else ('#c9ced8', '#6b7385', '#22c55e', '#2a303d'))
    tabs = [('Line list', C['lines']), ('Lines', C['lines']), ('Valves', C['valves']), ('Instruments', C['inst']), ('Equipment', C['equip']), ('Other', C['other'])]
    out = ''.join(f'<span style="padding:7px 14px;border-right:1px solid {bd};{"color:" + acc + ";border-bottom:3px solid " + acc + ";font-weight:500" if k == 0 else "color:" + fg}">{t} <span style="color:{mut};font-size:{fs - 2}px">{c}</span></span>' for k, (t, c) in enumerate(tabs))
    return out

def file_bar(dark=False, split=True, fs=12.5):
    if not dark:
        tabbg, fg, bar, seg, segon, bd = '#e5e7eb', '#1f2937', '#eceef2', '#f3f4f6', '#e5e7eb', '#d1d5db'
    else:
        tabbg, fg, bar, seg, segon, bd = '#1d222d', '#e5e7eb', '#171b24', '#1d222d', '#2a3040', '#363d4d'
    on = 'background:#1e2b55;border-color:#4f6bed;color:#c7d2fe' if dark else f'background:{segon}'
    return (f'<div class="row" style="background:{bar};height:28px;font-size:{fs}px;color:{fg}"><div class="row" style="gap:8px;padding:0 12px;height:100%;background:{tabbg};border-top:2px solid #4f6bed">{ic("menu", "color:#16a34a")}{NAME}<span style="opacity:.6">{ic("x")}</span></div></div>'
            f'<div class="row" style="background:{bar};height:38px;padding:0 10px;gap:8px;font-size:{fs}px;color:{fg}">'
            f'<div class="row" style="border:1px solid {bd};border-radius:7px;padding:2px;gap:2px;background:{seg}"><span class="row" style="gap:6px;padding:3px 10px;opacity:.7">{ic("folder")}Inputs</span><span class="row" style="gap:6px;padding:3px 10px;border-radius:5px;background:{segon};font-weight:500">{ic("doc")}Outputs</span></div>'
            + (f'<span class="row" style="gap:6px;padding:4px 10px;border:1px solid {bd};border-radius:7px;font-weight:600;{on}">{ic("split")}Split</span>' if split else '')
            + f'<span style="flex:1"></span><span class="row" style="gap:7px;background:#3b5bdb;color:#fff;border-radius:7px;padding:5px 12px;font-weight:600">{ic("dl")}Download {ic("chev")}</span></div>')

def formula(cell, val, dark=False, fs=12.5, find=True):
    if not dark:
        bg, inp, bd, fg, mut = '#eceef2', '#fff', '#d1d5db', '#111827', '#9ca3af'
    else:
        bg, inp, bd, fg, mut = '#171b24', '#11151d', '#2f3646', '#e5e7eb', '#6b7385'
    f = (f'<span class="row" style="gap:6px;background:{inp};border:1px solid {bd};border-radius:6px;padding:4px 10px;width:220px;color:{mut}">{ic("search")}Find (Ctrl+F)</span>'
         f'<span class="row" style="gap:5px;color:{fg}">{ic("sort")}Sort</span><span class="row" style="gap:5px;color:{mut}">{ic("filt")}Clear</span><span class="row" style="gap:5px;color:{fg}">{ic("fit")}Autofit</span>') if find else ''
    return (f'<div class="row" style="background:{bg};height:36px;padding:0 10px;gap:12px;font-size:{fs}px">'
            f'<span class="mono" style="background:{inp};border:1px solid {bd};border-radius:6px;padding:4px 10px;width:90px;color:{fg}">{cell}</span><i style="color:{mut};font-family:serif">fx</i>'
            f'<span class="mono" style="flex:1;background:{inp};border:1px solid {bd};border-radius:6px;padding:4px 10px;color:{fg};letter-spacing:.04em">{val}</span>{f}</div>')

def screen_traced(full):
    svg = draw(True).svg((40, 40, 940, 600))
    return HEAD + f'<body style="background:#f3f4f6"><div style="background:#eceef2;border-bottom:1px solid #e5e7eb">{review_bar()}</div>{sheet_view(svg, 900, 555, 0, 600)}</body>'

def screen_registers():
    rw = rows()
    sel_row = next(k for k, r in enumerate(rw) if r[0] == LINES['L1d']['no'])
    body = (file_bar() + formula(f'B{sel_row + 2}', escape(rw[sel_row][1]))
            + f'<div style="height:{585 - 28 - 38 - 36 - 34}px;overflow:hidden;background:#fff">' + table(rw, ['Line number', 'From', 'To', 'Valves', 'Instruments'], [170, 150, 150, 230, 175], sel=(sel_row, 1), total_rows=21) + '</div>'
            + f'<div class="row" style="height:34px;border-top:1px solid #e5e7eb;background:#f9fafb;font-size:11.5px;padding-left:4px">{sheet_tabs()}<span style="color:#6b7280;padding-left:12px">{counts()["lines"]} rows</span><span style="flex:1"></span><span class="row" style="gap:8px;color:#4b5563;padding-right:12px">–<span style="width:70px;height:4px;border-radius:2px;background:linear-gradient(90deg,#16a34a 55%,#d1d5db 55%)"></span>+ 100%</span></div>')
    return HEAD + f'<body style="background:#fff">{body}</body>'

def app_chrome(inner, w, h, explorer=True, props=True, fs=12):
    C = counts()
    top = (f'<div class="row" style="height:30px;background:#11151d;color:#c9ced8;font-size:{fs}px;padding:0 10px;gap:16px;border-bottom:1px solid #232937">'
           f'<span style="background:#3b5bdb;color:#fff;font-weight:700;border-radius:4px;padding:1px 4px;font-size:{fs - 2}px">Cd</span>'
           + ''.join(f'<span>{m}</span>' for m in ('File', 'Edit', 'View', 'Project', 'Drawing', 'Help'))
           + f'<span style="flex:1;text-align:center;color:#8b93a5;white-space:nowrap;overflow:hidden">Unit 300 – Demo plant &nbsp;›&nbsp; <b style="color:#e5e7eb;font-weight:500">{NAME}</b></span>'
           + f'<span class="row" style="gap:6px;border:1px solid #2f3646;border-radius:6px;padding:2px 8px;color:#8b93a5;width:150px">{ic("search")}Search<span style="flex:1"></span><span style="font-size:{fs - 3}px;border:1px solid #3a4252;border-radius:3px;padding:0 3px">Ctrl K</span></span>'
           + f'<span class="row" style="gap:6px"><span style="background:#4f6bed;color:#fff;border-radius:50%;width:20px;height:20px;font-size:{fs - 4}px;display:inline-flex;align-items:center;justify-content:center;font-weight:600">RM</span>Ravi Menon {ic("chev")}</span></div>'
           f'<div class="row" style="height:32px;background:#11151d;color:#9aa3b5;font-size:{fs + 3}px;padding:0 12px;gap:16px;border-bottom:1px solid #232937">'
           f'{ic("folder")}{ic("doc")}{ic("dl")}<span style="opacity:.4">↶ ↷</span>{ic("search")}'
           f'<span class="row" style="gap:6px;font-size:{fs}px;color:#e5e7eb;border:1px solid #2f3646;border-radius:6px;padding:2px 10px">{ic("play", "color:#22c55e")}Run</span></div>')
    exp = ''
    if explorer:
        items = [(0, 'folder', 'Unit 300 – Demo plant', '4'), (1, 'doc', 'DM water section 01', 'g'), (1, 'menu', NAME, 'g*'),
                 (1, 'layers', 'GA-PLAN-06', 'g'), (1, 'menu', 'PID-300 P&amp;ID set', 'g'), (0, 'folder', 'Unit 210 – Cooling water', '1'), (0, 'folder', 'Unit 120 – Utilities', '0')]
        li = ''
        for lvl, icon, t, m in items:
            sel = m.endswith('*')
            mark = '<span class="dot" style="background:#22c55e"></span>' if m.startswith('g') else f'<span style="color:#6b7385">{m}</span>'
            col = '#a78bfa' if icon == 'layers' else ('#22c55e' if icon == 'menu' else '#c9ced8')
            li += (f'<div class="row" style="gap:7px;padding:4px 10px 4px {10 + lvl * 18}px;{"background:#232a3a;" if sel else ""}white-space:nowrap">'
                   f'<span style="color:#6b7385">›</span><span style="color:{col}">{ic(icon)}</span><span style="flex:1;overflow:hidden;text-overflow:ellipsis">{t}</span>{mark}</div>')
        exp = (f'<div style="width:200px;background:#141821;border-right:1px solid #232937;color:#c9ced8;font-size:{fs}px;flex:none">'
               f'<div style="padding:8px 10px;font-size:{fs - 1}px;letter-spacing:.08em;color:#8b93a5">EXPLORER</div>'
               f'<div class="row" style="margin:0 8px 6px;gap:6px;border:1px solid #2f3646;border-radius:6px;padding:3px 8px;color:#6b7385;white-space:nowrap;overflow:hidden">{ic("search")}Filter projects and drawings</div>{li}</div>')
    pr = ''
    if props:
        def sec(t, kv):
            return (f'<div style="padding:6px 10px 2px;color:#8b93a5;letter-spacing:.06em;font-size:{fs - 1}px">⌄ {t}</div>'
                    + ''.join(f'<div class="row" style="padding:3px 10px 3px 22px"><span style="width:92px;color:#8b93a5;flex:none">{k}</span><span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{v}</span></div>' for k, v in kv))
        ok = lambda t: f'<span style="background:#173a26;color:#4ade80;border-radius:9px;padding:0 7px">● {t}</span>'
        pr = (f'<div style="width:220px;background:#141821;border-left:1px solid #232937;color:#d6dae3;font-size:{fs}px;flex:none">'
              f'<div style="padding:8px 10px;color:#8b93a5;letter-spacing:.06em;font-size:{fs - 1}px">PROPERTIES &nbsp;<span style="color:#c9ced8;letter-spacing:0">{NAME}</span></div>'
              + sec('DRAWING', [('Name', NAME), ('Type', 'P&amp;ID tags'), ('State', ok('Generated')), ('Sheet', 'PID-300-001'), ('Project', 'Unit 300 – Demo plant')])
              + sec('RESULT', [('Lines', C['lines']), ('Valves', C['valves']), ('Instruments', C['inst']), ('Manual edits', 'None'), ('Files', ok('Up to date'))])
              + sec('INPUT FILES', [('PID-300-001.pdf', '412 KB')])
              + sec('OUTPUT FILES', [('XLSX', '11 KB'), ('JSON', '19 KB')]) + '</div>')
    return (HEAD + f'<body style="background:#11151d;width:{w}px;height:{h}px"><div style="display:flex;flex-direction:column;height:100%">{top}'
            f'<div style="display:flex;flex:1;min-height:0">{exp}<div style="flex:1;min-width:0;display:flex;flex-direction:column">{inner}</div>{pr}</div>'
            f'<div class="row" style="height:22px;background:#11151d;border-top:1px solid #232937;color:#8b93a5;font-size:{fs - 1}px;padding:0 10px;gap:6px"><span class="dot" style="background:#22c55e"></span>Ready<span style="flex:1"></span>Outputs</div></div></body>')

def split_pane(w, h, sheet_w, view, cols, widths, fs=12, zoom='42%', chips=1):
    svg = draw(True).svg(view)
    rw = rows()
    left = f'<div style="width:{sheet_w}px;flex:none;background:#171b24;border-right:1px solid #232937"><div style="background:#171b24">{review_bar(True, chips)}</div>{sheet_view(svg, sheet_w, h - 30, 100, 700, True, zoom)}</div>'
    tw = w - sheet_w
    right = (f'<div style="width:{tw}px;overflow:hidden;background:#171b24">' + formula('A2', escape(rw[0][0]), True, fs, find=False)
             + f'<div class="row" style="background:#171b24;padding:0 10px 6px;gap:12px;font-size:{fs}px;color:#8b93a5"><span class="row" style="flex:1;gap:6px;border:1px solid #2f3646;border-radius:6px;padding:4px 10px">{ic("search")}Find (Ctrl+F)</span>{ic("sort")}{ic("filt")}{ic("fit")}</div>'
             + f'<div style="height:{h - 36 - 34 - 34}px;overflow:hidden">' + table(rw, cols, widths, True, sel=(0, 0), fs=fs, rowh=int(fs * 1.9), total_rows=40) + '</div>'
             + f'<div class="row" style="height:34px;border-top:1px solid #2a303d;font-size:{fs}px;white-space:nowrap;overflow:hidden">{sheet_tabs(True, fs)}</div></div>')
    return f'<div style="display:flex;height:{h}px">{left}{right}</div>'

def screen_studio():
    W, H = 1200, 750
    inner = file_bar(True) + split_pane(W - 420, H - 30 - 32 - 22 - 66, 400, (40, 50, 760, 1000), ['Line number', 'From', 'To', 'Valves'], [130, 100, 110, 260], fs=12)
    return app_chrome(inner, W, H)

def screen_tablet():
    W, H = 900, 626
    side = '<div style="width:22px;background:#141821;border-right:1px solid #232937;color:#8b93a5;font-size:10px;writing-mode:vertical-rl;transform:rotate(180deg);padding:10px 0;letter-spacing:.12em;text-align:end">EXPLORER &nbsp;' + ic('folder') + '</div>'
    pane = split_pane(W - 22, H - 30 - 32 - 22 - 66, 360, (40, 50, 640, 980), ['Line number', 'From', 'To'], [140, 120, 120], fs=12.5, zoom='21%')
    inner = f'<div style="display:flex;height:100%">{side}<div style="flex:1;min-width:0">{file_bar(True)}{pane}</div></div>'
    return app_chrome(inner, W, H, explorer=False, props=False)

def screen_phone():
    C = counts()
    rw = rows()
    cards = ''.join(f'<div style="background:#fff;border:1px solid #e5e7eb;border-radius:16px;padding:16px 18px;margin:0 14px 10px"><div class="row" style="justify-content:space-between">'
                    f'<b class="mono" style="font-size:19px;font-weight:500;color:#111827">{escape(r[0])}</b><span style="color:#9ca3af;font-size:13px">Sheet 1</span></div>'
                    f'<div style="margin-top:6px;font-size:15px;color:{"#9ca3af" if r[0] == "Unnumbered" else "#374151"}">{escape(r[1])} → {escape(r[2])}</div></div>' for r in rw[:7])
    pill = lambda t, c, on=False: f'<span style="flex:none;border-radius:20px;padding:8px 16px;font-size:15px;font-weight:500;{"background:#111827;color:#fff" if on else "background:#fff;border:1px solid #d1d5db;color:#111827"}">{t} <span style="opacity:.6;font-size:13px">{c}</span></span>'
    return (HEAD + '<body style="background:#f3f4f6;width:450px;height:974px;position:relative">'
            f'<div class="row" style="padding:18px 14px 10px;gap:12px"><span style="font-size:22px">{ic("back")}</span><div style="flex:1;min-width:0"><div style="font-size:19px;font-weight:600;color:#111827">{NAME}</div>'
            f'<div style="font-size:14px;color:#6b7280;white-space:nowrap">Unit 300 – Demo plant · <span class="dot" style="background:#22c55e"></span> Generated</div></div><span style="font-size:20px">{ic("info")}</span><span style="font-size:20px;color:#6b7280">{ic("more")}</span></div>'
            '<div class="row" style="margin:6px 14px 14px;background:#e5e7eb;border-radius:12px;padding:4px"><span style="flex:1;text-align:center;padding:9px;font-size:16px;color:#4b5563">Inputs</span><span style="flex:1;text-align:center;padding:9px;font-size:16px;background:#fff;border-radius:9px;font-weight:600;box-shadow:0 1px 3px rgba(0,0,0,.1)">Outputs</span></div>'
            f'<div class="row" style="gap:8px;padding:0 14px 12px;overflow:hidden">{pill("Line list", C["lines"], True)}{pill("Lines", C["lines"])}{pill("Valves", C["valves"])}{pill("Instruments", C["inst"])}</div>'
            f'<div class="row" style="gap:8px;padding:0 14px 14px"><span class="row" style="flex:1;gap:8px;background:#e9eaee;border-radius:12px;padding:11px 14px;color:#6b7280;font-size:16px">{ic("search")}Search line list</span>'
            + ''.join(f'<span style="background:#e9eaee;border-radius:12px;padding:11px 13px;font-size:17px">{ic(k)}</span>' for k in ('filt', 'sort', 'more')) + '</div>'
            f'<div style="border-top:1px solid #e5e7eb;padding-top:12px">{cards}</div>'
            f'<div class="row" style="position:absolute;left:0;right:0;bottom:0;height:72px;background:#f3f4f6;border-top:1px solid #e5e7eb;padding:0 18px"><span style="font-size:22px;color:#374151">{ic("hist")}</span><span style="flex:1"></span>'
            f'<span class="row" style="gap:10px;background:#3b5bdb;color:#fff;border-radius:28px;padding:13px 26px;font-size:18px;font-weight:600">{ic("dl")}Download</span></div></body>')


# ── render ───────────────────────────────────────────────────────────────
def png_size(p):
    with open(p, 'rb') as f:
        d = f.read(24)
    return struct.unpack('>II', d[16:24])

def to_jpg(png, jpg, q=4):
    import av
    src = av.open(png)
    frame = next(src.decode(video=0))
    o = av.open(jpg, 'w', format='image2')
    st = o.add_stream('mjpeg')
    st.width, st.height, st.pix_fmt = frame.width, frame.height, 'yuvj444p'
    st.codec_context.options = {'qmin': str(q), 'qmax': str(q)}
    for p in st.encode(frame.reformat(format='yuvj444p')):
        o.mux(p)
    for p in st.encode():
        o.mux(p)
    o.close(); src.close()

SHOTS = [('pnid-traced', screen_traced, 900, 585, 2), ('pnid-registers', screen_registers, 900, 585, 2),
         ('studio-pnid', screen_studio, 1200, 750, 1.5), ('studio-tablet', screen_tablet, 900, 626, 2),
         ('studio-phone', screen_phone, 450, 974, 2)]

def main():
    if not CHROME:
        sys.exit('Chrome not found')
    tmp = tempfile.mkdtemp(prefix='pnid-shots-')
    only = sys.argv[1:]
    for name, fn, w, h, dsf in SHOTS:
        if only and name not in only:
            continue
        page = os.path.join(tmp, name + '.html')
        with open(page, 'w', encoding='utf-8') as f:
            f.write(fn(True) if fn is screen_traced else fn())
        png = os.path.join(tmp, name + '.png')
        subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--force-device-scale-factor={dsf}',
                        f'--window-size={w},{h}', '--virtual-time-budget=8000', f'--screenshot={png}', 'file:///' + page.replace('\\', '/')],
                       check=True, capture_output=True)
        to_jpg(png, os.path.join(OUT, name + '.jpg'))
        print(name, png_size(png), png)

if __name__ == '__main__':
    main()
