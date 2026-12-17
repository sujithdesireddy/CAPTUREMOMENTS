/* CaptureMoments — Booking Form Validation & Live Availability Check */

document.addEventListener("DOMContentLoaded", () => {
    const photographerSelect = document.getElementById("photographer_id");
    const categorySelect = document.getElementById("category");
    const eventDateInput = document.getElementById("event_date");
    const eventTimeSelect = document.getElementById("event_time");
    const availabilityNotice = document.getElementById("availabilityNotice");
    const pricePreview = document.getElementById("selectedPhotographerPreview");
    const previewName = document.getElementById("previewName");
    const previewMeta = document.getElementById("previewMeta");
    const previewPrice = document.getElementById("previewPrice");
    const bookingForm = document.getElementById("bookingForm");

    // Set minimum selectable date to today
    if (eventDateInput) {
        const today = new Date();
        const yyyy = today.getFullYear();
        const mm = String(today.getMonth() + 1).padStart(2, "0");
        const dd = String(today.getDate()).padStart(2, "0");
        eventDateInput.min = `${yyyy}-${mm}-${dd}`;
    }

    function updatePhotographerPreview() {
        if (!photographerSelect || !pricePreview) return;
        const selectedOption = photographerSelect.options[photographerSelect.selectedIndex];
        if (!selectedOption || !selectedOption.value) {
            pricePreview.classList.add("d-none");
            return;
        }
        const specialty = selectedOption.dataset.specialty || "";
        const location = selectedOption.dataset.location || "";
        const price = selectedOption.dataset.price || "";

        if (previewName) previewName.textContent = selectedOption.textContent.split("—")[0].trim();
        if (previewMeta) previewMeta.textContent = `${specialty} • ${location}`;
        if (previewPrice) previewPrice.textContent = `₹${Number(price).toLocaleString("en-IN")}`;
        pricePreview.classList.remove("d-none");

        if (categorySelect && specialty) {
            for (const opt of categorySelect.options) {
                if (opt.value === specialty) {
                    categorySelect.value = specialty;
                    break;
                }
            }
        }
    }

    async function checkAvailability() {
        if (!photographerSelect || !eventDateInput || !availabilityNotice) return;
        const photographerId = photographerSelect.value;
        const dateVal = eventDateInput.value;
        const timeVal = eventTimeSelect ? eventTimeSelect.value : "";

        if (!photographerId || !dateVal) {
            availabilityNotice.className = "small mt-2 d-none";
            availabilityNotice.textContent = "";
            return;
        }

        try {
            const response = await fetch(
                `/api/photographers/${encodeURIComponent(photographerId)}/availability?date=${encodeURIComponent(dateVal)}&time=${encodeURIComponent(timeVal)}`
            );
            const data = await response.json();
            availabilityNotice.classList.remove("d-none", "text-success", "text-danger");
            if (data.available) {
                availabilityNotice.classList.add("text-success");
                availabilityNotice.innerHTML = `<i class="fa-solid fa-circle-check me-1"></i> ${data.message}`;
            } else {
                availabilityNotice.classList.add("text-danger");
                availabilityNotice.innerHTML = `<i class="fa-solid fa-circle-xmark me-1"></i> ${data.message}`;
            }
        } catch (err) {
            availabilityNotice.classList.add("d-none");
        }
    }

    if (photographerSelect) {
        updatePhotographerPreview();
        photographerSelect.addEventListener("change", () => {
            updatePhotographerPreview();
            checkAvailability();
        });
    }

    if (eventDateInput) {
        eventDateInput.addEventListener("change", checkAvailability);
    }

    if (eventTimeSelect) {
        eventTimeSelect.addEventListener("change", checkAvailability);
    }

    if (bookingForm) {
        bookingForm.addEventListener("submit", (event) => {
            if (!bookingForm.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            bookingForm.classList.add("was-validated");
        });
    }
});
