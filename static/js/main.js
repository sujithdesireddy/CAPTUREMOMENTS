/* CaptureMoments — Global UI Interactions */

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

    // Subtle navbar shadow on scroll
    const navbar = document.getElementById("mainNavbar");
    if (navbar) {
        window.addEventListener("scroll", () => {
            if (window.scrollY > 24) {
                navbar.style.boxShadow = "0 10px 30px rgba(0, 0, 0, 0.25)";
            } else {
                navbar.style.boxShadow = "none";
            }
        });
    }
});
