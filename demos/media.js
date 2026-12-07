/* Product media: before/after sliders and clips that play only while on screen. */
(function () {
  'use strict';
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var RM = matchMedia('(prefers-reduced-motion:reduce)').matches;
  var IO = 'IntersectionObserver' in window;

  /* Before/after. The range input sits over the picture, so drag, click and the arrow keys all work. */
  $$('.ba').forEach(function (ba) {
    var r = ba.querySelector('input');
    var set = function (v) { ba.style.setProperty('--x', v + '%'); r.value = v; };
    var touched = false;
    r.addEventListener('input', function () { touched = true; set(+r.value); });
    set(+r.value);
    if (RM || !IO) return;
    /* Once, when it first comes into view: sweep across to show both sides, then settle on Cadmium's. */
    var io = new IntersectionObserver(function (es) {
      if (!es[0].isIntersecting) return;
      io.disconnect();
      var keys = [[0, 50], [900, 92], [1900, 8], [2900, 22]], t0 = null, from = 50;
      var step = function (now) {
        if (touched) return;
        if (t0 === null) t0 = now;
        var t = now - t0, i = 1;
        while (i < keys.length && keys[i][0] < t) i++;
        if (i >= keys.length) { set(keys[keys.length - 1][1]); return; }
        var a = keys[i - 1], b = keys[i], k = (t - a[0]) / (b[0] - a[0]);
        k = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
        set(Math.round((a[1] + (b[1] - a[1]) * k) * 10) / 10);
        requestAnimationFrame(step);
      };
      setTimeout(function () { requestAnimationFrame(step); }, 350);
    }, { threshold: .55 });
    io.observe(ba);
  });

  /* Clips: muted, looping, loaded only when near the screen, paused when off it. */
  $$('video[data-auto]').forEach(function (v) {
    v.muted = true; v.loop = true; v.playsInline = true;
    if (RM || !IO) { v.controls = true; v.preload = 'metadata'; return; }
    new IntersectionObserver(function (es) {
      var on = es[0].isIntersecting;
      if (on) { var p = v.play(); if (p && p.catch) p.catch(function () { v.controls = true; }); }
      else v.pause();
    }, { threshold: .35 }).observe(v);
  });

  /* Studio screenshots: tabs switch the picture. */
  $$('[data-shots]').forEach(function (box) {
    var tabs = $$('[data-shot]', box), pics = $$('[data-pic]', box);
    tabs.forEach(function (t) {
      t.addEventListener('click', function () {
        tabs.forEach(function (x) { var on = x === t; x.classList.toggle('on', on); x.setAttribute('aria-selected', String(on)); });
        pics.forEach(function (p) { p.hidden = p.dataset.pic !== t.dataset.shot; });
      });
    });
  });
})();
