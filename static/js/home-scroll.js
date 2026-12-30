// Only the homepage below the resume fold and skill labels uses Lenis.
(() => {
  const tools = document.getElementById('career-tools');
  if (!tools) return;
  const desktop = window.matchMedia(
    '(min-width: 901px) and (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)'
  );
  // Match the native #career-tools anchor, allowing for fractional pixels.
  const start = (parseFloat(getComputedStyle(tools).scrollMarginTop) || 0) + 1;
  let scroller;
  let library;

  function cancelInertia() {
    if (scroller?.isScrolling === 'smooth') scroller.reset();
  }

  function smoothWheel({ event, deltaX, deltaY }) {
    if (event.type !== 'wheel' || event.ctrlKey || Math.abs(deltaX) >= Math.abs(deltaY)) return false;
    // A gesture crossing back into the opening belongs to the browser.
    const top = tools.getBoundingClientRect().top;
    const pending = scroller.isScrolling === 'smooth' ? scroller.targetScroll - window.scrollY : 0;
    if (top <= start && top - pending - deltaY <= start) return true;
    cancelInertia();
    return false;
  }

  function syncPosition() {
    if (!desktop.matches || tools.getBoundingClientRect().top > start) {
      if (!scroller) return;
      window.removeEventListener('keydown', cancelInertia, true);
      window.removeEventListener('pointerdown', cancelInertia, true);
      scroller.destroy();
      scroller = null;
      return;
    }
    if (scroller) return;
    scroller = new window.Lenis({
      autoRaf: true,
      lerp: 0.18,
      syncTouch: false,
      smoothKeyboard: false,
      stopInertiaOnNavigate: true,
      virtualScroll: smoothWheel,
    });
    window.addEventListener('keydown', cancelInertia, true);
    window.addEventListener('pointerdown', cancelInertia, true);
  }

  function syncDevice() {
    if (!desktop.matches) {
      window.removeEventListener('scroll', syncPosition);
      window.removeEventListener('resize', syncPosition);
      syncPosition();
      return;
    }
    // Keep touch and reduced-motion devices off the download path. If the
    // library can't load, the document continues scrolling natively.
    if (!window.Lenis) {
      if (library) return;
      library = document.createElement('script');
      library.src = '/static/vendor/lenis-1.3.32/lenis.min.js';
      library.onload = syncDevice;
      document.head.appendChild(library);
      return;
    }
    window.addEventListener('scroll', syncPosition, { passive: true });
    window.addEventListener('resize', syncPosition, { passive: true });
    syncPosition();
  }

  desktop.addEventListener('change', syncDevice);
  syncDevice();
})();
