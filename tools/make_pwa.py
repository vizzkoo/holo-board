"""Builds the Holo Board website + iPhone web app into _site/ for GitHub Pages.

Inputs (already rebuilt by the workflow):
  app/src/main/assets/index.html   the app page (same one the Android app uses)
  app/src/main/assets/bg.webp      the hologram artwork
  app/src/main/res/mipmap-xxxhdpi/ic_launcher.webp   the gold logo icon
  site/index.html                  the landing page
Usage: python3 tools/make_pwa.py <version-tag>
"""
import json, os, shutil, sys
from PIL import Image

ver = sys.argv[1] if len(sys.argv) > 1 else "dev"
out, app = "_site", "_site/app"
os.makedirs(app, exist_ok=True)

shutil.copy("site/index.html", f"{out}/index.html")
shutil.copy("app/src/main/assets/bg.webp", f"{app}/bg.webp")

# ---- icons ----
logo = Image.open("app/src/main/res/mipmap-xxxhdpi/ic_launcher.webp").convert("RGB")
for name, size in [("icon-192.png", 192), ("icon-512.png", 512), ("apple-touch-icon.png", 180)]:
    logo.resize((size, size), Image.LANCZOS).save(f"{app}/{name}", optimize=True)
mask = Image.new("RGB", (512, 512), (11, 9, 6))
mask.paste(logo.resize((380, 380), Image.LANCZOS), (66, 66))
mask.save(f"{app}/icon-maskable-512.png", optimize=True)

# ---- manifest ----
json.dump({
    "name": "Stack N Scale Holo Board", "short_name": "Holo Board",
    "description": "Animated hologram billboard backdrop for Stack N Scale coaching calls.",
    "id": "./", "start_url": "./", "scope": "./", "display": "standalone", "orientation": "any",
    "background_color": "#0b0906", "theme_color": "#0b0906",
    "icons": [
        {"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {"src": "icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
}, open(f"{app}/manifest.webmanifest", "w"), indent=1)

# ---- offline worker (new version name each deploy so phones pick up updates) ----
open(f"{app}/sw.js", "w").write("""const VERSION = 'holo-%s';
const CORE = ['./', './index.html', './bg.webp', './manifest.webmanifest', './icon-192.png', './icon-512.png', './icon-maskable-512.png', './apple-touch-icon.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(VERSION).then(c => c.addAll(CORE)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const r = e.request; if (r.method !== 'GET') return;
  const u = new URL(r.url);
  if (r.mode === 'navigate') { e.respondWith(fetch(r).then(res => { const c = res.clone(); caches.open(VERSION).then(x => x.put('./index.html', c)); return res; }).catch(() => caches.match('./index.html'))); return; }
  if (u.origin === location.origin || /fonts\\.(googleapis|gstatic)\\.com$/.test(u.hostname)) {
    e.respondWith(caches.match(r).then(hit => { const net = fetch(r).then(res => { if (res.ok || res.type === 'opaque') { const c = res.clone(); caches.open(VERSION).then(x => x.put(r, c)); } return res; }).catch(() => hit); return hit || net; }));
  }
});
""" % ver)

# ---- app page with install support ----
s = open("app/src/main/assets/index.html", encoding="utf-8").read()
def put(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"make_pwa: expected exactly one match for: {old[:60]!r}")
    s = s.replace(old, new)

put('<link rel="preconnect" href="https://fonts.googleapis.com">',
    '<link rel="manifest" href="manifest.webmanifest">\n<link rel="apple-touch-icon" href="apple-touch-icon.png">\n'
    '<link rel="icon" type="image/png" href="icon-192.png">\n<meta name="apple-mobile-web-app-title" content="Holo Board">\n'
    '<link rel="preconnect" href="https://fonts.googleapis.com">')
put('<button class="btn gold" id="presBtn">Present</button>',
    '<button class="btn" id="instBtn" hidden>Install</button>\n  <button class="btn gold" id="presBtn">Present</button>')
put('<div class="toast" id="toast"></div>', '''<div class="toast" id="toast"></div>
<div id="iosTip" hidden style="position:fixed;inset:auto 12px calc(14px + env(safe-area-inset-bottom));z-index:70;background:#fff3d6;color:#1a1204;border-radius:14px;padding:14px 16px;font-size:15px;font-weight:600;box-shadow:0 12px 40px #000c">
  <b style="display:block;font-size:16px;margin-bottom:4px">Add Holo Board to your home screen</b>In Safari, tap the Share button, then <b>Add to Home Screen</b>.
  <button class="btn" id="iosX" style="display:block;margin-top:10px;background:#1a1204;color:#fff3d6;border-color:#1a1204">Got it</button></div>''')
put("drawCards(); syncCtl(); setMode(S.mode); requestAnimationFrame(frame);", """
// ---------- install as a phone app ----------
if ('serviceWorker' in navigator && isSecureContext && location.protocol.startsWith('http')) navigator.serviceWorker.register('sw.js').catch(() => {});
const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
let deferredInstall = null;
addEventListener('beforeinstallprompt', e => { e.preventDefault(); deferredInstall = e; $('#instBtn').hidden = false; });
addEventListener('appinstalled', () => { $('#instBtn').hidden = true; toast('Holo Board is on your home screen'); });
if (!standalone && isIOS) $('#instBtn').hidden = false;
$('#instBtn').onclick = async () => { if (deferredInstall) { deferredInstall.prompt(); const r = await deferredInstall.userChoice; deferredInstall = null; if (r.outcome === 'accepted') $('#instBtn').hidden = true; } else if (isIOS) $('#iosTip').hidden = false; };
$('#iosX').onclick = () => $('#iosTip').hidden = true;

drawCards(); syncCtl(); setMode(S.mode); requestAnimationFrame(frame);""")
open(f"{app}/index.html", "w", encoding="utf-8").write(s)
print("site built:", sorted(os.listdir(out)), sorted(os.listdir(app)))
