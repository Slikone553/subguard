document.addEventListener("DOMContentLoaded", () => {
    const buttons = document.querySelectorAll(".btn-mark-read");
    const navBadge = document.getElementById("navUnreadBadge");

    // asynchronni oznaceni upominky jako prectene bez znovunacteni stranky
    buttons.forEach((btn) => {
        btn.addEventListener("click", async () => {
            const id = btn.dataset.id;
            btn.disabled = true;

            const response = await fetch(`/upominky/${id}/precteno`, {
                method: "POST",
                headers: { "X-Requested-With": "XMLHttpRequest" },
            });

            if (!response.ok) {
                btn.disabled = false;
                return;
            }

            const data = await response.json();
            const card = btn.closest(".reminder-item");
            if (card) {
                card.classList.remove("bg-white", "border-warning");
                card.classList.add("bg-light", "text-muted");
                const actionBox = card.querySelector(".reminder-action");
                if (actionBox) {
                    actionBox.innerHTML = '<span class="badge text-bg-secondary">Přečteno</span>';
                }
            }

            // aktualizace poctu neprectenych v horni navigaci
            if (navBadge) {
                if (data.zbyva_neprectenych > 0) {
                    navBadge.textContent = data.zbyva_neprectenych;
                } else {
                    navBadge.remove();
                }
            }
        });
    });
});