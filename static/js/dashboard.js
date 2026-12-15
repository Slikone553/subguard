document.addEventListener("DOMContentLoaded", async () => {
    // nastaveni sirky progress baru rozpoctoveho stropu
    const progressBar = document.getElementById("budgetProgressBar");
    if (progressBar && progressBar.dataset.width) {
        progressBar.style.width = `${progressBar.dataset.width}%`;
    }

    // vykresleni kolacoveho grafu kategorii pres Chart.js
    const canvas = document.getElementById("categoryChart");
    const chartContainer = document.getElementById("chartContainer");
    const emptyMsg = document.getElementById("chartEmptyMsg");
    if (!canvas) return;

    const response = await fetch("/prehled/graf-data");
    if (!response.ok) return;
    const data = await response.json();

    if (!data.values || data.values.length === 0) {
        chartContainer.classList.add("d-none");
        emptyMsg.classList.remove("d-none");
        return;
    }

    new Chart(canvas, {
        type: "doughnut",
        data: {
            labels: data.labels,
            datasets: [
                {
                    data: data.values,
                    backgroundColor: data.colors,
                    borderWidth: 2,
                    borderColor: "#ffffff",
                },
            ],
        },
        options: {
            responsive: true,
            plugins: {
                legend: {
                    position: "bottom",
                },
                tooltip: {
                    callbacks: {
                        label: (ctx) => `${ctx.label}: ${ctx.parsed.toFixed(2)} Kč / měs.`,
                    },
                },
            },
        },
    });
});