#!/usr/bin/env python3
"""Render one issue of a personal newspaper as a classic broadsheet PDF.
usage: render_pdf.py EDITION.json OUT.pdf [--name NAME] [--dateline TEXT] [--no N] [--fonts DIR]
       render_pdf.py EDITION.json --play   (adds the playable puzzles to the issue file for the web page)
needs: pip install weasyprint ; fonts are fetched from github.com/google/fonts (OFL) if missing.
Every desk starts on a new page; the space left at the end of each desk is filled with period
advertisements. Up to three "Puzzles & Pastimes" pages follow (the issue supplies the words; the grids
are generated here).
       render_pdf.py EDITION.json --reprints DIR   (one "print this article" PDF per story, with its red thread)"""
import json, re, sys, os, html, argparse, datetime, urllib.request

FONTS = {
 'OldStandard-Regular.ttf': 'ofl/oldstandardtt/OldStandard-Regular.ttf',
 'OldStandard-Italic.ttf': 'ofl/oldstandardtt/OldStandard-Italic.ttf',
 'OldStandard-Bold.ttf': 'ofl/oldstandardtt/OldStandard-Bold.ttf',
 'UnifrakturMaguntia-Book.ttf': 'ofl/unifrakturmaguntia/UnifrakturMaguntia-Book.ttf',
 'IMFeENrm28P.ttf': 'ofl/imfellenglish/IMFeENrm28P.ttf',
 'IMFeENit28P.ttf': 'ofl/imfellenglish/IMFeENit28P.ttf',
 'IMFeENsc28P.ttf': 'ofl/imfellenglishsc/IMFeENsc28P.ttf',
 'IMFePIrm28P.ttf': 'ofl/imfelldwpica/IMFePIrm28P.ttf',
}
# defaults, used after the issue's own ads run out (all invented)
ADS = [
 {"head": "Dr. Hashworth’s Celebrated CHECKSUM TONIC", "body": "For the Prompt Relief of Tampered Tarballs, Typosquat Fever & Dependency Confusion. Recommended by Leading Maintainers.", "small": "25¢ the bottle · Sold by all Respectable Registries"},
 {"head": "PINWELL & SONS", "body": "Purveyors of Fine Hand-Pinned Commit Hashes. Forty Hexadecimal Characters, each one Inspected by Lamplight. No Tags Accepted.", "small": "By Appointment · Est. 1904"},
 {"head": "Is your Lockfile LOOSE?", "body": "Try BRACEWELL’S REPRODUCIBLE CORSET for Builds. Same Inputs, Same Figure, Every Time. Endorsed by the Better Class of Pipeline.", "small": "Satisfaction Guaranteed or Bytes Refunded"},
 {"head": "MIDNIGHT OIL", "body": "The On-Call Engineer’s Lamp. Burns Clean Through Any Incident, However Protracted.", "small": "Pager not included"},
 {"head": "Professor Kev’s ALMANACK", "body": "Of Exploited Vulnerabilities, with Due Dates for Every Household. Revised Daily. Indispensable.", "small": "Ask your Newsagent"},
 {"head": "THE FARADAY FEDORA", "body": "Fashionable Protection from Wireless Eavesdroppers & Idle Gossip. In Black, Grey & Tweed.", "small": "Milliners to the Discerning Defender"},
 {"head": "A Public Notice", "body": "ROTATE YOUR CREDENTIALS weekly, as Grandmother did. A Clean Secret is a Happy Secret.", "small": "By Order of the Committee"},
 {"head": "The Improved SIGNET RING", "body": "Seal your Releases as the Gentlemen of the Continent do. Each Impression Entered in a Public Ledger, Free of Charge.", "small": "Jewellers to the Trade"},
 {"head": "FUZZWORTH’S Patent Random Input Engine", "body": "Feeds your Parsers Ten Thousand Curiosities an Hour. Finds the Crack before the Burglar does.", "small": "Demonstrations Daily · Second Floor"},
 {"head": "Sleep Soundly!", "body": "With MORPHEUS BRAND Rate Limiters fitted to every Door of your Service. The Hordes may Knock; few shall Enter.", "small": "Fitted in a Single Afternoon"},
 {"head": "The Gentleman’s SBOM", "body": "A Complete Inventory of your Dependencies, and of theirs, Bound in Calfskin. Suitable for any Auditor.", "small": "Stationers · Bookbinders"},
 {"head": "EMBARGO-TIGHT Strongboxes", "body": "Keep a Secret for Ninety Days or your Money Back. Unpickable by Press, Rival or Idle Correspondent.", "small": "Locksmiths to Discreet Persons"},
 {"size": "large", "head": "Dr. Hashworth’s Celebrated CHECKSUM TONIC", "body": "The Scientific Marvel of the Age, now in its Fortieth Printing. A Single Spoonful at Every Download restores Confidence to the most Nervous of Pipelines.", "lines": ["Detects Tampering in the Tarball", "Banishes Typosquat Fever", "Soothes Dependency Confusion", "Approved by Three Registries"], "small": "Large bottle 50¢ · Beware of Imitations"},
 {"size": "large", "head": "The GRAND REPRODUCIBLE BUILD EXHIBITION", "body": "See the Same Sources yield the Same Binary, Twice, before your very Eyes! Bring your own Compiler; leave with your Faith Restored.", "lines": ["Daily Demonstrations at Ten and Four", "Lectures on the Hermetic Sandbox", "Refreshments in the Hash Pavilion"], "small": "Admission Free to Maintainers · All Others 10¢"},
 {"size": "large", "head": "Why Suffer the PAGER?", "body": "Thousands of Grateful Engineers now sleep Soundly through the Night, thanks to MORROW’S PATENT ALERT DAMPER, which silences all but the Truly Grave.", "lines": ["“I slept eight hours. The servers did too.” — An Engineer, Laval", "“My family recognises me again.” — A Site Reliability Man"], "small": "Sold in Brown Paper · Discreetly Posted"},
 {"size": "large", "head": "ROTATE! ROTATE! ROTATE!", "body": "The Committee for Hygienic Secrets reminds the Public that a Credential left Unturned is an Invitation to Every Rogue in the City.", "lines": ["Weekly for Tokens", "Monthly for Keys", "At Once, if Ever Pasted in Chat"], "small": "A Public Service of this Paper"},
]
NOTICES = [
 {"head": "LOST", "body": "One private key, answering to “id_rsa”. Last seen in a public repository. Reward. No questions asked."},
 {"head": "FOUND", "body": "A forgotten S3 bucket, open to all comers. Owner may claim it by proving it is theirs, and by locking it."},
 {"head": "TO LET", "body": "Spare CPU cycles, nightly. Suit a quiet fuzzer. Apply at the server room, ring twice."},
 {"head": "NOTICE", "body": "The 3 a.m. pager will henceforth ring only for matters of genuine consequence. By order."},
 {"head": "PERSONAL", "body": "M. — The embargo lifts Tuesday. Bring the patch. Wear the hat. — F."},
 {"head": "FOR SALE", "body": "Antique password, eight characters, never rotated. Some wear. Offers."},
 {"head": "WANTED", "body": "A second maintainer for a much-used library. No wages; boundless gratitude. Apply within."},
 {"head": "THANKS", "body": "To the anonymous reporter of the overflow in the parser. You know who you are. We do not."},
]
XREF = re.compile(r'\[\[(\d{4}-\d{2}-\d{2}(?:-\d+)?)\|([a-z]+(?::\d+)?)\|([^\]]+)\]\]')
e = lambda t: html.escape(str(t or ''), quote=True)
unlink = lambda t: XREF.sub(lambda m: m.group(3), str(t or ''))
SEV = {'critical': 'Critical', 'high': 'High', 'watch': 'Watch'}

def paras(t):
    return ''.join(f'<p>{e(p.strip())}</p>' for p in re.split(r'\n\s*\n', unlink(t)) if p.strip())

def ensure_fonts(d):
    os.makedirs(d, exist_ok=True)
    for f, src in FONTS.items():
        fp = os.path.join(d, f)
        if not os.path.exists(fp):
            try: urllib.request.urlretrieve('https://raw.githubusercontent.com/google/fonts/main/' + src, fp)
            except Exception as x: print('font missing:', f, x, file=sys.stderr)

def article(it, lead=False):
    tags = ([SEV[it['severity']]] if it.get('severity') in SEV else []) + list((it.get('tags') or [])[:3])
    h = f'<article class="{"lead" if lead else "story"}">'
    if lead and it.get('kicker'): h += f'<div class="kicker">{e(it["kicker"])}</div>'
    if tags: h += f'<div class="tags">{e(" · ".join(tags))}</div>'
    h += f'<h2>{e(it.get("title"))}</h2>' if lead else f'<h3>{e(it.get("title"))}</h3>'
    if it.get('why'): h += f'<div class="deck">{e(unlink(it["why"]))}</div>'
    h += '<div class="rule"></div>' + paras(it.get('body'))
    tech = it.get('tech') or it.get('detail')
    if tech or it.get('deep'):
        h += '<p class="techk">Technical Detail</p>' + paras(tech)
        if it.get('pull'): h += f'<blockquote>{e(unlink(it["pull"]))}</blockquote>'
        h += paras(it.get('deep'))
    if it.get('take'): h += f'<div class="take"><p class="techk">The Editor’s Take</p>{paras(it["take"])}</div>'
    src = [s for s in (it.get('sources') or []) if s and str(s.get('url', '')).startswith('http')]
    if src: h += '<p class="src">Sources: ' + ' · '.join(f'<a href="{e(s["url"])}">{e(s.get("label") or s["url"])}</a>' for s in src) + '</p>'
    return h + '<div class="dingbat">⁂</div></article>'

def ad(a):
    small = f'<div class="adsmall">{e(a.get("small"))}</div>' if a.get('small') else ''
    return (f'<div class="ad"><div class="adin"><div class="orn">❦</div><div class="adhead">{e(a.get("head"))}</div>'
            f'<div class="adbody">{e(a.get("body"))}</div>{small}<div class="orn">❧</div></div></div>')

LAYOUTS = [[4], [2, 2], [3, 1], [1, 3], [2, 1, 1], [1, 1, 2], [1, 2, 1], [1, 1, 1, 1]]
def wide_ad(a, span):
    lines = ''.join(f'<li>{e(x)}</li>' for x in (a.get('lines') or [])) if span > 1 else ''
    small = f'<div class="adsmall">{e(a.get("small"))}</div>' if a.get('small') else ''
    return (f'<div class="ad w{span}"><div class="adin"><div class="orn">❦</div><div class="adhead">{e(a.get("head"))}</div>'
            f'<div class="adbody">{e(a.get("body"))}</div>{f"<ul class=adlines>{lines}</ul>" if lines else ""}{small}<div class="orn">❧</div></div></div>')
def ad_row(cells):
    return ('<table class="adrow"><colgroup><col><col><col><col></colgroup><tr>'
            + ''.join(f'<td colspan="{span}">{html_}</td>' for span, html_ in cells) + '</tr></table>')

def notice(n):
    return f'<div class="notice"><b>{e(n.get("head"))}.</b> {e(n.get("body"))}</div>'

