document.addEventListener("DOMContentLoaded", () => {
    // nacteni prvku formulare
    const templateSelect = document.getElementById("id_sablony_tarifu");
    const trialCheckbox = document.getElementById("rezim_free_trial");
    const trialWrapper = document.getElementById("trialDateWrapper");
    const trialDateInput = document.getElementById("konec_zkusebni_doby");
    const paymentDateInput = document.getElementById("termin_dalsi_platby");

    // zobrazeni nebo skryti pole pro datum konce free trialu
    function aktualizujTrialPole() {
        if (!trialCheckbox || !trialWrapper) return;
        const aktivni = trialCheckbox.checked;
        trialWrapper.style.display = aktivni ? "" : "none";
        if (trialDateInput) {
            trialDateInput.required = aktivni;
        }
    }

    // automaticke predvyplneni poli podle vybrane sablony tarifu
    async function predvyplnZeSablony() {
        const tarifId = templateSelect.value;
        if (!tarifId) return;

        const response = await fetch(`/portfolio/tarif/${tarifId}`);
        if (!response.ok) return;
        const data = await response.json();

        document.getElementById("vlastni_oznaceni").value = data.vlastni_oznaceni;
        document.getElementById("id_kategorie").value = data.id_kategorie;
        document.getElementById("uctovana_castka").value = data.uctovana_castka;
        document.getElementById("kod_meny").value = data.kod_meny;
        document.getElementById("platebni_cyklus").value = data.platebni_cyklus;
        document.getElementById("pocet_podilniku").value = data.pocet_podilniku;
    }

    // pri vyplneni konce trialu doplni prazdny termin dalsi platby
    if (trialDateInput && paymentDateInput) {
        trialDateInput.addEventListener("change", () => {
            if (!paymentDateInput.value) {
                paymentDateInput.value = trialDateInput.value;
            }
        });
    }

    // nastaveni vychoziho stavu free trial checkboxu
    if (trialCheckbox) {
        if (trialCheckbox.dataset.checked === "1") {
            trialCheckbox.checked = true;
        }
        trialCheckbox.addEventListener("change", aktualizujTrialPole);
        aktualizujTrialPole();
    }

    // reakce na zmenu sablony v selectu
    if (templateSelect) {
        templateSelect.addEventListener("change", predvyplnZeSablony);
    }
});