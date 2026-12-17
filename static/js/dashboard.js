/* CaptureMoments — Customer & Admin Dashboard Helpers */

document.addEventListener("DOMContentLoaded", () => {
    // Populate Edit Photographer Modal cleanly when clicked in Admin panel
    const editModal = document.getElementById("editPhotographerModal");
    if (editModal) {
        editModal.addEventListener("show.bs.modal", (event) => {
            const button = event.relatedTarget;
            if (!button) return;

            const form = document.getElementById("editPhotographerForm");
            form.action = button.getAttribute("data-action");
            document.getElementById("edit_name").value = button.getAttribute("data-name") || "";
            document.getElementById("edit_specialization").value = button.getAttribute("data-specialization") || "";
            document.getElementById("edit_location").value = button.getAttribute("data-location") || "";
            document.getElementById("edit_experience").value = button.getAttribute("data-experience") || 1;
            document.getElementById("edit_price").value = button.getAttribute("data-price") || 15000;
            document.getElementById("edit_profile_image").value = button.getAttribute("data-image") || "";
            document.getElementById("edit_description").value = button.getAttribute("data-description") || "";
            document.getElementById("edit_is_featured").checked = button.getAttribute("data-featured") === "true";
        });
    }

    // Confirm destructive actions
    document.querySelectorAll("[data-confirm]").forEach((el) => {
        el.addEventListener("submit", (e) => {
            const msg = el.getAttribute("data-confirm");
            if (msg && !window.confirm(msg)) {
                e.preventDefault();
            }
        });
    });
});