CSS = '''
@font-face{font-family:Std;src:url(@F@OldStandard-Regular.ttf)}
@font-face{font-family:Std;font-style:italic;src:url(@F@OldStandard-Italic.ttf)}
@font-face{font-family:Std;font-weight:bold;src:url(@F@OldStandard-Bold.ttf)}
@font-face{font-family:Fraktur;src:url(@F@UnifrakturMaguntia-Book.ttf)}
@font-face{font-family:Fell;src:url(@F@IMFeENrm28P.ttf)}
@font-face{font-family:Fell;font-style:italic;src:url(@F@IMFeENit28P.ttf)}
@font-face{font-family:FellSC;src:url(@F@IMFeENsc28P.ttf)}
@font-face{font-family:Pica;src:url(@F@IMFePIrm28P.ttf)}
@page{size:Letter;margin:.5in .42in .5in;background:#f4ecd9;
  @top-center{content:"@HEAD@  ·  PAGE " counter(page);font:7pt FellSC;letter-spacing:.12em;color:#3a332a;border-bottom:.5pt solid #3a332a;width:100%;padding-bottom:3pt;margin-bottom:6pt}
  @bottom-center{content:"❧";font:9pt Fell;color:#6b604f}}
@page:first{@top-center{content:none;border:0}}
html{color:#1c1813;font:8.2pt/1.3 Std,serif;hyphens:auto;text-align:justify}
body{margin:0}
a{color:inherit;text-decoration:none}
.mast{border-bottom:3pt double #1c1813;margin-bottom:8pt}
.ears{width:100%;border-collapse:collapse}
.ear{width:1.45in;font:7pt/1.3 Fell;text-align:center;border:.6pt solid #1c1813;padding:5pt 6pt;vertical-align:middle}
.ear b{font:7.5pt FellSC;letter-spacing:.06em}
.name{text-align:center;padding:0 10pt}
.vol{font:7pt FellSC;letter-spacing:.2em;color:#4a4237}
h1{font:44pt/1 Fraktur;margin:2pt 0 4pt;letter-spacing:.01em;white-space:nowrap}
.dateline{display:flex;justify-content:space-between;border-top:.6pt solid #1c1813;border-bottom:.6pt solid #1c1813;margin-top:4pt;padding:2.5pt 2pt;font:7.5pt FellSC;letter-spacing:.14em}
.front{width:100%;border-collapse:collapse;margin-bottom:8pt}
.front td{vertical-align:top}
.leadcol{width:74%;padding-right:10pt;border-right:.6pt solid #1c1813}
.leadcol article{column-count:3;column-gap:11pt;column-rule:.4pt solid #8c8170}
.rail{padding-left:10pt}
article.lead h2{column-span:all;font:bold 21pt/1.08 Std;text-align:center;margin:2pt 0 4pt;hyphens:manual}
article.lead .kicker{column-span:all;text-align:center;font:8pt FellSC;letter-spacing:.2em}
article.lead .tags,article.lead .rule{column-span:all}
article.lead .deck{column-span:all;font:italic 10.5pt/1.3 Std;text-align:center;margin:0 .5in 5pt}
.tags{font:6.6pt FellSC;letter-spacing:.14em;text-align:center;color:#4a4237;margin-bottom:2pt}
h3{font:bold 11pt/1.12 Std;text-align:center;margin:0 0 3pt;hyphens:manual}
.deck{font:italic 8.6pt/1.28 Std;text-align:center;margin:0 4pt 4pt}
.rule{border-top:.5pt solid #1c1813;width:30%;margin:3pt auto 5pt}
p{margin:0 0 4pt;text-indent:1em;orphans:2;widows:2}
.rule+p,.techk+p,blockquote+p{text-indent:0}
.techk{break-after:avoid;font:6.8pt FellSC;letter-spacing:.16em;text-align:center;text-indent:0;margin:6pt 0 3pt}
.techk::before,.techk::after{content:" — "}
blockquote{break-inside:avoid;margin:6pt 2pt;padding:5pt 0;border-top:1.2pt solid #1c1813;border-bottom:.5pt solid #1c1813;font:italic 10pt/1.25 Std;text-align:center;hyphens:manual}
.take{border:.6pt solid #1c1813;padding:4pt 6pt 1pt;margin:6pt 0;background:#efe5cf}
.src{font:6.6pt/1.3 Std;color:#4a4237;text-indent:0;text-align:left;margin-top:3pt}
.dingbat{text-align:center;font:9pt Fell;color:#6b604f;margin:3pt 0 9pt}
article.story h3,article.story .tags,article.story .deck{break-after:avoid}
section.sec{break-before:page}
.sechead{text-align:center;border-top:2.5pt double #1c1813;border-bottom:.6pt solid #1c1813;padding:3pt 0 2pt;margin:0 0 3pt;break-after:avoid}
.sechead span{font:12pt FellSC;letter-spacing:.24em}
.sechead span::before{content:"❦  "}.sechead span::after{content:"  ❦"}
.secdek{font:italic 8pt Fell;text-align:center;margin-bottom:6pt;color:#4a4237;break-after:avoid}
.cols{column-count:4;column-gap:11pt;column-rule:.4pt solid #8c8170}
.adrow{width:100%;table-layout:fixed;border-collapse:separate;border-spacing:0;margin:8pt 0 0;break-inside:avoid;border-top:1.5pt double #1c1813;padding-top:6pt}
.adrow td{vertical-align:top;padding:0 5.5pt}.adrow td:first-child{padding-left:0}.adrow td:last-child{padding-right:0}
.adrow .ad{margin:0;height:100%}
.ad.w2 .adhead{font-size:19pt}.ad.w3 .adhead,.ad.w4 .adhead{font-size:25pt}
.ad.w2 .adbody,.ad.w3 .adbody,.ad.w4 .adbody{font-size:9.2pt;margin:3pt 8pt 4pt}
.ad.w3 .adbody,.ad.w4 .adbody{font-size:10pt;margin:3pt .4in 5pt}
.adlines{list-style:none;margin:2pt 0 4pt;padding:0;font:8.4pt/1.35 FellSC;letter-spacing:.06em}
.adlines li::before{content:"☞ "}
.ad.w4 .adlines li{display:inline}.ad.w4 .adlines li+li::before{content:"  ✦  "}
.notice.row{margin:0;border:0;border-top:.4pt solid #1c1813;border-bottom:.4pt solid #1c1813}

.box{border:.6pt solid #1c1813;padding:5pt 6pt;margin-bottom:8pt}
.boxh{font:8.5pt FellSC;letter-spacing:.14em;text-align:center;border-bottom:1.5pt double #1c1813;padding-bottom:2pt;margin-bottom:4pt}
a.ix{display:block;font:7.8pt/1.55 Std;text-align:left;hyphens:manual}
a.ix::after{content:leader('.') " p. " target-counter(attr(href), page)}
.todo{margin:0;padding-left:12pt;font:7.4pt/1.3 Std;text-align:left}.todo li{margin-bottom:3pt}
.ednote{font:italic 7.6pt/1.3 Std;text-indent:0}
.ad{break-inside:avoid;border:2.4pt double #1c1813;padding:2pt;margin:2pt 0 9pt}
.adin{border:.5pt solid #1c1813;padding:5pt 6pt;text-align:center;text-align-last:center}
.orn{font:10pt Fell;line-height:1}
.adhead{font:13pt/1.05 Pica;margin:3pt 0;letter-spacing:.01em;hyphens:manual}
.adbody{font:italic 8pt/1.25 Fell;margin:2pt 0 3pt;hyphens:manual}
.adsmall{font:6.5pt FellSC;letter-spacing:.14em;border-top:.4pt solid #1c1813;padding-top:2pt;margin-top:2pt}
.notice{break-inside:avoid;font:7.4pt/1.28 Fell;text-align:left;border-top:.4pt solid #1c1813;border-bottom:.4pt solid #1c1813;padding:3pt 1pt;margin:0 0 6pt;hyphens:manual}
.notice b{font:7.6pt FellSC;letter-spacing:.08em;font-weight:normal}
.quiet{font:italic 8pt Std;text-align:center}
.colophon{margin-top:10pt;border-top:3pt double #1c1813;padding-top:4pt;font:6.8pt FellSC;letter-spacing:.12em;text-align:center}
'''

import random, base64, string, time
from collections import Counter


# ---------------------------------------------------------------- sudoku (9x9 and 16x16 hex)
def _units(n, b):
    return n, b, (1 << n) - 1

