// ResuMate Application Scripts (Theme toggle and scroll reveal animations)
(function () {
  const root = document.documentElement;
  const key = "resumate-theme";
  const saved = localStorage.getItem(key);
  const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  const initialTheme = saved || (prefersDark ? "dark" : "light");

  function applyTheme(theme) {
    const isDark = (theme === "dark");
    if (isDark) {
      root.classList.add("theme-dark");
    } else {
      root.classList.remove("theme-dark");
    }
    const btn = document.getElementById("themeToggle");
    if (btn) {
      btn.textContent = isDark ? "Light" : "Dark";
      btn.setAttribute("aria-label", isDark ? "Light theme" : "Dark theme");
      btn.title = isDark ? "Switch to light mode" : "Switch to dark mode";
    }
  }

  applyTheme(initialTheme);

  function initInteractive() {
    const photo = document.querySelector(".nav-google-photo");
    if (photo) {
      photo.addEventListener("load", () => { photo.hidden = false; });
      if (photo.complete && photo.naturalWidth > 0) photo.hidden = false;
    }
    const btn = document.getElementById("themeToggle");
    if (btn) {
      btn.addEventListener("click", function () {
        const next = root.classList.contains("theme-dark") ? "light" : "dark";
        localStorage.setItem(key, next);
        applyTheme(next);
      });
    }

    const mobileToggle = document.getElementById("mobileMenuToggle");
    const navLinks = document.getElementById("navLinks");
    if (mobileToggle && navLinks) {
      mobileToggle.addEventListener("click", function (e) {
        e.stopPropagation();
        const isOpen = navLinks.classList.toggle("mobile-open");
        mobileToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
      });

      navLinks.querySelectorAll("a").forEach(function (link) {
        link.addEventListener("click", function () {
          navLinks.classList.remove("mobile-open");
          mobileToggle.setAttribute("aria-expanded", "false");
        });
      });

      document.addEventListener("click", function (e) {
        if (!navLinks.contains(e.target) && !mobileToggle.contains(e.target)) {
          if (navLinks.classList.contains("mobile-open")) {
            navLinks.classList.remove("mobile-open");
            mobileToggle.setAttribute("aria-expanded", "false");
          }
        }
      });
    }

    // Forms opt into a deterministic pending state so async forms can opt out
    // and restore controls when they display inline validation errors.
    document.querySelectorAll("form[data-busy-state]").forEach(function (form) {
      form.addEventListener("submit", function () {
        if (form.dataset.submitting === "true") return;
        form.dataset.submitting = "true";
        form.setAttribute("aria-busy", "true");
        form.querySelectorAll("button[type='submit'], input[type='submit']").forEach(function (button) {
          button.disabled = true;
          button.setAttribute("aria-disabled", "true");
          if (!button.dataset.originalLabel) button.dataset.originalLabel = button.value || button.textContent || "Submit";
          if (button.tagName === "INPUT") button.value = "Please wait…";
          else button.textContent = "Please wait…";
        });
      });
    });

    // Feature sections start visible, including without JavaScript or with reduced motion.
    if ("IntersectionObserver" in window && window.matchMedia("(prefers-reduced-motion: no-preference)").matches) {
      const sections = document.querySelectorAll("[data-motion-section]");
      if (sections.length) {
        const observer = new IntersectionObserver((entries) => {
          for (const entry of entries) {
            if (!entry.isIntersecting || entry.intersectionRatio < 0.5) continue;
            entry.target.classList.add("motion-arrived");
            observer.unobserve(entry.target);
          }
        }, { threshold: 0.5 });
        for (const section of sections) {
          // Let the page entrance handle sections already mostly in view.
          const bounds = section.getBoundingClientRect();
          if (bounds.top + bounds.height / 2 >= window.innerHeight) observer.observe(section);
        }
      }
    }

    // Prefetch internal feature pages on hover/focus so navigation feels instant.
    const prefetched = new Set();
    const prefetchPrefixes = ["/resume", "/interview", "/coding", "/roadmap", "/book-call", "/career-map"];
    function maybePrefetch(target) {
      const link = target && target.closest ? target.closest("a[href]") : null;
      if (!link || link.target === "_blank" || link.hasAttribute("download")) return;
      const href = link.getAttribute("href") || "";
      if (!href.startsWith("/") || href.startsWith("//") || prefetched.has(href)) return;
      if (!prefetchPrefixes.some(function (p) { return href === p || href.startsWith(p + "/") || href.startsWith(p + "?"); })) return;
      prefetched.add(href);
      const hint = document.createElement("link");
      hint.rel = "prefetch";
      hint.href = href;
      document.head.appendChild(hint);
    }
    document.addEventListener("pointerenter", function (e) { maybePrefetch(e.target); }, true);
    document.addEventListener("focusin", function (e) { maybePrefetch(e.target); }, true);

    const items = document.querySelectorAll(".reveal-on-scroll");
    if (items.length > 0) {
      if (!("IntersectionObserver" in window)) {
        items.forEach(function (item) { item.classList.add("is-visible"); });
        return;
      }
      const observer = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      }, { threshold: 0.12 });
      items.forEach(function (item) { observer.observe(item); });
    }
  }

  if (document.readyState === "loading") {
    window.addEventListener("DOMContentLoaded", initInteractive);
  } else {
    initInteractive();
  }
})();
