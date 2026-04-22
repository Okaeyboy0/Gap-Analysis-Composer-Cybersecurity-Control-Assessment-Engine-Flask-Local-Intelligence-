console.log("Gap Analysis Composer loaded.");

async function postAndDownload(url, payload, filename) {
    const response = await fetch(url, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(payload)
    });

    const blob = await response.blob();
    const downloadUrl = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = downloadUrl;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(downloadUrl);
}

async function openPrintReport(payload) {
    const response = await fetch("/print-report", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(payload)
    });

    const html = await response.text();
    const printWindow = window.open("", "_blank");
    printWindow.document.open();
    printWindow.document.write(html);
    printWindow.document.close();
}

function setupRevealAnimations() {
    const reveals = document.querySelectorAll(".reveal");

    if (!("IntersectionObserver" in window)) {
        reveals.forEach((el) => el.classList.add("is-visible"));
        return;
    }

    const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                entry.target.classList.add("is-visible");
                observer.unobserve(entry.target);
            }
        });
    }, {
        threshold: 0.1
    });

    reveals.forEach((el) => observer.observe(el));
}

function setupLearningForm() {
    const form = document.getElementById("learning-feedback-form");
    const message = document.getElementById("learning-feedback-message");

    if (!form || !message) {
        return;
    }

    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        const payload = {
            sentence: document.getElementById("feedback-sentence")?.value?.trim() || "",
            control: document.getElementById("feedback-control")?.value || "",
            scope: document.getElementById("feedback-scope")?.value?.trim() || "",
            target_value: document.getElementById("feedback-target")?.value?.trim() || "",
            description: document.getElementById("feedback-description")?.value?.trim() || ""
        };

        message.className = "feedback-message";
        message.textContent = "Saving correction...";

        try {
            const response = await fetch("/learning/feedback", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(payload)
            });

            const data = await response.json();

            if (!response.ok || !data.ok) {
                message.classList.add("error");
                message.textContent = data.message || "Could not save learning correction.";
                return;
            }

            message.classList.add("success");
            message.textContent = data.message || "Local correction saved successfully.";
            form.reset();
        } catch (error) {
            message.classList.add("error");
            message.textContent = "Network error while storing local correction.";
        }
    });
}

function drawRadarChart(series) {
    const canvas = document.getElementById("radarChart");
    if (!canvas || !series || !series.length) {
        return;
    }

    const ctx = canvas.getContext("2d");
    const width = canvas.width;
    const height = canvas.height;
    const cx = width / 2;
    const cy = height / 2;
    const radius = 145;
    const levels = 5;
    const stepAngle = (Math.PI * 2) / series.length;

    ctx.clearRect(0, 0, width, height);

    for (let level = 1; level <= levels; level++) {
        const r = (radius / levels) * level;
        ctx.beginPath();

        for (let i = 0; i < series.length; i++) {
            const angle = -Math.PI / 2 + i * stepAngle;
            const x = cx + Math.cos(angle) * r;
            const y = cy + Math.sin(angle) * r;

            if (i === 0) {
                ctx.moveTo(x, y);
            } else {
                ctx.lineTo(x, y);
            }
        }

        ctx.closePath();
        ctx.strokeStyle = "rgba(255,255,255,0.10)";
        ctx.lineWidth = 1;
        ctx.stroke();
    }

    for (let i = 0; i < series.length; i++) {
        const angle = -Math.PI / 2 + i * stepAngle;
        const x = cx + Math.cos(angle) * radius;
        const y = cy + Math.sin(angle) * radius;

        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(x, y);
        ctx.strokeStyle = "rgba(255,255,255,0.12)";
        ctx.stroke();

        const labelX = cx + Math.cos(angle) * (radius + 24);
        const labelY = cy + Math.sin(angle) * (radius + 24);

        ctx.fillStyle = "rgba(238,244,251,0.92)";
        ctx.font = "12px Arial";
        ctx.textAlign = labelX < cx - 20 ? "right" : labelX > cx + 20 ? "left" : "center";
        ctx.fillText(series[i].label, labelX, labelY);
    }

    ctx.beginPath();
    for (let i = 0; i < series.length; i++) {
        const value = Math.max(0, Math.min(100, series[i].value));
        const angle = -Math.PI / 2 + i * stepAngle;
        const r = radius * (value / 100);
        const x = cx + Math.cos(angle) * r;
        const y = cy + Math.sin(angle) * r;

        if (i === 0) {
            ctx.moveTo(x, y);
        } else {
            ctx.lineTo(x, y);
        }
    }
    ctx.closePath();
    ctx.fillStyle = "rgba(95,211,255,0.18)";
    ctx.strokeStyle = "#5fd3ff";
    ctx.lineWidth = 2;
    ctx.fill();
    ctx.stroke();

    for (let i = 0; i < series.length; i++) {
        const value = Math.max(0, Math.min(100, series[i].value));
        const angle = -Math.PI / 2 + i * stepAngle;
        const r = radius * (value / 100);
        const x = cx + Math.cos(angle) * r;
        const y = cy + Math.sin(angle) * r;

        ctx.beginPath();
        ctx.arc(x, y, 4, 0, Math.PI * 2);
        ctx.fillStyle = "#7c5cff";
        ctx.fill();
        ctx.strokeStyle = "#d9e6ff";
        ctx.lineWidth = 1;
        ctx.stroke();
    }
}

document.addEventListener("DOMContentLoaded", () => {
    const payload = {
        results: window.APP_ANALYSIS_DATA?.results || [],
        summary: window.APP_ANALYSIS_DATA?.summary || {},
        extracted_controls: window.APP_ANALYSIS_DATA?.extracted_controls || [],
        analysis_source: window.APP_ANALYSIS_DATA?.analysis_source || "Unknown"
    };

    const exportJsonBtn = document.getElementById("export-json-btn");
    const exportCsvBtn = document.getElementById("export-csv-btn");
    const printReportBtn = document.getElementById("print-report-btn");

    if (exportJsonBtn) {
        exportJsonBtn.addEventListener("click", async () => {
            await postAndDownload("/export/json", payload, "gap_analysis_report.json");
        });
    }

    if (exportCsvBtn) {
        exportCsvBtn.addEventListener("click", async () => {
            await postAndDownload("/export/csv", payload, "gap_analysis_results.csv");
        });
    }

    if (printReportBtn) {
        printReportBtn.addEventListener("click", async () => {
            await openPrintReport(payload);
        });
    }

    setupRevealAnimations();
    setupLearningForm();
    drawRadarChart(window.APP_ANALYSIS_DATA?.radar_series || []);
});