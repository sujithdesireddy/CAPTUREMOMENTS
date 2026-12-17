/* CaptureMoments — Global UI Interactions, Transitions & Scroll Reveal */

document.addEventListener("DOMContentLoaded", () => {
    // Auto-dismiss non-error flash alerts smoothly after 5 seconds
    const alerts = document.querySelectorAll(".cm-alert");
    alerts.forEach((alertEl) => {
        if (!alertEl.classList.contains("alert-danger")) {
            setTimeout(() => {
                const instance = bootstrap.Alert.getOrCreateInstance(alertEl);
                instance.close();
            }, 5000);
        }
    });

    // Navbar scroll state transition
    const navbar = document.getElementById("mainNavbar");
    if (navbar) {
        const updateNavbar = () => {
            if (window.scrollY > 24) {
                navbar.classList.add("cm-navbar-scrolled");
            } else {
                navbar.classList.remove("cm-navbar-scrolled");
            }
        };
        updateNavbar();
        window.addEventListener("scroll", updateNavbar, { passive: true });
    }

    // Scroll-triggered staggered reveal animations
    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const revealSelectors = [
        ".section-eyebrow",
        ".section-title",
        ".cm-category-card",
        ".cm-photographer-card",
        ".cm-step-card",
        ".cm-testimonial-card",
        ".cm-cta-box",
        ".cm-portfolio-thumb",
        ".cm-stat-card",
        ".cm-panel-card",
    ];
    const revealTargets = Array.from(document.querySelectorAll(revealSelectors.join(", ")))
        .filter((el) => !el.closest(".cm-hero"));

    if (!prefersReducedMotion && "IntersectionObserver" in window && revealTargets.length > 0) {
        revealTargets.forEach((el) => {
            const parentRow = el.closest(".row");
            if (parentRow) {
                const siblings = Array.from(parentRow.children);
                const col = el.closest("[class*='col-']");
                const idx = col ? siblings.indexOf(col) : 0;
                const delayMs = Math.min(Math.max(idx, 0), 5) * 85;
                el.style.transitionDelay = `${delayMs}ms`;
            }
            el.classList.add("cm-reveal");
        });

        const observer = new IntersectionObserver(
            (entries, obs) => {
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        entry.target.classList.add("cm-reveal-visible");
                        obs.unobserve(entry.target);
                    }
                });
            },
            { threshold: 0.12, rootMargin: "0px 0px -36px 0px" }
        );

        revealTargets.forEach((el) => observer.observe(el));
    }

    // Subtle hero parallax depth on scroll
    const heroBg = document.querySelector(".cm-hero-bg");
    if (heroBg && !prefersReducedMotion) {
        let ticking = false;
        window.addEventListener(
            "scroll",
            () => {
                if (!ticking) {
                    window.requestAnimationFrame(() => {
                        const offset = Math.min(window.scrollY * 0.18, 90);
                        heroBg.style.backgroundPosition = `center calc(50% + ${offset}px)`;
                        ticking = false;
                    });
                    ticking = true;
                }
            },
            { passive: true }
        );
    }
});
