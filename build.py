#!/usr/bin/env python3
"""Embed the sources into index.html, which is the only file the artifact serves.

  render_pdf.py -> <script type="text/plain" id="tpl-pdf">     (the newsroom extracts and runs it)
  generator.md  -> <script type="text/plain" id="tpl-setup">   (between the ---------- lines; {{SLUG}} is filled in by the page)
  friend.txt    -> <script type="text/plain" id="tpl-friend">  (the "share with a friend" note)

usage: python3 build.py          rewrite index.html in place
       python3 build.py --check  exit 1 if index.html is out of date
"""
import html, re, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent
esc = lambda t: html.escape(t, quote=False)

def block(page, tid, fn):
    m = re.search(r'(<script type="text/plain" id="%s">)(.*?)(</script>)' % re.escape(tid), page, re.S)
    if not m: sys.exit(f'build: no <script id="{tid}"> in index.html')
    return page[:m.start(2)] + fn(m.group(2)) + page[m.end(2):]

def setup(body):
    head, sep, rest = body.partition('\n----------\n')
    _, sep2, tail = rest.rpartition('\n----------')
    if not sep or not sep2: sys.exit('build: tpl-setup has lost its ---------- markers')
    return head + sep + esc((ROOT / 'generator.md').read_text().rstrip('\n')) + sep2 + tail

def build():
    page = (ROOT / 'index.html').read_text()
    page = block(page, 'tpl-pdf', lambda _: esc((ROOT / 'render_pdf.py').read_text()))
    page = block(page, 'tpl-setup', setup)
    page = block(page, 'tpl-friend', lambda _: esc((ROOT / 'friend.txt').read_text()))
    return page

if __name__ == '__main__':
    new, old = build(), (ROOT / 'index.html').read_text()
    if '--check' in sys.argv:
        sys.exit(0 if new == old else 'index.html is out of date: run python3 build.py')
    (ROOT / 'index.html').write_text(new)
    print('index.html', 'updated' if new != old else 'already up to date')
