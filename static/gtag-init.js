(function () {
  var scriptEl = document.currentScript;
  var tagId = scriptEl ? (scriptEl.getAttribute('data-ga-id') || '').trim() : '';

  window.dataLayer = window.dataLayer || [];
  function gtag() {
    window.dataLayer.push(arguments);
  }
  window.gtag = window.gtag || gtag;

  if (tagId) {
    gtag('js', new Date());
    if (tagId.indexOf('GTM-') !== 0) {
      gtag('config', tagId);
    }
  }

  window.resumateTrack = window.resumateTrack || function (eventName, params) {
    if (typeof window.gtag === 'function') {
      window.gtag('event', eventName, params || {});
    }
  };

  window.resumateTrackOnce = window.resumateTrackOnce || function (key, eventName, params) {
    try {
      if (sessionStorage.getItem('resumate_ga4_' + key)) return;
      sessionStorage.setItem('resumate_ga4_' + key, '1');
    } catch (e) {}
    window.resumateTrack(eventName, params);
  };

  function flushDeclarativeTrackOnce() {
    document.querySelectorAll('[data-resumate-track-once][data-track-event]').forEach(function (el) {
      var key = el.getAttribute('data-resumate-track-once');
      var evt = el.getAttribute('data-track-event');
      var params = {};
      try { params = JSON.parse(el.getAttribute('data-track-params') || '{}'); } catch (e) {}
      if (key && evt) window.resumateTrackOnce(key, evt, params);
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', flushDeclarativeTrackOnce);
  } else {
    flushDeclarativeTrackOnce();
  }
})();
