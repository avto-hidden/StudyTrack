const canvas = document.getElementById("progressChart");
const source = document.getElementById("chart-data");

if (canvas && source) {
    if (typeof Chart === "undefined") {
        canvas.parentElement.hidden = true;
        document.getElementById("chart-error").hidden = false;
    } else {
        const data = JSON.parse(source.textContent);

        const colors = {
            Listening: "#60a5fa",
            Reading: "#34d399",
            Writing: "#fbbf24",
            Speaking: "#c084fc",
            Overall: "#f8fafc"
        };

        const datasets = Object.entries(colors).map(([skill, color]) => ({
            label: skill,
            data: data[skill.toLowerCase()],
            borderColor: color,
            backgroundColor: color,
            borderWidth: skill === "Overall" ? 4 : 2,
            pointRadius: 4,
            pointHoverRadius: 7,
            tension: 0.15
        }));

        new Chart(canvas, {
            type: "line",

            data: {
                labels: data.labels,
                datasets: datasets
            },

            options: {
                responsive: true,
                maintainAspectRatio: false,

                interaction: {
                    mode: "index",
                    intersect: false
                },

                plugins: {
                    legend: {
                        position: "bottom",
                        labels: {
                            color: "#e2e8f0"
                        }
                    }
                },

                scales: {
                    y: {
                        min: 0,
                        max: 9,
                        ticks: {
                            stepSize: 1,
                            color: "#94a3b8"
                        },
                        grid: {
                            color: "#29394f"
                        }
                    },

                    x: {
                        ticks: {
                            color: "#94a3b8"
                        },
                        grid: {
                            color: "#29394f"
                        }
                    }
                }
            }
        });
    }
}