def _solve(grid, n, b, limit=2, rng=None):
    """Count solutions up to `limit` (MRV backtracking on bitmasks). With rng, returns the first
    solution found with candidates tried in random order (used to make full grids)."""
    full = (1 << n) - 1
    rows, cols, boxes = [0] * n, [0] * n, [0] * n
    g = list(grid)
    for i, v in enumerate(g):
        if v:
            r, c = divmod(i, n); m = 1 << (v - 1)
            rows[r] |= m; cols[c] |= m; boxes[(r // b) * b + c // b] |= m
    empt = [i for i, v in enumerate(g) if not v]
    found = []
    def rec():
        best, bm, bc = -1, 0, 99
        for i in empt:
            if g[i]: continue
            r, c = divmod(i, n)
            m = full & ~(rows[r] | cols[c] | boxes[(r // b) * b + c // b])
            k = m.bit_count()
            if k < bc:
                best, bm, bc = i, m, k
                if k <= 1: break
        if best < 0:
            found.append(list(g)); return len(found) >= limit
        if bc == 0: return False
        r, c = divmod(best, n); bx = (r // b) * b + c // b
        cands = [d for d in range(n) if bm >> d & 1]
        if rng: rng.shuffle(cands)
        for d in cands:
            m = 1 << d
            g[best] = d + 1; rows[r] |= m; cols[c] |= m; boxes[bx] |= m
            if rec(): return True
            g[best] = 0; rows[r] &= ~m; cols[c] &= ~m; boxes[bx] &= ~m
        return False
    rec()
    return found

def _singles_only(grid, n, b):
    """True if naked and hidden singles alone solve it (our 'medium')."""
    full = (1 << n) - 1; g = list(grid)
    units = [[r * n + c for c in range(n)] for r in range(n)] + [[r * n + c for r in range(n)] for c in range(n)]
    units += [[(br + r) * n + bc + c for r in range(b) for c in range(b)] for br in range(0, n, b) for bc in range(0, n, b)]
    peers = [set() for _ in range(n * n)]
    for u in units:
        for i in u: peers[i].update(u)
    for i in range(n * n): peers[i].discard(i)
    while True:
        prog = False
        cand = {}
        for i in range(n * n):
            if g[i]: continue
            m = full
            for p in peers[i]:
                if g[p]: m &= ~(1 << (g[p] - 1))
            if m == 0: return False
            cand[i] = m
            if m.bit_count() == 1: g[i] = m.bit_length(); prog = True
        if not cand: return True
        if prog: continue
        for u in units:
            for d in range(n):
                spots = [i for i in u if not g[i] and cand.get(i, 0) >> d & 1]
                if len(spots) == 1 and not g[spots[0]]: g[spots[0]] = d + 1; prog = True
        if not prog: return False

def make_sudoku(n=9, level='medium', seed=0, budget=25.0):
    b = int(n ** .5); rng = random.Random(seed)
    sol = _solve([0] * n * n, n, b, limit=1, rng=rng)[0]
    puz = list(sol); cells = list(range(n * n)); rng.shuffle(cells)
    target = {9: {'medium': 30, 'hard': 0}, 16: {'medium': 140, 'hard': 112}}[n][level]
    t0 = time.time()
    for i in cells:
        if sum(1 for v in puz if v) <= target or time.time() - t0 > budget: break
        j = n * n - 1 - i   # keep it symmetric, like a printed puzzle
        keep = puz[i], puz[j]; puz[i] = puz[j] = 0
        if len(_solve(puz, n, b, 2)) != 1: puz[i], puz[j] = keep
        elif n == 9 and level == 'medium' and not _singles_only(puz, n, b): puz[i], puz[j] = keep
    return puz, sol

def sudoku_html(puz, n, cls='', sym=None):
    sym = sym or (lambda v: str(v))
    b = int(n ** .5); rows = []
    for r in range(n):
        tds = []
        for c in range(n):
            v = puz[r * n + c]; k = []
            if c % b == 0: k.append('bl')
            if r % b == 0: k.append('bt')
            if c == n - 1: k.append('br')
            if r == n - 1: k.append('bb')
            tds.append(f'<td class="{" ".join(k)}">{e(sym(v)) if v else ""}</td>')
        rows.append('<tr>' + ''.join(tds) + '</tr>')
    return f'<table class="sdk {cls}">' + ''.join(rows) + '</table>'

HEXSYM = lambda v: '0123456789ABCDEF'[v - 1]

# ---------------------------------------------------------------- crossword (free-form, from a word list)
def _layout(words, rng, maxw, maxh):
    g = {}; placed = []
    def fits(w, r, c, dr, dc):
        L = len(w); cross = 0
        er, ec = r + dr * (L - 1), c + dc * (L - 1)
        if (r - dr, c - dc) in g or (er + dr, ec + dc) in g: return -1
        for k, ch in enumerate(w):
            rr, cc = r + dr * k, c + dc * k
            have = g.get((rr, cc))
            if have:
                if have != ch: return -1
                cross += 1
            else:
                if (rr + dc, cc + dr) in g or (rr - dc, cc - dr) in g: return -1
        rs = [p[0] for p in g] + [r, er]; cs = [p[1] for p in g] + [c, ec]
        if max(rs) - min(rs) + 1 > maxh or max(cs) - min(cs) + 1 > maxw: return -1
        return cross
    first = words[0]
    for k, ch in enumerate(first): g[(0, k)] = ch
    placed.append((first, 0, 0, 0, 1))
    left = words[1:]
    for _ in range(3):
        rest = []
        for w in left:
            opts = []
            for (pr, pc), ch in list(g.items()):
                for k, wc in enumerate(w):
                    if wc != ch: continue
                    for dr, dc in ((0, 1), (1, 0)):
                        r, c = pr - dr * k, pc - dc * k
                        s = fits(w, r, c, dr, dc)
                        if s > 0: opts.append((s + rng.random() * .5, r, c, dr, dc))
            if opts:
                s, r, c, dr, dc = max(opts)
                for k, ch in enumerate(w): g[(r + dr * k, c + dc * k)] = ch
                placed.append((w, r, c, dr, dc))
            else: rest.append(w)
        left = rest
        if not left: break
    return g, placed

def make_crossword(entries, seed=0, maxw=17, maxh=17, tries=400):
    """entries: [(answer, clue)]. Returns the best free-form layout found."""
    rng = random.Random(seed)
    clean = [(''.join(ch for ch in a.upper() if ch.isalpha()), cl) for a, cl in entries]
    clue = {a: cl for a, cl in clean}
    best = None
    for t in range(tries):
        ws = sorted(clue, key=lambda w: -len(w))
        head = ws[:3]; rng.shuffle(head); tail = ws[3:]; rng.shuffle(tail)
        g, placed = _layout(head + tail, rng, maxw, maxh)
        rs = [p[0] for p in g]; cs = [p[1] for p in g]
        area = (max(rs) - min(rs) + 1) * (max(cs) - min(cs) + 1)
        cross = sum(1 for p in g if ((p[0], p[1] - 1) in g or (p[0], p[1] + 1) in g) and ((p[0] - 1, p[1]) in g or (p[0] + 1, p[1]) in g))
        score = (len(placed), cross, -area)
        if not best or score > best[0]: best = (score, g, placed)
    _, g, placed = best
    r0 = min(p[0] for p in g); c0 = min(p[1] for p in g)
    g = {(r - r0, c - c0): ch for (r, c), ch in g.items()}
    placed = [(w, r - r0, c - c0, dr, dc) for w, r, c, dr, dc in placed]
    H = max(p[0] for p in g) + 1; W = max(p[1] for p in g) + 1
    starts = sorted({(r, c) for _, r, c, _, _ in placed})
    num = {p: i + 1 for i, p in enumerate(starts)}
    across = sorted((num[(r, c)], clue[w], len(w), w) for w, r, c, dr, dc in placed if dc)
    down = sorted((num[(r, c)], clue[w], len(w), w) for w, r, c, dr, dc in placed if dr)
    unused = [a for a in clue if a not in {p[0] for p in placed}]
    return dict(g=g, W=W, H=H, num=num, across=across, down=down, unused=unused)

def crossword_html(cw, cell='.36in', solution=False):
    rows = []
    for r in range(cw['H']):
        tds = []
        for c in range(cw['W']):
            ch = cw['g'].get((r, c))
            if not ch: tds.append('<td class="x"></td>'); continue
            n = cw['num'].get((r, c))
            tds.append(f'<td class="l">{f"<i>{n}</i>" if n else ""}{e(ch) if solution else ""}</td>')
        rows.append('<tr>' + ''.join(tds) + '</tr>')
    return f'<table class="cw{" sol" if solution else ""}" style="--cell:{cell}">' + ''.join(rows) + '</table>'

def clues_html(cw):
    li = lambda L: ''.join(f'<li><b>{n}</b> {e(cl)} <span class="len">({ln})</span></li>' for n, cl, ln, _ in L)
    return f'<div class="clues"><h4>Across</h4><ol>{li(cw["across"])}</ol><h4>Down</h4><ol>{li(cw["down"])}</ol></div>'

# ---------------------------------------------------------------- tetromino tiling challenge
SHAPES = {   # one orientation each; all rotations/reflections are generated
 'I': [(0, 0), (0, 1), (0, 2), (0, 3)], 'O': [(0, 0), (0, 1), (1, 0), (1, 1)], 'T': [(0, 0), (0, 1), (0, 2), (1, 1)],
 'S': [(0, 1), (0, 2), (1, 0), (1, 1)], 'L': [(0, 0), (1, 0), (2, 0), (2, 1)]}
def _orients(cells):
    out = set()
    for flip in (1, -1):
        pts = [(r, c * flip) for r, c in cells]
        for _ in range(4):
            pts = [(c, -r) for r, c in pts]
            mr = min(p[0] for p in pts); mc = min(p[1] for p in pts)
            norm = sorted((r - mr, c - mc) for r, c in pts)
            a = norm[0]; out.add(tuple((r - a[0], c - a[1]) for r, c in norm))
    return list(out)
ORI = [(k, o) for k, v in SHAPES.items() for o in _orients(v)]

def tile_region(mask, seed=0, want=None, tries=200):
    """Partition the mask (list of strings, '#' = cell) into tetrominoes. `want` biases toward a mix."""
    cells = {(r, c) for r, row in enumerate(mask) for c, ch in enumerate(row) if ch == '#'}
    if len(cells) % 4: raise ValueError(f'region has {len(cells)} cells, not a multiple of 4')
    H = max(r for r, _ in cells) + 1; W = max(c for _, c in cells) + 1
    colmajor = W > H
    order = sorted(cells, key=(lambda p: (p[1], p[0])) if colmajor else None)
    ori = ORI if not colmajor else [(k, tuple(sorted(o, key=lambda p: (p[1], p[0])))) for k, o in ORI]
    ori = [(k, tuple((r - o[0][0], c - o[0][1]) for r, c in o)) for k, o in ori]
    for t in range(tries):
        rng = random.Random(seed * 1000 + t); used = {}; pieces = []; cnt = {k: 0 for k in SHAPES}
        cap = {k: (len(cells) // 4) // 3 + 1 for k in SHAPES}
        nodes = [0]
        def rec():
            nodes[0] += 1
            if nodes[0] > 20000: return False
            free = next((p for p in order if p not in used), None)
            if free is None: return True
            opts = ori[:]; rng.shuffle(opts); opts.sort(key=lambda ko: cnt[ko[0]])
            for k, o in opts:
                if cnt[k] >= cap[k]: continue
                pts = [(free[0] + r, free[1] + c) for r, c in o]
                if all(p in cells and p not in used for p in pts):
                    for p in pts: used[p] = len(pieces)
                    pieces.append((k, pts)); cnt[k] += 1
                    if rec(): return True
                    pieces.pop(); cnt[k] -= 1
                    for p in pts: del used[p]
            return False
        if rec(): return pieces, cells
    raise ValueError('no tiling found')

def region_svg(cells, s=18, pieces=None, shade=None):
    H = max(r for r, _ in cells) + 1; W = max(c for _, c in cells) + 1
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W * s + 4}" height="{H * s + 4}" viewBox="-2 -2 {W * s + 4} {H * s + 4}">']
    owner = {}
    if pieces:
        for i, (k, pts) in enumerate(pieces):
            for p in pts: owner[p] = i
    fills = {'I': '#cfc4ad', 'O': '#b9ab8f', 'T': '#e3dac6', 'S': '#a89a7e', 'L': '#d8ccb3'}
    for (r, c) in cells:
        f = fills[pieces[owner[(r, c)]][0]] if pieces else '#fbf6ea'
        out.append(f'<rect x="{c * s}" y="{r * s}" width="{s}" height="{s}" fill="{f}" stroke="#8a7f6c" stroke-width=".4" stroke-dasharray="{"none" if pieces else "1.2 1.6"}"/>')
    def edge(x1, y1, x2, y2, w):
        out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#1c1813" stroke-width="{w}" stroke-linecap="square"/>')
    for (r, c) in cells:
        for dr, dc, x1, y1, x2, y2 in ((-1, 0, c, r, c + 1, r), (1, 0, c, r + 1, c + 1, r + 1), (0, -1, c, r, c, r + 1), (0, 1, c + 1, r, c + 1, r + 1)):
            n = (r + dr, c + dc)
            if n not in cells: edge(x1 * s, y1 * s, x2 * s, y2 * s, 2.2)
            elif pieces and owner[n] != owner[(r, c)]: edge(x1 * s, y1 * s, x2 * s, y2 * s, 1.2)
    out.append('</svg>')
    return ''.join(out)

def piece_svg(k, s=11):
    pts = SHAPES[k]; H = max(p[0] for p in pts) + 1; W = max(p[1] for p in pts) + 1
    r = ''.join(f'<rect x="{c * s}" y="{rr * s}" width="{s}" height="{s}" fill="#e9e0cc" stroke="#1c1813" stroke-width="1"/>' for rr, c in pts)
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W * s + 2}" height="{H * s + 2}" viewBox="-1 -1 {W * s + 2} {H * s + 2}">{r}</svg>'

# ---------------------------------------------------------------- ciphers
def rot(s, k):
    out = []
    for ch in s:
        if ch.isalpha():
            a = 65 if ch.isupper() else 97; out.append(chr((ord(ch) - a + k) % 26 + a))
        else: out.append(ch)
    return ''.join(out)

def vigenere(s, key):
    out, j = [], 0
    for ch in s:
        if ch.isalpha():
            k = ord(key[j % len(key)].upper()) - 65; out.append(chr((ord(ch.upper()) - 65 + k) % 26 + 65)); j += 1
        else: out.append(ch)
    return ''.join(out)

def railfence(s, rails=3):
    rows = [[] for _ in range(rails)]; r, d = 0, 1
    for ch in s:
        rows[r].append(ch)
        if r == 0: d = 1
        elif r == rails - 1: d = -1
        r += d
    return ''.join(''.join(x) for x in rows)

def substitution(seed):
    rng = random.Random(seed); A = string.ascii_uppercase
    while True:
        p = list(A); rng.shuffle(p)
        if all(a != b for a, b in zip(A, p)): return dict(zip(A, p))

def cryptogram_html(plain, key, reveal=()):
    words = plain.upper().split(' '); out = []
    for w in words:
        cells = []
        for ch in w:
            if ch.isalpha():
                top = ch if ch in reveal else ''
                cells.append(f'<span class="cg"><b>{e(top)}</b><i>{e(key[ch])}</i></span>')
            else: cells.append(f'<span class="cg p"><b>{e(ch)}</b><i></i></span>')
        out.append('<span class="cw2">' + ''.join(cells) + '</span>')
    return '<div class="cgram">' + ' '.join(out) + '</div>'

def scramble(word, rng):
    w = list(word)
    for _ in range(50):
        rng.shuffle(w)
        s = ''.join(w)
        if s != word and all(s[i:i + 3] != word[i:i + 3] for i in range(len(word) - 2)): return s
    return ''.join(w)

# ---------------------------------------------------------------- the Puzzles & Pastimes pages
PUZZLE_KINDS = ('sudoku', 'hexsudoku', 'crossword', 'tetromino', 'riddles', 'jumble', 'charades', 'cryptograms', 'ciphers')
PADLOCK = ["....######....", "...########...", "..###....###..", "..##......##..", "..##......##..", "..##......##..",
           "##############", "##############", "######..######", "#####....#####", "######..######", "######..######",
           "##############", ".############."]
SHIELD = ["##############"] * 5 + [".############.", ".############.", "..##########..", "..##########..", "...########...",
          "....######....", ".....####....."]
KEY = ["######..............................", "######..............................", "##..################################",
       "##..################################", "######.......................##.##.##", "######.......................##.##.##"]

PCSS = '''
.gp{break-before:page;text-align:left}
.gk{font:7pt FellSC;letter-spacing:.22em;text-align:center;color:#4a4237;border-bottom:.5pt solid #1c1813;padding-bottom:3pt}
.gt{font:30pt/1 Pica;text-align:center;margin:8pt 0 2pt}
.gd{font:italic 9.5pt/1.3 Fell;text-align:center;margin:0 auto 10pt;max-width:5.6in;color:#3a332a}
.how{font:8.6pt/1.35 Std;text-align:left}
.how h4,.clues h4{font:9pt FellSC;letter-spacing:.14em;margin:0 0 4pt;border-bottom:.5pt solid #1c1813;padding-bottom:2pt}
.sol{transform:rotate(180deg);border-top:.5pt solid #1c1813;padding-top:4pt;margin-top:8pt;font:7pt/1.3 Std;color:#3a332a}
.sol .lab{font:7pt FellSC;letter-spacing:.14em;text-align:center;display:block;margin-bottom:3pt}
table.lay{width:100%;border-collapse:collapse}table.lay td{vertical-align:top;padding:0}
table.sdk{border-collapse:collapse;margin:0 auto}
table.sdk td{width:var(--c);height:var(--c);border:.5pt solid #6b604f;text-align:center;vertical-align:middle;font:calc(var(--c)*.55)/1 Std;padding:0}
table.sdk td.bl{border-left:1.6pt solid #1c1813}table.sdk td.bt{border-top:1.6pt solid #1c1813}
table.sdk td.br{border-right:1.6pt solid #1c1813}table.sdk td.bb{border-bottom:1.6pt solid #1c1813}
table.sdk.big{--c:.43in}table.sdk.hex{--c:.37in}table.sdk.hex td{font:bold calc(var(--c)*.5)/1 Std}
table.sdk.tiny{--c:.15in}table.sdk.tiny td{font-size:5.5pt}table.sdk.tiny2{--c:.105in}table.sdk.tiny2 td{font-size:4.2pt}
.sdlab{font:9pt FellSC;letter-spacing:.16em;text-align:center;margin:6pt 0 4pt}
.sdlab b{font:italic 9pt Fell;letter-spacing:0;font-weight:normal;color:#6b604f}
table.cw{border-collapse:collapse;margin:0 auto}
table.cw td{width:var(--cell);height:var(--cell);padding:0;position:relative;text-align:center;vertical-align:middle}
table.cw td.l{border:.8pt solid #1c1813;background:#fbf6ea}table.cw td.x{background:transparent}
table.cw td i{position:absolute;top:1pt;left:1.5pt;font:5.6pt/1 Std;font-style:normal}
table.cw.sol td{font:4.6pt Std}table.cw.sol td i{display:none}
.clues{columns:2;column-gap:14pt;font:7.9pt/1.3 Std;margin-top:10pt}
.clues ol{list-style:none;margin:0 0 8pt;padding:0}.clues li{margin:0 0 2.4pt;text-indent:-12pt;padding-left:12pt;text-align:left;hyphens:manual}
.clues li b{display:inline-block;width:12pt;text-indent:0}.clues .len{color:#6b604f;font-style:italic}.clues h4{break-after:avoid}
.tet{text-align:center}.tet svg{display:block;margin:0 auto}
.tet .nm{font:11pt/1.1 Pica;margin:6pt 0 2pt}.inv{font:8pt Std;margin:4pt 0 0}
.inv span{display:inline-block;margin:0 5pt;vertical-align:middle}.inv svg{display:inline-block;vertical-align:middle}
.rid{columns:2;column-gap:18pt}
.rq{break-inside:avoid;border-bottom:.5pt solid #1c1813;padding:8pt 0 11pt;margin-bottom:8pt;font:10.8pt/1.45 Std;text-align:left;hyphens:manual}
.rq .n{float:left;font:30pt/0.9 Pica;margin:1pt 6pt 0 0;color:#3a332a}
.rbig{border:2.4pt double #1c1813;padding:12pt 14pt;margin:4pt .6in 18pt;text-align:center;font:italic 13pt/1.45 Fell}
.rbig b{display:block;font:9pt FellSC;font-style:normal;letter-spacing:.16em;margin-bottom:3pt}
.jum{width:100%;border-collapse:collapse}.jum td{padding:5pt 4pt;vertical-align:middle;border-bottom:.5pt solid #b8ad97}
.jum .scr{font:15pt/1 Pica;letter-spacing:.16em;width:1.7in}.jum td.bx{white-space:nowrap;width:2.75in}
.jum .hint{font:italic 8.5pt Fell;color:#4a4237}
.pbox{display:inline-block;width:.26in;height:.27in;border:.8pt solid #1c1813;margin-right:2pt;vertical-align:middle;background:#fbf6ea}
.pbox.c{border-radius:50%}
.final{border:2.4pt double #1c1813;padding:6pt 10pt;margin:8pt 0;text-align:center}
.final .q{font:italic 10.5pt/1.35 Fell;margin-bottom:6pt}
.qa{columns:3;column-gap:18pt;font:9pt/1.35 Std}.qa div{break-inside:avoid;margin-bottom:6pt;text-align:left}
.qa .s{font:11pt Pica;letter-spacing:.14em}.qa i{font:italic 8pt Fell;color:#4a4237}
table.cards{width:100%;border-collapse:separate;border-spacing:5pt;table-layout:fixed}
table.cards td{border:1pt dashed #6b604f;height:1.6in;padding:6pt;vertical-align:top;text-align:center}
.card .cat{font:6.8pt FellSC;letter-spacing:.18em;color:#4a4237;border-bottom:.4pt solid #1c1813;padding-bottom:2pt}
.card .ph{font:14pt/1.12 Pica;margin:12pt 0 8pt;hyphens:manual}
.card .meta{font:italic 7.2pt Fell;color:#6b604f}.card .dots{font:8pt Std;letter-spacing:.2em}
.cgram{line-height:1;margin:6pt 0 4pt;text-align:left}
.cw2{display:inline-block;margin:0 8pt 6pt 0;white-space:nowrap}
.cg{display:inline-block;width:.215in;text-align:center;margin-right:1pt}
.cg b{display:block;height:.22in;border-bottom:.8pt solid #1c1813;font:12pt/.22in Std}
.cg i{display:block;font:8.5pt/1.5 Std;font-style:normal;color:#3a332a}
.cg.p{width:.11in}.cg.p b{border:0}
.cgbox{border:.6pt solid #1c1813;padding:6pt 10pt;margin-bottom:8pt}
.cgbox h4{font:10pt FellSC;letter-spacing:.14em;margin:0 0 2pt}.cgbox .sub{font:italic 8pt Fell;color:#6b604f;margin-bottom:6pt}
.stage{border:.6pt solid #1c1813;padding:4pt 10pt 5pt;margin-bottom:5pt;break-inside:avoid}
.stage .h{font:10pt FellSC;letter-spacing:.12em}.stage .h b{font:18pt/1 Pica;letter-spacing:0;margin-right:6pt;vertical-align:-2pt}
.stage .ct{font:9pt/1.3 "DejaVu Sans Mono",monospace;background:#fbf6ea;border:.4pt solid #b8ad97;padding:5pt 7pt;margin:5pt 0;word-break:break-all;text-align:left}
.stage .hint{font:italic 8.2pt Fell;color:#3a332a}
.stage .ans{margin-top:7pt;display:flex;align-items:flex-end;gap:6pt}.stage .ln{flex:1;border-bottom:.7pt solid #1c1813;height:.2in}.stage .cnt{font:italic 7.5pt Fell;color:#6b604f}
'''

def _pg(date, title, dek, body, anchor=''):
    return (f'<section class="gp"{anchor}><div class="gk">Puzzles &amp; Pastimes · {e(date)}</div><div class="gt">{e(title)}</div>'
            f'<div class="gd">{e(dek)}</div>{body}</section>')

def _sol(label, inner):
    return f'<div class="sol"><span class="lab">{e(label)} · no peeking until you have given it a fair go</span>{inner}</div>'

def _words(s):
    return ''.join(ch for ch in str(s).upper() if 'A' <= ch <= 'Z')

def pz_sudoku(p, date, seed):
    pm, sm = make_sudoku(9, 'medium', seed); ph, sh = make_sudoku(9, 'hard', seed + 1)
    note = p.get('note') or 'Readers are invited to time themselves on the Medium.'
    side = f'''<div class="how" style="padding-left:16pt"><h4>How to Play</h4><p>Fill every empty square so that each row, each column and each of the nine heavy-ruled boxes holds the digits 1 to 9 exactly once. Each puzzle has one solution, and no guessing is needed for the first.</p>
<h4 style="margin-top:10pt">The Grade</h4><p><b>Medium</b> yields to patience and plain looking: there is always a square with only one possibility.</p><p><b>Hard</b> has {sum(1 for v in ph if v)} givens and needs a chain of reasoning: if this square were a 4, what would follow?</p>
<h4 style="margin-top:10pt">From the Desk</h4><p style="font-style:italic">{e(note)}</p>
{_sol("Solutions", f'<table class="lay"><tr><td>{sudoku_html(sh, 9, "tiny")}<div class="sdlab" style="font-size:6pt">Hard</div></td><td>{sudoku_html(sm, 9, "tiny")}<div class="sdlab" style="font-size:6pt">Medium</div></td></tr></table>')}</div>'''
    body = f'''<table class="lay"><tr><td style="width:4.15in"><div class="sdlab">No. 1 · Medium</div>{sudoku_html(pm, 9, "big")}
<div class="sdlab" style="margin-top:12pt">No. 2 · Hard</div>{sudoku_html(ph, 9, "big")}</td><td>{side}</td></tr></table>'''
    p['_play'] = {'grids': [{'label': 'Medium', 'n': 9, 'g': pm, 's': sm}, {'label': 'Hard', 'n': 9, 'g': ph, 's': sh}], 'note': note}
    return p.get('title') or 'The Sudoku Pair', p.get('dek') or 'Two grids: one for the coffee, one for the second cup.', body

def pz_hexsudoku(p, date, seed):
    pz, s = make_sudoku(16, 'hard', seed)
    note = p.get('note') or ''
    body = f'''{sudoku_html(pz, 16, "hex", HEXSYM)}<table class="lay" style="margin-top:10pt"><tr><td class="how" style="width:4.9in;padding-right:14pt">
<h4>How to Play</h4><p>A sixteen-square sudoku in base sixteen. Every row, every column and each heavy-ruled four-by-four box holds the sixteen hex digits, <b>0 1 2 3 4 5 6 7 8 9 A B C D E F</b>, exactly once. {sum(1 for v in pz if v)} are given; the solution is unique. Begin with the boxes that already hold the most digits.</p>
{f'<p style="font-style:italic">{e(note)}</p>' if note else ''}</td><td>{_sol("Solution", sudoku_html(s, 16, "tiny2", HEXSYM))}</td></tr></table>'''
    p['_play'] = {'grids': [{'label': 'Hard', 'n': 16, 'g': pz, 's': s, 'hex': True}], 'note': note}
    return p.get('title') or 'The Hex Sudoku', p.get('dek') or 'Sixteen symbols and one solution.', body

def pz_crossword(p, date, seed):
    ents = [(_words(x.get('answer')), x.get('clue') or '') for x in p.get('entries') or [] if isinstance(x, dict)]
    ents = [(a, c) for a, c in ents if 2 < len(a) <= 15 and c]
    seen = set(); ents = [(a, c) for a, c in ents if not (a in seen or seen.add(a))]
    if len(ents) < 10: raise ValueError('crossword needs at least 10 entries')
    cw = make_crossword(ents, seed=seed, maxw=17, maxh=15, tries=500)
    if len(cw['across']) + len(cw['down']) < 10: raise ValueError('crossword too sparse')
    hard = p.get('level') == 'hard'
    body = f'''{crossword_html(cw, ".33in")}<table class="lay"><tr><td style="width:5.2in;padding-right:14pt">{clues_html(cw)}</td>
<td style="padding-top:10pt">{_sol("Solution", crossword_html(cw, ".12in", solution=True))}</td></tr></table>'''
    p['_play'] = {'level': 'hard' if hard else 'medium', 'W': cw['W'], 'H': cw['H'],
                  'sol': [''.join(cw['g'].get((r, c), '.') for c in range(cw['W'])) for r in range(cw['H'])],
                  'num': [[r, c, n] for (r, c), n in sorted(cw['num'].items(), key=lambda kv: kv[1])],
                  'across': [[n, cl, ln] for n, cl, ln, _ in cw['across']], 'down': [[n, cl, ln] for n, cl, ln, _ in cw['down']]}
    wd = datetime.date.fromisoformat(date[:10]).strftime('%A') if len(date) >= 10 and date[4] == '-' else ''
    title = p.get('title') or ('The Hard Crossword' if hard else f'The {wd} Crossword'.replace('  ', ' '))
    return title, p.get('dek') or ('Hard. Clues with a twist; the paper will still help.' if hard else 'Medium. Every answer is somewhere in today’s paper.'), body

def _inv(pieces):
    c = Counter(k for k, _ in pieces)
    return '<div class="inv">' + ''.join(f'<span>{piece_svg(k)} × {c[k]}</span>' for k in 'IOTSL' if c[k]) + '</div>'

def pz_tetromino(p, date, seed):
    out, sols = [], []
    for nm, mask, sd in [('The Padlock', PADLOCK, seed), ('The Shield', SHIELD, seed + 7)]:
        pcs, cells = tile_region(mask, seed=sd)
        out.append(f'<td class="tet" style="width:50%"><div class="nm">{nm}</div>{region_svg(cells, 23)}{_inv(pcs)}</td>')
        sols.append(f'<td class="tet">{region_svg(cells, 7, pcs)}</td>')
    kp, kc = tile_region(KEY, seed=seed + 13)
    figs = []
    for nm, mask, sd in [('The Padlock', PADLOCK, seed), ('The Shield', SHIELD, seed + 7), ('The Signing Key', KEY, seed + 13)]:
        pcs, cells = tile_region(mask, seed=sd)
        A = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'; own = {}
        for i, (k, pts) in enumerate(pcs):
            for pt in pts: own[pt] = A[i % len(A)]
        H = max(r for r, _ in cells) + 1; W = max(c for _, c in cells) + 1
        figs.append({'name': nm, 'grid': [''.join(own.get((r, c), '.') for c in range(W)) for r in range(H)],
                     'kinds': ''.join(k for k, _ in pcs), 'inv': dict(Counter(k for k, _ in pcs))})
    p['_play'] = {'figures': figs, 'note': p.get('note') or ''}
    body = f'''<table class="lay"><tr>{"".join(out)}</tr></table>
<div class="tet" style="margin-top:14pt"><div class="nm">The Signing Key <span style="font:italic 8pt Fell">(bonus, for the fearless)</span></div>{region_svg(kc, 19)}{_inv(kp)}</div>
<table class="lay" style="margin-top:12pt"><tr><td class="how" style="width:4.3in;padding-right:14pt"><h4>How to Play</h4>
<p>Cover each figure exactly with the pieces listed beneath it, with no gaps and no overlaps. Pieces may be turned and flipped. The dotted lines are a guide: every piece covers four whole squares.</p>
<p style="font-style:italic">{e(p.get("note") or "Readers with a pencil may sketch the pieces in; readers with scissors and a cereal box may cut out a set and play at the kitchen table.")}</p></td>
<td>{_sol("Solutions", f'<table class="lay"><tr>{"".join(sols)}</tr></table><div class="tet" style="margin-top:4pt">{region_svg(kc, 6, kp)}</div>')}</td></tr></table>'''
    return p.get('title') or 'The Tetromino Challenge', p.get('dek') or 'Lock it, shield it, and cut a key nobody can reach.', body

def pz_riddles(p, date, seed):
    its = [x for x in p.get('items') or [] if isinstance(x, dict) and x.get('q') and x.get('a')][:12]
    if len(its) < 6: raise ValueError('riddles needs at least 6 items')
    big = p.get('big') if isinstance(p.get('big'), dict) and p['big'].get('q') else None
    qs = ''.join(f'<div class="rq"><span class="n">{i + 1}</span>{e(x["q"])}</div>' for i, x in enumerate(its))
    ans = ' · '.join(f'<b>{i + 1}.</b> {e(x["a"])}' for i, x in enumerate(its)) + (f' · <b>Riddle of the Day.</b> {e(big["a"])}' if big else '')
    body = (f'<div class="rbig"><b>The Riddle of the Day</b>{e(big["q"])}</div>' if big else '') + f'<div class="rid">{qs}</div>{_sol("Answers", ans)}'
    p['_play'] = {'big': big, 'items': [{'q': x['q'], 'a': x['a']} for x in its]}
    return p.get('title') or 'Riddles of the Day', p.get('dek') or 'Puzzlers drawn from the day’s news.', body

def _circles(words, final):
    """pick one letter position in each word so the picked letters are exactly the letters of final"""
    need = Counter(final); pick = [None] * len(words)
    def rec(i):
        if i == len(words): return not +need
        for j, ch in enumerate(words[i]):
            if need[ch] > 0:
                need[ch] -= 1; pick[i] = j
                if rec(i + 1): return True
                need[ch] += 1
        return False
    return pick if len(final) == len(words) and rec(0) else None

def pz_jumble(p, date, seed):
    rng = random.Random(seed)
    js = [(_words(x.get('word')), x.get('hint') or '') for x in p.get('words') or [] if isinstance(x, dict)]
    js = [(w, h) for w, h in js if 3 <= len(w) <= 9][:6]
    if len(js) < 4: raise ValueError('jumble needs at least 4 words')
    fin = p.get('final') if isinstance(p.get('final'), dict) else {}
    fa = _words(fin.get('answer')); circ = _circles([w for w, _ in js], fa) if fa else None
    rows = []; pw = []
    for i, (w, h) in enumerate(js):
        ci = circ[i] if circ else -1
        boxes = ''.join(f'<span class="pbox{" c" if k == ci else ""}"></span>' for k in range(len(w)))
        sc = scramble(w, rng); pw.append({'scr': sc, 'ans': w, 'hint': h, 'circle': ci})
        rows.append(f'<tr><td class="scr">{e(sc)}</td><td class="bx">{boxes}</td><td class="hint">{e(h)}</td></tr>')
    quick = [(_words(x.get('word')), x.get('hint') or '') for x in p.get('quick') or [] if isinstance(x, dict)]
    quick = [(w, h) for w, h in quick if 4 <= len(w) <= 13][:12]
    qsc = [scramble(w, rng) for w, _ in quick]
    qa = ''.join(f'<div><span class="s">{e(sc)}</span><br><i>{e(h)} ({len(w)})</i></div>' for (w, h), sc in zip(quick, qsc))
    p['_play'] = {'words': pw, 'final': {'riddle': fin.get('riddle') or '', 'answer': fa} if circ else None,
                  'quick': [{'scr': sc, 'ans': w, 'hint': h} for (w, h), sc in zip(quick, qsc)]}
    final = (f'<div class="final"><div class="q">“{e(fin.get("riddle"))}”</div>{"".join("<span class=pbox></span>" for _ in fa)}</div>' if circ else '')
    body = f'''<div class="how" style="text-align:center;margin-bottom:6pt">Unscramble each word, one letter to a square.{" Then take the <b>circled</b> letters and arrange them to answer the riddle in the box." if circ else ""}</div>
<table class="jum">{"".join(rows)}</table>{final}{'<div class="how"><h4>Quick Anagrams</h4></div><div class="qa">' + qa + '</div>' if qa else ''}
{_sol("Answers", " · ".join(w for w, _ in js) + (f". Circled: {e(fa)}" if circ else "") + (". Quick: " + ", ".join(w for w, _ in quick) if quick else "") + ".")}'''
    return p.get('title') or 'The Jumble', p.get('dek') or 'Scrambled words from the news.', body

def pz_charades(p, date, seed):
    cs = [x for x in p.get('cards') or [] if isinstance(x, dict) and x.get('phrase')][:16]
    if len(cs) < 8: raise ValueError('charades needs at least 8 cards')
    def lv(x):
        try: return max(1, min(3, int(x.get('level') or 2)))
        except Exception: return 2
    tds = [f'<td class="card"><div class="cat">{e(x.get("cat") or "Phrase")}</div><div class="ph">{e(x["phrase"])}</div><div class="meta">{len(x["phrase"].split())} word{"s" if len(x["phrase"].split()) > 1 else ""}</div><div class="dots">{"●" * lv(x)}{"○" * (3 - lv(x))}</div></td>' for x in cs]
    while len(tds) % 4: tds.append('<td style="border:0"></td>')
    rows = ''.join('<tr>' + ''.join(tds[i:i + 4]) + '</tr>' for i in range(0, len(tds), 4))
    body = f'''<table class="cards">{rows}</table><div class="how" style="margin-top:8pt;columns:2;column-gap:18pt"><h4>Rules of the Parlour</h4>
<p>Cut along the dashed lines and shuffle. Players take turns drawing a card and acting it out without a word, a sound or a pointing finger at the newspaper. One minute per card. The dots show difficulty: one point for ●, three for ●●●.</p>
<p>Customary signals: hold up fingers for the number of words, tap your forearm for syllables, cup your ear for “sounds like”.</p></div>'''
    p['_play'] = {'cards': [{'cat': x.get('cat') or 'Phrase', 'phrase': x['phrase'], 'level': lv(x)} for x in cs]}
    return p.get('title') or 'Charades', p.get('dek') or 'Cards cut from the day’s stories.', body

def pz_cryptograms(p, date, seed):
    its = [x for x in p.get('items') or [] if isinstance(x, dict) and _words(x.get('text'))][:3]
    if not its: raise ValueError('cryptograms needs items')
    boxes, sols, pl = [], [], []
    for n, x in enumerate(its):
        txt = ' '.join(str(x['text']).upper().split())[:150]
        key = substitution(seed + n * 31); ct = ''.join(key.get(ch, ch) for ch in txt)
        cnt = Counter(ch for ch in txt if 'A' <= ch <= 'Z')
        cand = [k for k, v in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0])) if v >= 2 and k not in 'ETA']
        rev = tuple(cand[1:4:2]) if len(txt) > 50 else tuple(cand[1:2])
        title = x.get('title') or f'Cryptogram No. {n + 1}'
        boxes.append(f'<div class="cgbox"><h4>{e(title)}</h4><div class="sub">{e(x.get("sub") or "")}{". " if x.get("sub") else ""}Given: {", ".join(f"{key[r]} is {r}" for r in rev) or "nothing at all"}.</div>{cryptogram_html(txt, key, rev)}'
                     f'<div class="sub" style="margin:2pt 0 0">Commonest cipher letters: {", ".join(f"{k} ×{v}" for k, v in Counter(ch for ch in ct if "A" <= ch <= "Z").most_common(6))}.</div></div>')
        sols.append(f'<b>{e(title)}.</b> {e(txt.capitalize())}')
        pl.append({'title': title, 'sub': x.get('sub') or '', 'ct': ct, 'pt': txt, 'given': {key[r]: r for r in rev}})
    body = f'''<div class="how" style="text-align:center;margin-bottom:8pt">Each sentence has been enciphered by a simple substitution: every letter stands for another, the same throughout the sentence and different in each. Write your guesses above the cipher letters. E is the commonest letter in English; THE is the commonest word.</div>
{"".join(boxes)}{_sol("Solutions", " ".join(sols))}'''
    p['_play'] = {'items': pl}
    return p.get('title') or 'The Cryptograms', p.get('dek') or 'Enciphered sentences from today’s paper.', body

def pz_ciphers(p, date, seed):
    ans = [' '.join(''.join(ch for ch in str(a).upper() if ch.isalnum() or ch in ' _').split()) for a in p.get('answers') or []][:5]
    ans = [a for a in ans if 6 <= len(a.replace(' ', '')) <= 30]
    if len(ans) < 5: raise ValueError('ciphers needs five answers')
    key = _words(p.get('key')) or 'PATCH'
    meta = ''.join(a[0] for a in ans)
    st = [('The Emperor’s Shift', rot(ans[0], 13), 'A Roman general shifted his letters by three. We have been more generous and shifted by half the alphabet.'),
          ('Sixty-Four Ways', base64.b64encode(ans[1].encode()).decode(), 'Sixty-four characters, two of them neither letter nor digit, and often a trailing = for good measure.'),
          ('The Keyed Square', vigenere(ans[2], key), f'A Vigenère square. The key: {p.get("keyHint") or "a word from today’s front page"}.'),
          ('Spelled in Hex', ' '.join(f'{b:02X}' for b in ans[3].encode()), 'Each pair is one byte, written in base sixteen.'),
          ('Three Rails', railfence(ans[4].replace(' ', ''), 3), f'Written in a zigzag over three rails, then read off one rail at a time. {len(ans[4].replace(" ", ""))} letters, no spaces.')]
    html_ = ''
    for i, (name, ct, hint) in enumerate(st):
        html_ += (f'<div class="stage"><div class="h"><b>{i + 1}</b>{e(name)}</div><div class="ct">{e(ct)}</div><div class="hint">{e(hint)}</div>'
                  f'<div class="ans"><span class="ln"></span><span class="cnt">({len(ans[i].replace(" ", ""))} letters)</span></div></div>')
    body = f'''<div class="how" style="text-align:center;margin-bottom:8pt">Five messages, five ciphers, each a little older than the internet. Decode them in order. When all five are done, the first letter of each answer spells the order of the day.</div>
{html_}<div class="final" style="margin:4pt 0 0;padding:4pt 10pt"><div class="q">The order of the day:</div>{"".join("<span class=pbox></span>" for _ in meta)}</div>
{_sol("Solutions", " · ".join(f"<b>{i + 1}.</b> {e(a)}" for i, a in enumerate(ans)) + f" · The order of the day: {e(meta)}.")}'''
    p['_play'] = {'stages': [{'name': n_, 'ct': ct, 'hint': h, 'ans': a} for (n_, ct, h), a in zip(st, ans)], 'meta': meta}
    return p.get('title') or 'The Cipher Ladder', p.get('dek') or 'Caesar, Base64, Vigenère, hex and the rail fence.', body

PZ = {'sudoku': pz_sudoku, 'hexsudoku': pz_hexsudoku, 'crossword': pz_crossword, 'tetromino': pz_tetromino, 'riddles': pz_riddles,
      'jumble': pz_jumble, 'anagrams': pz_jumble, 'charades': pz_charades, 'cryptograms': pz_cryptograms, 'ciphers': pz_ciphers}

def puzzle_pages(ed, longdate, limit=3, play=None):
    """the issue's puzzles (the editor picks them and writes their words), as full pages; a broken one is skipped"""
    base = int(''.join(ch for ch in str(ed.get('date') or '0') if ch.isdigit())[:8] or 0)
    out = []
    for n, p in enumerate([x for x in ed.get('puzzles') or [] if isinstance(x, dict)]):
        if len(out) >= limit: break
        f = PZ.get(str(p.get('kind') or '').lower())
        if not f: continue
        try:
            q = dict(p)
            t, d, body = f(q, str(ed.get('date') or ''), base * 10 + n)
            out.append(_pg(longdate, t, d, body, ' id="sec-games"' if not out else ''))
            if play is not None: play.append({'kind': 'jumble' if q.get('kind') == 'anagrams' else str(q.get('kind')).lower(), 'title': t, 'dek': d, **(q.get('_play') or {})})
        except Exception as x:
            print('puzzle skipped:', p.get('kind'), x, file=sys.stderr)
    return out


class Paper:
    def __init__(self, ed, name, dateline, no, fonts):
        self.ed, self.name, self.dateline, self.no, self.fonts = ed, name, dateline or '', no, fonts
        self.d = datetime.date.fromisoformat(str(ed.get('date'))[:10])
        self.long = self.d.strftime('%A, %B ') + str(self.d.day) + self.d.strftime(', %Y')
        own = [a for a in (ed.get('ads') or []) if a and a.get('head')]
        self.ads = own + [a for a in ADS if a['head'] not in {x['head'] for x in own}]
        self.notices = [n for n in (ed.get('notices') or []) if n and n.get('head')] + NOTICES
        self.puz = puzzle_pages(ed, self.long) if ed.get('puzzles') else []
        self.secs = [s for s in (ed.get('sections') or []) if s and [i for i in s.get('items') or [] if i] or (s and s.get('quiet'))]
        self.slots = ['front'] + [s['id'] for s in self.secs] + (['games'] if self.puz else [])
        self.ai = 0; self.ni = 0; self.bi = 0; self.li = 0; self.used = {k: set() for k in self.slots}
        self.inline = {}   # ads placed between stories, fixed once
        for s in self.secs:
            items = [i for i in s.get('items') or [] if i]
            self.inline[s['id']] = {n: self.next_ad(s['id']) for n in range(len(items)) if n % 3 == 2 and n < len(items) - 1}

    def _pick(self, pool, attr, slot, key):
        # rotate through the pool, never repeating an ad within one desk
        for _ in range(len(pool)):
            i = getattr(self, attr); setattr(self, attr, i + 1); x = pool[i % len(pool)]
            if (key, x['head'].lower()) not in self.used[slot]:
                self.used[slot].add((key, x['head'].lower())); return x
        return None
    def next_ad(self, slot, raw=False):
        a = self._pick(self.ads, 'ai', slot, 'a'); return (a if raw else ad(a)) if a else None
    def next_row(self, slot, kind):
        if kind == 'notice':
            ns = [self._pick(self.notices, 'ni', slot, 'n') for _ in range(4)]
            if None in ns: return None
            return ad_row([(1, notice(n).replace('class="notice"', 'class="notice row"')) for n in ns])
        lay = LAYOUTS[self.li % len(LAYOUTS)]; self.li += 1
        big = [a for a in self.ads if a.get('size') == 'large' or a.get('lines')]
        cells = []
        for span in lay:
            a = None
            if span > 1 and big:
                a = self._pick(big, 'bi', slot, 'a')
            a = a or self._pick(self.ads, 'ai', slot, 'a')
            if not a: return None
            cells.append((span, wide_ad(a, span)))
        return ad_row(cells)
    def next_notice(self, slot):
        n = self._pick(self.notices, 'ni', slot, 'n'); return notice(n) if n else None

    def html(self, fill):
        ed, d = self.ed, self.d
        words = self.name.split(); first, last = (' '.join(words[:-1]), words[-1]) if len(words) > 1 else ('', self.name)
        index = ''.join(f'<a class="ix" href="#sec-{e(s["id"])}">{e(s.get("short") or s.get("title"))}</a>' for s in self.secs)
        if self.puz: index += '<a class="ix" href="#sec-games">Puzzles &amp; Pastimes</a>'
        todo = ''.join(f'<li>{e(unlink((t.get("text") if isinstance(t, dict) else t) or ""))}</li>' for t in (ed.get('take') or []))
        ednote = e(ed.get('editor') or (ed.get('notes') or {}).get('plan') or '')
        out = f'''<header class="mast" id="sec-front">
 <table class="ears"><tr><td class="ear l"><b>Weather</b><br>Cold front of advisories from the west; scattered patches by noon.</td>
 <td class="name"><div class="vol">Vol. I &nbsp;·&nbsp; No. {e(self.no)}</div><h1>{e(first)} {e(last)}</h1></td>
 <td class="ear r"><b>“All the news that is fit to patch.”</b><br>Edition of {e(d.strftime("%B ") + str(d.day))}</td></tr></table>
 <div class="dateline"><span>{e(self.dateline)}</span><span>{e(self.long)}</span><span>Price: One Patch</span></div>
</header>
<table class="front"><tr><td class="leadcol">{article(ed["lead"], True) if ed.get("lead") else ""}</td>
<td class="rail"><div class="box"><div class="boxh">Today at a Glance</div>{index}</div>
{f'<div class="box"><div class="boxh">What I’d Do Today</div><ol class="todo">{todo}</ol></div>' if todo else ''}
{f'<div class="box"><div class="boxh">From the Editor</div><p class="ednote">{ednote}</p></div>' if ednote else ''}
</td></tr></table>{''.join(fill.get('front', []))}'''
        for s in self.secs:
            items = [i for i in s.get('items') or [] if i]
            out += f'<section class="sec" id="sec-{e(s["id"])}"><div class="sechead"><span>{e(s.get("title"))}</span></div>'
            if s.get('dek'): out += f'<div class="secdek">{e(s["dek"])}</div>'
            out += '<div class="cols">'
            for n, it in enumerate(items):
                out += article(it) + self.inline[s['id']].get(n, '')
            if not items and s.get('quiet'): out += f'<p class="quiet">{e(s["quiet"])}</p>'
            out += '</div>' + ''.join(fill.get(s['id'], [])) + '</section>'
        out += (f'<div class="colophon">{e(self.name)} · Researched and written by Claude from public reporting · '
                'Every story names its sources · Advertisements are works of fiction</div>')
        out += ''.join(self.puz)
        F = 'file://' + os.path.abspath(self.fonts) + '/'
        css = (CSS + PCSS).replace('@F@', F).replace('@HEAD@', e(f'{self.name.upper()}  ·  {self.long.upper()}'))
        return f'<!doctype html><html lang="{e(ed.get("lang") or "en")}"><head><meta charset="utf-8"><title>{e(self.name)} · {e(self.long)}</title><style>{css}</style></head><body>{out}</body></html>'

    def pages(self, doc):
        start = {}
        for i, pg in enumerate(doc.pages):
            for a in pg.anchors:
                if a.startswith('sec-') and a[4:] not in start: start[a[4:]] = i
        order = [k for k in self.slots if k in start]
        cnt = {}
        for j, k in enumerate(order):
            end = start[order[j + 1]] if j + 1 < len(order) else len(doc.pages)
            cnt[k] = end - start[k]
        return cnt

    def render(self, max_rounds=40):
        from weasyprint import HTML
        fill = {k: [] for k in self.slots}
        doc = HTML(string=self.html(fill), base_url='.').render()
        base = self.pages(doc)
        # fill the space left on each desk's last page with rows of ads (1 to 4 columns wide), then rows of notices
        for kind in ('ad', 'notice'):
            active = [k for k in self.slots if k in base and k != 'games']
            rounds = 0
            while active and rounds < max_rounds:
                rounds += 1
                trial = {}
                for k in active:
                    x = self.next_row(k, kind)
                    if x: trial[k] = fill[k] + [x]
                active = [k for k in active if k in trial]
                if not active: break
                doc = HTML(string=self.html({**fill, **trial}), base_url='.').render()
                cnt = self.pages(doc)
                still = []
                for k in active:
                    if cnt.get(k, 0) > base[k]: continue          # that one spilled over: keep the last fit
                    fill[k] = trial[k]; still.append(k)
                active = still
        return HTML(string=self.html(fill), base_url='.').render(), fill


# ---------------------------------------------------------------- the red thread (reprints): linked stories, two levels deep
XR = re.compile(r'\[\[([^|\]]+)\|([^|\]]+)\|([^\]]+)\]\]')
TCSS = '''
.rt{margin:16pt 0 4pt;break-inside:avoid;border:.8pt solid #1c1813;background:#e9dcc0;padding:8pt 10pt 10pt}
.rt h4{margin:0;text-align:center;font:15pt/1 Pica;letter-spacing:.02em;color:#7a0f14}
.rt .rtd{text-align:center;font:italic 8pt Fell;color:#4a4237;margin:2pt 0 6pt}
.rt .board{position:relative}
.rt svg{position:absolute;left:0;top:0}
.rt .me{position:absolute;text-align:center;font:7pt FellSC;letter-spacing:.2em;background:#1c1813;color:#f4ecd9;padding:2pt 7pt}
.rt .card{position:absolute;background:#fbf6ea;border:.5pt solid #8c8170;padding:9pt 6pt 5pt;box-shadow:1.5pt 2pt 0 rgba(0,0,0,.18);overflow:hidden;text-align:left}
.rt .card .k{font:6.2pt FellSC;letter-spacing:.14em;color:#7a0f14;margin-bottom:2pt}
.rt .card .t{font:bold 8pt/1.15 Std;margin-bottom:3pt;hyphens:manual}
.rt .card .s{font:7pt/1.28 Std;color:#2a241c;text-align:left;hyphens:auto}
.rt .card .u{font:italic 6.4pt/1.25 Fell;margin-top:3pt;color:#7a0f14}
.rt .card .u a{text-decoration:underline}
.rt .card.l2{background:#f5eedd}
.rtl{margin-top:8pt;border-top:.6pt solid #7a0f14;padding-top:5pt}.rtlh{font:7pt FellSC;letter-spacing:.22em;color:#7a0f14;text-align:center;margin-bottom:3pt}
.rtl ol{list-style:none;margin:0;padding:0;columns:2;column-gap:16pt;font:7.4pt/1.3 Std;text-align:left}.rtl li{margin:0 0 2.5pt;break-inside:avoid;padding-left:42pt;text-indent:-42pt}.rtl .d{display:inline-block;width:40pt;text-indent:0;font:6.8pt FellSC;letter-spacing:.06em;color:#7a0f14}.rtl li.self b{color:#7a0f14}
'''
def _first_sentence(t, n=170):
    t = ' '.join(unlink(t or '').split())
    m = re.match(r'(.{40,}?[.!?])(\s|$)', t)
    s = m.group(1) if m and len(m.group(1)) <= n else t
    return s if len(s) <= n else s[:n - 1].rsplit(' ', 1)[0] + '…'

class Threads:
    """the same story threads the page shows: cross-issue links in both directions, across every issue on disk"""
    FIELDS = ('body', 'why', 'tech', 'detail', 'pull', 'deep')
    def __init__(self, ed_dir):
        self.dir = ed_dir; self.cache = {}; self._g = None
    def issue(self, eid):
        if eid not in self.cache:
            ed = None
            for p in (os.path.join(self.dir, f'{eid}.json'), os.path.join(self.dir, 'kept', f'{eid}.json')):
                try: ed = json.load(open(p)); break
                except Exception: pass
            self.cache[eid] = ed
        return self.cache[eid]
    def story(self, eid, key):
        ed = self.issue(eid)
        if not ed: return None, None
        if key == 'lead': return ed.get('lead'), 'Front page'
        try:
            sid, i = key.split(':'); s = next(x for x in ed.get('sections') or [] if x.get('id') == sid)
            return (s.get('items') or [])[int(i)], s.get('short') or s.get('title')
        except Exception: return None, None
    def graph(self):
        if self._g is not None: return self._g
        ids = set()
        for d in (self.dir, os.path.join(self.dir, 'kept')):
            try: ids |= {f[:-5] for f in os.listdir(d) if re.match(r'^\d{4}-\d{2}-\d{2}(-\d+)?\.json$', f)}
            except Exception: pass
        adj = {}
        for eid in ids:
            ed = self.issue(eid)
            if not ed: continue
            its = [('lead', ed.get('lead'))] + [(f'{s.get("id")}:{i}', it) for s in ed.get('sections') or [] for i, it in enumerate(s.get('items') or [])]
            for k, it in its:
                if not isinstance(it, dict): continue
                me = (eid, k)
                for f in self.FIELDS:
                    for to_e, to_k, _ in XR.findall(str(it.get(f) or '')):
                        to = (to_e, to_k)
                        if to == me: continue
                        adj.setdefault(me, set()).add(to); adj.setdefault(to, set()).add(me)
        self._g = adj; return adj
    def tree(self, here, cap=12):
        """breadth-first from this story: [(node, parent, level)] for every linked story, nearest first"""
        g = self.graph(); seen = {here}; out = []; q = [(here, 0)]
        while q:
            x, lv = q.pop(0)
            for y in sorted(g.get(x, ())):
                if y in seen: continue
                seen.add(y); st, desk = self.story(*y)
                if not (st and st.get('title')): continue
                out.append((y, x, lv + 1, st, desk)); q.append((y, lv + 1))
        return out[:cap], len(out)

def _when(eid):
    try: d = datetime.date.fromisoformat(eid[:10]); return d.strftime('%b ') + str(d.day)
    except Exception: return eid

def thread_board(nodes, total, here, story_of):
    if not nodes: return ''
    W, cw, ch, gx, gapy = 7.62, 1.74, 1.78, None, .46
    per = 4
    rows = []                                  # rows of nodes, by level, wrapped at 4
    for lv in sorted({n[2] for n in nodes}):
        lvl = [n for n in nodes if n[2] == lv]
        for i in range(0, len(lvl), per): rows.append(lvl[i:i + per])
    def xs(n):
        g = (W - 4 * cw) / 3; tot = n * cw + (n - 1) * g; x0 = (W - tot) / 2
        return [x0 + i * (cw + g) for i in range(n)]
    top = .5; pos = {here: (W / 2, .24)}; ys = []
    for r, row in enumerate(rows):
        y = top + r * (ch + gapy); ys.append(y)
        for n, x in zip(row, xs(len(row))): pos[n[0]] = (x + cw / 2, y + .07)
    H = top + len(rows) * (ch + gapy) - gapy + .08
    paths = []
    for n in nodes:
        a, b = pos[n[1]], pos[n[0]]
        mx, my = (a[0] + b[0]) / 2, max(a[1], b[1]) + .22
        paths.append(f'<path d="M{a[0]:.3f},{a[1]:.3f} Q{mx:.3f},{my:.3f} {b[0]:.3f},{b[1]:.3f}" fill="none" stroke="#b3121b" stroke-width=".018" stroke-linecap="round"/>')
    dots = ''.join(f'<circle cx="{px:.3f}" cy="{py:.3f}" r=".055" fill="#c0141c" stroke="#5a0a0d" stroke-width=".012"/><circle cx="{px - .018:.3f}" cy="{py - .018:.3f}" r=".018" fill="#f6b0b0"/>' for px, py in pos.values())
    rot = [-1.3, .9, -.6, 1.4, -1.0, .7, -1.5, 1.1]
    cards = ''; k = 0
    for r, row in enumerate(rows):
        for n, x in zip(row, xs(len(row))):
            (eid, key), _, lv, st, desk = n
            src = next((s for s in (st.get('sources') or []) if s and str(s.get('url', '')).startswith('http')), None)
            lab = (src.get('label') or src['url']) if src else ''; lab = lab if len(lab) <= 46 else lab[:44] + '…'
            title = st.get('title') or ''; title = title if len(title) <= 96 else title[:94].rsplit(' ', 1)[0] + '…'
            cards += (f'<div class="card{" l2" if lv > 1 else ""}" style="left:{x}in;top:{ys[r]}in;width:{cw - .24}in;height:{ch - .28}in;transform:rotate({rot[k % len(rot)]}deg)">'
                      f'<div class="k">{e(_when(eid))} · {e(desk or "")}</div><div class="t">{e(title)}</div>'
                      f'<div class="s">{e(_first_sentence(st.get("why") or st.get("body"), 150))}</div>'
                      + (f'<div class="u">Source: <a href="{e(src["url"])}">{e(lab)}</a></div>' if src else '') + '</div>'); k += 1
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}in" height="{H}in" viewBox="0 0 {W} {H}">{"".join(paths)}</svg>'
    pins = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}in" height="{H}in" viewBox="0 0 {W} {H}">{dots}</svg>'
    # the whole thread in date order, as the page lists it
    allk = sorted([here] + [n[0] for n in nodes], key=lambda t: (t[0], t[1]))
    lst = ''.join(f'<li class="{"self" if t == here else ""}"><span class="d">{e(_when(t[0]))}</span> '
                  + (f'<b>This article</b>' if t == here else e(story_of(t)[0].get("title") or '')) + '</li>' for t in allk)
    more = f' The thread runs to {total} stories; the nearest {len(nodes)} are pinned.' if total > len(nodes) else ''
    return (f'<div class="rt"><h4>The Red Thread</h4><div class="rtd">Pinned to the editor’s corkboard: every story this one is tied to, in either direction, and the ones those are tied to.{more} Paranoia optional; sources attached.</div>'
            f'<div class="board" style="height:{H}in"><div class="me" style="left:{W / 2 - .7}in;top:0;width:1.26in">This story</div>{svg}{cards}{pins}</div>'
            f'<div class="rtl"><div class="rtlh">The thread, in order</div><ol>{lst}</ol></div></div>')

# ---------------------------------------------------------------- single-article reprints (the page's print icon)
RCSS = '''
@page{@top-center{content:"@HEAD@";font:7pt FellSC;letter-spacing:.14em;color:#3a332a;border-bottom:.5pt solid #3a332a;width:100%;padding-bottom:3pt;margin-bottom:6pt}}
html{font:9.4pt/1.4 Std,serif}
.rp-top{text-align:center;font:7.5pt FellSC;letter-spacing:.3em;color:#4a4237;margin-bottom:1pt}
.rp-top::before,.rp-top::after{content:"  ❦  "}
.rp-mast{text-align:center;border-top:3pt double #1c1813;border-bottom:3pt double #1c1813;padding:4pt 0 3pt;margin-bottom:3pt}
.rp-mast h1{font:40pt/1 Fraktur;margin:1pt 0 2pt}
.rp-line{display:flex;justify-content:space-between;font:7.5pt FellSC;letter-spacing:.14em;border-bottom:.6pt solid #1c1813;padding:2pt 2pt 3pt;margin-bottom:14pt}
.rp-kick{text-align:center;font:9pt FellSC;letter-spacing:.26em;margin-bottom:5pt}
.rp-kick b{font-weight:normal;border:.7pt solid #1c1813;padding:1pt 6pt 0;margin-left:6pt;letter-spacing:.18em}
.rp-kick b.critical{background:#1c1813;color:#f4ecd9}
.rp-h{font:bold 31pt/1.04 Std;text-align:center;margin:0 .15in 8pt;hyphens:manual;letter-spacing:-.005em}
.rp-deck{font:italic 13pt/1.32 Std;text-align:center;margin:0 .55in 9pt;color:#2a241c;hyphens:manual}
.rp-by{display:flex;align-items:center;gap:10pt;font:8pt FellSC;letter-spacing:.2em;color:#3a332a;margin:0 0 12pt}
.rp-by::before,.rp-by::after{content:"";flex:1;border-top:.6pt solid #1c1813}
.rp-body{column-count:3;column-gap:15pt;column-rule:.4pt solid #8c8170;text-align:justify}
.rp-body p{margin:0 0 5pt;text-indent:1.1em;orphans:3;widows:3}
.rp-body p.first{text-indent:0}
.rp-body p.first::first-line{font-variant:small-caps;letter-spacing:.04em}
.rp-body .techk{font:7.6pt FellSC;letter-spacing:.2em;margin:9pt 0 5pt}
.rp-pull{column-span:all;margin:12pt .3in 13pt;padding:9pt 0 8pt;border-top:2.5pt solid #1c1813;border-bottom:.6pt solid #1c1813;text-align:center;font:italic 16.5pt/1.28 Std;hyphens:manual}
.rp-pull::before{content:"“";display:block;font:34pt/0.5 Std;margin:6pt 0 2pt;color:#6b604f}
.rp-take{break-inside:avoid;border:.7pt solid #1c1813;outline:.5pt solid #1c1813;outline-offset:2pt;background:#efe5cf;padding:6pt 8pt 2pt;margin:10pt 2pt}
.rp-take .techk{margin-top:2pt}
.rp-end{text-align:center;font:12pt Fell;color:#6b604f;margin:4pt 0 0}
.rp-src{margin-top:12pt;border-top:1.5pt double #1c1813;padding-top:6pt;break-inside:avoid}
.rp-src h4{font:8pt FellSC;letter-spacing:.24em;text-align:center;margin:0 0 5pt}
.rp-src ol{columns:2;column-gap:16pt;margin:0;padding-left:14pt;font:7.4pt/1.35 Std;text-align:left}
.rp-src li{margin:0 0 3pt;break-inside:avoid}.rp-src li span{color:#6b604f;word-break:break-all}
.rp-ads-h{margin:14pt 0 0;text-align:center;font:7.5pt FellSC;letter-spacing:.34em;color:#4a4237}
.rp-ads-h::before,.rp-ads-h::after{content:" ——— "}
.rp-colo{margin-top:10pt;border-top:.6pt solid #1c1813;padding-top:4pt;text-align:center;font:italic 7pt Fell;color:#4a4237}
'''

class Reprint:
    def __init__(self, ed, name, dateline, no, fonts, ed_id='', ed_dir='.'):
        self.ed, self.name, self.dateline, self.no, self.fonts = ed, name, dateline, no, fonts
        self.eid = ed_id or str(ed.get('date') or ''); self.th = Threads(ed_dir)
        try: self.d = datetime.date.fromisoformat(str(ed.get('date'))[:10])
        except Exception: self.d = datetime.date.today()
        self.long = self.d.strftime('%A, %B ') + str(self.d.day) + self.d.strftime(', %Y')
        own = [a for a in (ed.get('ads') or []) if a and a.get('head')]
        self.ads = own + [a for a in ADS if a['head'] not in {x['head'] for x in own}]
        self.big = [a for a in self.ads if a.get('size') == 'large' or a.get('lines')] or self.ads
        self.notices = [n for n in (ed.get('notices') or []) if n and n.get('head')] + NOTICES

    def stories(self):
        out = []
        if isinstance(self.ed.get('lead'), dict) and self.ed['lead'].get('title'): out.append(('lead', self.ed['lead'], None))
        for s in self.ed.get('sections') or []:
            for i, it in enumerate(s.get('items') or []):
                if isinstance(it, dict) and it.get('title'): out.append((f'{s["id"]}:{i}', it, s))
        return out

    def ad_rows(self, n, seed):
        rows, ai, bi = [], seed * 5, seed * 3
        for r in range(n):
            lay = LAYOUTS[(seed + r) % len(LAYOUTS)]; cells = []
            for span in lay:
                if span > 1: a = self.big[bi % len(self.big)]; bi += 1
                else: a = self.ads[ai % len(self.ads)]; ai += 1
                cells.append((span, wide_ad(a, span)))
            rows.append(ad_row(cells))
        return rows

    def html(self, key, it, sec, nrows, seed, nnot=0):
        words = self.name.split(); nm = self.name
        desk = (sec.get('title') if sec else 'Front Page') or ''
        sev = it.get('severity') if it.get('severity') in SEV else ''
        tags = [t for t in (it.get('tags') or [])[:3]]
        kick = e(desk) + (f'<b class="{sev}">{e(SEV[sev])}</b>' if sev else '')
        ps = [x.strip() for x in unlink(it.get('body') or '').split('\n\n') if x.strip()]
        body = ''.join(f'<p class="{"first" if i == 0 else ""}">{e(x)}</p>' for i, x in enumerate(ps))
        tech = it.get('tech') or it.get('detail')
        if tech: body += '<p class="techk">Technical Detail</p>' + paras(tech).replace('<p>', '<p class="first">', 1)
        if it.get('pull'): body += f'<div class="rp-pull">{e(unlink(it["pull"]))}</div>'
        if it.get('deep'): body += paras(it['deep'])
        if it.get('take'): body += f'<div class="rp-take"><p class="techk">The Editor’s Take</p>{paras(it["take"])}</div>'
        body += '<div class="rp-end">⁂</div>'
        src = [s for s in (it.get('sources') or []) if s and str(s.get('url', '')).startswith('http')]
        srch = ('<div class="rp-src"><h4>Sources &amp; Further Reading</h4><ol>' + ''.join(
            f'<li><a href="{e(s["url"])}">{e(s.get("label") or s["url"])}</a><br><span>{e(s["url"])}</span></li>' for s in src) + '</ol></div>') if src else ''
        nodes, total = self.th.tree((self.eid, key))
        board = thread_board(nodes, total, (self.eid, key), lambda t: self.th.story(*t))
        ads = ('<div class="rp-ads-h">Advertisements</div>' + ''.join(self.ad_rows(nrows, seed))) if nrows else ''
        for r in range(nnot):
            ns = [self.notices[(seed * 4 + r * 4 + j) % len(self.notices)] for j in range(4)]
            ads += ad_row([(1, notice(n).replace('class="notice"', 'class="notice row"')) for n in ns])
        by = 'By the Editor' + (f' &nbsp;·&nbsp; {e(" · ".join(tags))}' if tags else '')
        return f'''<div class="rp-top">A Reprint from the Morning Edition</div>
<div class="rp-mast"><h1>{e(nm)}</h1></div>
<div class="rp-line"><span>{e(self.dateline)}</span><span>{e(self.long)}</span><span>{f"Issue No. {e(self.no)}" if self.no else e(desk)}</span><span>Price: One Patch</span></div>
<div class="rp-kick">{kick}</div><div class="rp-h">{e(it.get("title"))}</div>
{f'<div class="rp-deck">{e(unlink(it["why"]))}</div>' if it.get('why') else ''}
<div class="rp-by">{by}</div><div class="rp-body">{body}</div>{board}{srch}{ads}
<div class="rp-colo">Reprinted from {e(nm)} of {e(self.long)}. The advertisements are works of fiction; the reporting is not, and every claim above names its source.</div>'''

    def doc(self, inner):
        from weasyprint import HTML
        F = 'file://' + os.path.abspath(self.fonts) + '/'
        head = f'{self.name.upper()}  ·  REPRINT  ·  {self.long.upper()}  ·  PAGE " counter(page) "'
        css = (CSS + RCSS + TCSS).replace('@F@', F).replace('@HEAD@', head)
        return HTML(string=f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>{inner}</body></html>', base_url='.').render()

    def render(self, key, it, sec, seed):
        base = self.doc(self.html(key, it, sec, 1, seed)); pages = len(base.pages); best = base
        n = 1
        for n in range(2, 9):
            d = self.doc(self.html(key, it, sec, n, seed))
            if len(d.pages) > pages: n -= 1; break
            best = d
        for m in range(1, 4):
            d = self.doc(self.html(key, it, sec, n, seed, m))
            if len(d.pages) > pages: break
            best = d
        return best


def reprint_sidecar(path):
    """Re-save the reprint with a classic xref table and write <name>.json beside it: everything the page needs to
    append the reader's highlights (annotations) and the Reader's Desk pages without a PDF library."""
    try:
        import pymupdf, io
        from fontTools.ttLib import TTFont
    except Exception as x:
        print('reprint sidecar skipped (pip install pymupdf):', x, file=sys.stderr); return None
    tmp = path + '.tmp'
    d0 = pymupdf.open(path); d0.save(tmp, garbage=0, deflate=True, use_objstms=0); d0.close(); os.replace(tmp, path)
    d = pymupdf.open(path); raw = open(path, 'rb').read()
    sx = int(raw[raw.rindex(b'startxref') + 9:].split()[0])
    ref = lambda k: (d.xref_get_key(-1, k)[1] if d.xref_get_key(-1, k)[0] != 'null' else None)
    pages = []; parent = None
    for p in d:
        par = d.xref_get_key(p.xref, 'Parent')[1]; parent = parent or par
        if par != parent: return None                    # nested page tree: not supported
        obj = d.xref_object(p.xref, compressed=True)
        a = d.xref_get_key(p.xref, 'Annots')
        annots = []
        if a[0] == 'array': annots = re.findall(r'(\d+) 0 R', a[1])
        elif a[0] == 'xref': annots = re.findall(r'(\d+) 0 R', d.xref_object(int(a[1].split()[0]), compressed=True))
        obj = re.sub(r'/Annots\s*(\[[^\]]*\]|\d+ 0 R)', '', obj)
        r = p.rect
        words = [[round(w[0], 1), round(w[1], 1), round(w[2], 1), round(w[3], 1), w[4]] for w in p.get_text('words')]
        pages.append({'xref': p.xref, 'w': round(r.width, 2), 'h': round(r.height, 2), 'dict': obj, 'annots': [int(x) for x in annots], 'words': words})
    fonts = {}
    want = {'Std': 'std', 'Std-Italic': 'stdi', 'Std-Bold': 'stdb', 'FellSC': 'sc', 'Fraktur': 'frak', 'Fell-Italic': 'felli', 'Fell': 'fell'}
    seen = {}
    for p in d:
        for f in p.get_fonts(full=True): seen[f[0]] = f
    for x, f in seen.items():
        base = f[3].split('+', 1)[-1]
        if base not in want: continue
        try:
            content = d.extract_font(x)[3]; t = TTFont(io.BytesIO(content)); upm = t['head'].unitsPerEm
            cm = t.getBestCmap(); hm = t['hmtx']; m = {}
            for cp, gname in cm.items():
                if cp < 32: continue
                m[chr(cp)] = [t.getGlyphID(gname), round(hm[gname][0] * 1000 / upm)]
            fonts[want[base]] = {'ref': x, 'm': m}
        except Exception as e_:
            print('font map skipped:', base, e_, file=sys.stderr)
    info = ref('Info'); root = ref('Root'); idv = d.xref_get_key(-1, 'ID')
    side = {'v': 1, 'size': d.xref_length(), 'startxref': sx, 'root': root, 'info': info,
            'id': idv[1] if idv[0] == 'array' else None, 'pagesRef': parent, 'pagesDict': d.xref_object(int(parent.split()[0]), compressed=True),
            'pages': pages, 'fonts': fonts}
    jp = os.path.splitext(path)[0] + '.json'
    with open(jp, 'w') as fh: json.dump(side, fh, ensure_ascii=False, separators=(',', ':'))
    return jp

def write_reprints(ed, outdir, name, dateline, no, fonts, only=None, ed_id='', ed_dir='.'):
    os.makedirs(outdir, exist_ok=True)
    R = Reprint(ed, name, dateline, no, fonts, ed_id, ed_dir); made = []
    for n, (key, it, sec) in enumerate(R.stories()):
        if only and key not in only: continue
        fn = os.path.join(outdir, key.replace(':', '-') + '.pdf')
        try:
            R.render(key, it, sec, n).write_pdf(fn); made.append(fn)
            try: reprint_sidecar(fn)
            except Exception as x: print('reprint sidecar failed:', key, x, file=sys.stderr)
        except Exception as x:
            print('reprint skipped:', key, x, file=sys.stderr)
    return made

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('edition'); ap.add_argument('out', nargs='?')
    ap.add_argument('--play', action='store_true', help='add the playable puzzles to the issue file (for the web page) and exit')
    ap.add_argument('--name'); ap.add_argument('--dateline'); ap.add_argument('--no', default='')
    ap.add_argument('--reprints', metavar='DIR', help='write a one-article reprint PDF for every story into DIR (named lead.pdf, <desk>-<n>.pdf) and exit')
    ap.add_argument('--fonts', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts'))
    a = ap.parse_args()
    ed = json.load(open(a.edition))
    if a.play:
        play = []
        puzzle_pages(ed, '', play=play)
        ed['play'] = play
        with open(a.edition, 'w') as fh: json.dump(ed, fh, ensure_ascii=False)
        print('play: added', len(play), 'puzzles:', ', '.join(x['kind'] for x in play)); sys.exit(0)
    paper = ed.get('paper') or {}
    if a.reprints:
        ensure_fonts(a.fonts)
        made = write_reprints(ed, a.reprints, a.name or paper.get('name') or 'The Morning Paper', a.dateline if a.dateline is not None else paper.get('dateline', ''), a.no, a.fonts,
                              ed_id=os.path.splitext(os.path.basename(a.edition))[0], ed_dir=os.path.dirname(os.path.abspath(a.edition)))
        print('reprints: wrote', len(made), 'files to', a.reprints); sys.exit(0)
    if not a.out: ap.error('the output PDF path is required')
    name = a.name or paper.get('name') or 'The Morning Paper'
    ensure_fonts(a.fonts)
    p = Paper(ed, name, a.dateline if a.dateline is not None else paper.get('dateline', ''), a.no, a.fonts)
    doc, fill = p.render()
    doc.write_pdf(a.out)
    print('wrote', a.out, os.path.getsize(a.out), 'bytes,', len(doc.pages), 'pages; fillers:', {k: len(v) for k, v in fill.items() if v})
