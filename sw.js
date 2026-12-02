// 만원의행복의 서비스 워커.
// - 페이지와 자료(data.json)는 열 때마다 서버에 새것이 있는지 묻고, 인터넷이 안 될 때만 저장해 둔 것을 쓴다.
// - 이름이 manwonhappy- 로 시작하는 저장분만 다룬다.
var PREFIX = 'manwonhappy-', CACHE = PREFIX + 'c0bb0104';
var HOME = new URL('./', self.location).pathname;
var FILES = ['./index.html', './data.json', './privacy.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './apple-touch-icon.png'];
function mine(req) { return caches.open(CACHE).then(function (c) { return c.match(req); }); }
function fresh(url, key) {
  return fetch(url, { cache: 'no-cache' }).then(function (r) {
    if (r.ok) { var cp = r.clone(); caches.open(CACHE).then(function (c) { c.put(key, cp); }); }
    return r;
  }).catch(function () { return mine(key); });
}
self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) {
    return Promise.all(FILES.map(function (u) { return c.add(new Request(u, { cache: 'reload' })).catch(function () { /* 하나가 빠져도 나머지는 저장한다 */ }); }));
  }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    return Promise.all(ks.filter(function (k) { return k.indexOf(PREFIX) === 0 && k !== CACHE; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
self.addEventListener('fetch', function (e) {
  var u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin || u.pathname.indexOf(HOME) !== 0) return;
  var rest = u.pathname.slice(HOME.length);
  if (e.request.mode === 'navigate') {
    if (rest === '' || rest === 'index.html') e.respondWith(fresh(e.request.url, './index.html'));
    else if (rest === 'privacy.html') e.respondWith(fresh(e.request.url, './privacy.html'));
    return;
  }
  if (rest === 'data.json') { e.respondWith(fresh(e.request.url, './data.json')); return; }
  e.respondWith(mine(e.request).then(function (hit) { return hit || fetch(e.request); }));
});
