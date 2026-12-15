document.addEventListener("DOMContentLoaded", () => {
    // nacteni prvku z DOM
    const checkboxes = document.querySelectorAll(".calc-tariff");
    const peopleSelect = document.getElementById("pocetOsob");
    const resMesicne = document.getElementById("resMesicne");
    const resRocne = document.getElementById("resRocne");
    const resNaOsobu = document.getElementById("resNaOsobu");
    const resOsobLabel = document.getElementById("resOsobLabel");

    // formatovani castky do ceskeho tvaru v Kc
    function formatCzk(value) {
        return new Intl.NumberFormat("cs-CZ", {
            minimumFractionDigits: 0,
            maximumFractionDigits: 2,
        }).format(value) + " Kč";
    }

    // odeslani vybranych tarifu na server a aktualizace vysledku
    async function prepocti() {
        const tarifIds = Array.from(checkboxes)
            .filter((cb) => cb.checked)
            .map((cb) => Number(cb.value));
        const pocetOsob = Number(peopleSelect.value);

        // aktualizace popisku poctu osob
        resOsobLabel.textContent = peopleSelect.options[peopleSelect.selectedIndex].text;

        // volani json endpointu pro prepocet
        const response = await fetch("/kalkulacka/vypocet", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ tarif_ids: tarifIds, pocet_osob: pocetOsob }),
        });

        if (!response.ok) return;
        const data = await response.json();

        // vypsani novych hodnot do stranky
        resMesicne.textContent = formatCzk(data.mesicne_celkem);
        resRocne.textContent = formatCzk(data.rocne_celkem);
        resNaOsobu.textContent = formatCzk(data.na_osobu) + " / měs.";
    }

    // napojeni udalosti pri zmene vyberu
    checkboxes.forEach((cb) => cb.addEventListener("change", prepocti));
    peopleSelect.addEventListener("change", prepocti);
});