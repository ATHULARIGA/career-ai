// Local comparison only. Keep the existing resume fold on native scrolling.
(() => {
  const tools = document.getElementById('career-tools');
  if (!tools || !window.Lenis) return;

  // Match the native #career-tools landing position, allowing fractional pixels.
  const start = parseFloat(getComputedStyle(tools).scrollMarginTop) + 1;

  const desktop = window.matchMedia(
    '(min-width: 901px) and (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)'
  );
  let scroller;

  function sync() {
    if (!desktop.matches) {
      scroller?.destroy();
      scroller = null;
      return;
    }
    scroller ??= new window.Lenis({
      autoRaf: true,
      lerp: 0.18,
      syncTouch: false,
      smoothKeyboard: false,
      stopInertiaOnNavigate: true,
      virtualScroll({ event, deltaX, deltaY }) {
        if (event.type !== 'wheel' || event.ctrlKey || Math.abs(deltaX) >= Math.abs(deltaY)) return false;
        // Keep both ends of the gesture below the fold, including pending inertia.
        const top = tools.getBoundingClientRect().top;
        const moving = scroller.isScrolling === 'smooth';
        const pending = moving ? scroller.targetScroll - window.scrollY : 0;
        if (top <= start && top - pending - deltaY <= start) return true;
        if (moving) scroller.reset();
        return false;
      },
    });
  }

  // Give the browser control immediately on keyboard navigation, clicks or taps.
  function cancelInertia() {
    if (scroller?.isScrolling === 'smooth') scroller.reset();
  }

  window.addEventListener('keydown', cancelInertia, { capture: true });
  window.addEventListener('pointerdown', cancelInertia, { capture: true });
  desktop.addEventListener('change', sync);
  sync();
})();
