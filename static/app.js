
document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    // --------------------------------------------------
    // CONFIGURATION
    // --------------------------------------------------

    const palette = {
        plum: "#084a86",
        berry: "#0877c4",
        pink: "#8fe35a",
        lilac: "#c8b3e5",
        peach: "#f2b99e",
        mint: "#b8cbb8",
        muted: "#557689",
        line: "#a9d3ea",
        cream: "#fbfeff"
    };

    const categoryColors = [
        "#1c95e0",
        "#6cc932",
        "#ffbf2e",
        "#35cfd0",
        "#ff7fb0"
    ];

    const money = (value) =>
        `${Number(value || 0).toLocaleString("en-US", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        })} ${chartData?.currency || ""}`;

    const chartDataElement = document.getElementById("chart-data");
    let chartData = {
        categories: [],
        category_amounts: [],
        daily_dates: [],
        daily_amounts: []
    };

    if (chartDataElement) {
        try {
            chartData = JSON.parse(chartDataElement.textContent);
        } catch (error) {
            console.error("Tounou: chart data could not be read.", error);
        }
    }


    // --------------------------------------------------
    // CHART DEFAULTS
    // --------------------------------------------------

    if (typeof Chart !== "undefined") {
        Chart.defaults.font.family = '"Open Sans", sans-serif';
        Chart.defaults.color = palette.muted;
        Chart.defaults.animation.duration = 1000;
        Chart.defaults.plugins.legend.display = false;
        Chart.defaults.plugins.tooltip.backgroundColor = palette.plum;
        Chart.defaults.plugins.tooltip.titleFont = {
            family: '"Open Sans", sans-serif',
            size: 11,
            weight: "700"
        };
        Chart.defaults.plugins.tooltip.bodyFont = {
            family: '"Open Sans", sans-serif',
            size: 10
        };
        Chart.defaults.plugins.tooltip.padding = 11;
        Chart.defaults.plugins.tooltip.cornerRadius = 9;
    }


    // --------------------------------------------------
    // DAILY SPENDING CHART
    // --------------------------------------------------

    const dailyCanvas = document.getElementById("dailyChart");
    const dailyEmpty = document.getElementById("dailyEmpty");

    if (dailyCanvas && typeof Chart !== "undefined") {
        const labels = chartData.daily_dates || [];
        const values = chartData.daily_amounts || [];

        if (labels.length === 0) {
            if (dailyEmpty) dailyEmpty.style.display = "flex";
        } else {
            if (dailyEmpty) dailyEmpty.style.display = "none";

            const context = dailyCanvas.getContext("2d");
            const gradient = context.createLinearGradient(0, 0, 0, 260);

            gradient.addColorStop(0, "rgba(28, 149, 224, 0.30)");
            gradient.addColorStop(1, "rgba(28, 149, 224, 0.015)");

            new Chart(context, {
                type: "line",
                data: {
                    labels: labels,
                    datasets: [{
                        label: "Daily spending",
                        data: values,
                        borderColor: palette.berry,
                        backgroundColor: gradient,
                        borderWidth: 2.5,
                        fill: true,
                        tension: 0.38,
                        pointRadius: 3,
                        pointHoverRadius: 6,
                        pointBackgroundColor: palette.cream,
                        pointBorderColor: palette.berry,
                        pointBorderWidth: 2,
                        pointHoverBackgroundColor: palette.pink,
                        pointHoverBorderColor: palette.plum
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    interaction: {
                        intersect: false,
                        mode: "index"
                    },
                    plugins: {
                        tooltip: {
                            callbacks: {
                                label: (context) =>
                                    ` ${money(context.parsed.y)}`
                            }
                        }
                    },
                    scales: {
                        x: {
                            grid: { display: false },
                            border: { display: false },
                            ticks: {
                                maxTicksLimit: 7,
                                maxRotation: 0,
                                font: { size: 9 }
                            }
                        },
                        y: {
                            beginAtZero: true,
                            grid: {
                                color: "rgba(169, 211, 234, 0.65)",
                                drawTicks: false
                            },
                            border: { display: false },
                            ticks: {
                                padding: 9,
                                font: { size: 9 },
                                callback: (value) => `${value}`
                            }
                        }
                    }
                }
            });
        }
    }


    // --------------------------------------------------
    // CATEGORY DOUGHNUT CHART
    // --------------------------------------------------

    const categoryCanvas = document.getElementById("categoryChart");
    const categoryLegend = document.getElementById("categoryLegend");

    if (categoryCanvas && typeof Chart !== "undefined") {
        const categories = chartData.categories || [];
        const amounts = chartData.category_amounts || [];
        const total = amounts.reduce(
            (sum, amount) => sum + Number(amount || 0),
            0
        );

        const chartValues = total > 0 ? amounts : [1];

        const chartColors = total > 0
            ? categories.map((_, index) =>
                categoryColors[index % categoryColors.length]
            )
            : ["#d5e9f4"];

        new Chart(categoryCanvas.getContext("2d"), {
            type: "doughnut",
            data: {
                labels: total > 0 ? categories : ["No expenses yet"],
                datasets: [{
                    data: chartValues,
                    backgroundColor: chartColors,
                    borderColor: "#fbfeff",
                    borderWidth: 4,
                    hoverOffset: 7,
                    borderRadius: 4,
                    spacing: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "76%",
                plugins: {
                    tooltip: {
                        enabled: total > 0,
                        callbacks: {
                            label: (context) =>
                                ` ${money(context.parsed)}`
                        }
                    }
                }
            }
        });

        if (categoryLegend) {
            categoryLegend.innerHTML = "";

            categories.forEach((category, index) => {
                const amount = Number(amounts[index] || 0);

                const item = document.createElement("div");
                item.className = "legend-item";

                const dot = document.createElement("span");
                dot.className = "legend-dot";
                dot.style.backgroundColor =
                    categoryColors[index % categoryColors.length];

                const name = document.createElement("span");
                name.className = "legend-name";
                name.textContent = category;

                const value = document.createElement("span");
                value.className = "legend-value";
                value.textContent = amount.toFixed(0);

                item.append(dot, name, value);
                categoryLegend.appendChild(item);
            });
        }
    }


    // --------------------------------------------------
    // PROGRESS BAR ANIMATIONS
    // --------------------------------------------------

    const progressBars = document.querySelectorAll("[data-width]");

    const animateProgressBars = () => {
        progressBars.forEach((bar) => {
            const rawValue = Number(bar.dataset.width || 0);
            const value = Math.max(0, Math.min(rawValue, 100));

            requestAnimationFrame(() => {
                bar.style.width = `${value}%`;
            });
        });
    };

    if ("IntersectionObserver" in window) {
        const progressObserver = new IntersectionObserver(
            (entries, observer) => {
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        const bar = entry.target;
                        const rawValue = Number(bar.dataset.width || 0);
                        const value = Math.max(0, Math.min(rawValue, 100));

                        requestAnimationFrame(() => {
                            bar.style.width = `${value}%`;
                        });

                        observer.unobserve(bar);
                    }
                });
            },
            { threshold: 0.15 }
        );

        progressBars.forEach((bar) => {
            progressObserver.observe(bar);
        });
    } else {
        animateProgressBars();
    }


    // --------------------------------------------------
    // EDIT EXPENSE MODAL
    // --------------------------------------------------

    const modal = document.getElementById("editModal");
    const editForm = document.getElementById("editForm");
    const editAmount = document.getElementById("editAmount");
    const editCategory = document.getElementById("editCategory");
    const editDescription = document.getElementById("editDescription");
    const editDate = document.getElementById("editDate");
    const closeModalButton = document.getElementById("closeEditModal");

    let previouslyFocusedElement = null;

    const openEditModal = (button) => {
        if (!modal || !editForm) return;

        const expenseId = button.dataset.editId;

        if (!expenseId) return;

        previouslyFocusedElement = document.activeElement;

        editForm.action = `/edit/${encodeURIComponent(expenseId)}`;

        editAmount.value = button.dataset.amount || "";
        editCategory.value = button.dataset.category || "";
        editDescription.value = button.dataset.description || "";
        editDate.value = button.dataset.date || "";

        modal.classList.add("show");
        modal.setAttribute("aria-hidden", "false");
        document.body.classList.add("modal-open");

        window.setTimeout(() => {
            editAmount?.focus();
        }, 100);
    };

    const closeEditModal = () => {
        if (!modal) return;

        modal.classList.remove("show");
        modal.setAttribute("aria-hidden", "true");
        document.body.classList.remove("modal-open");

        if (previouslyFocusedElement) {
            previouslyFocusedElement.focus();
            previouslyFocusedElement = null;
        }
    };

    document.querySelectorAll(".edit-button").forEach((button) => {
        button.addEventListener("click", () => openEditModal(button));
    });

    closeModalButton?.addEventListener("click", closeEditModal);

    modal?.querySelectorAll("[data-close-modal]").forEach((element) => {
        element.addEventListener("click", closeEditModal);
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && modal?.classList.contains("show")) {
            closeEditModal();
        }
    });


    // --------------------------------------------------
    // DELETE CONFIRMATION
    // --------------------------------------------------

    document.querySelectorAll(".delete-form").forEach((form) => {
        form.addEventListener("submit", (event) => {
            const confirmed = window.confirm(
                "Delete this expense? This action cannot be undone."
            );

            if (!confirmed) {
                event.preventDefault();
            }
        });
    });


    // --------------------------------------------------
    // FLASH MESSAGES
    // --------------------------------------------------

    document.querySelectorAll(".flash-message").forEach((message) => {
        const closeButton = message.querySelector(".flash-close");

        const dismiss = () => {
            message.style.transition = "opacity .25s ease, transform .25s ease";
            message.style.opacity = "0";
            message.style.transform = "translateY(-6px)";

            window.setTimeout(() => message.remove(), 260);
        };

        closeButton?.addEventListener("click", dismiss);

        window.setTimeout(dismiss, 5000);
    });


    // --------------------------------------------------
    // NAVIGATION ACTIVE STATE
    // --------------------------------------------------

    const navLinks = [...document.querySelectorAll(".nav-link")];

    const setActiveLink = (hash) => {
        navLinks.forEach((link) => {
            const isActive = link.getAttribute("href") === hash;
            link.classList.toggle("active", isActive);
        });
    };

    navLinks.forEach((link) => {
        link.addEventListener("click", () => {
            setActiveLink(link.getAttribute("href"));
        });
    });

    const sections = [
        ...document.querySelectorAll(
            "#dashboard, #transactions, #budgets, #insights, #settings"
        )
    ];

    if ("IntersectionObserver" in window && sections.length) {
        const sectionObserver = new IntersectionObserver(
            (entries) => {
                const visible = entries
                    .filter((entry) => entry.isIntersecting)
                    .sort((a, b) => b.intersectionRatio - a.intersectionRatio);

                if (visible.length) {
                    setActiveLink(`#${visible[0].target.id}`);
                }
            },
            {
                rootMargin: "-15% 0px -65% 0px",
                threshold: [0, 0.15, 0.35, 0.6]
            }
        );

        sections.forEach((section) => {
            sectionObserver.observe(section);
        });
    }


    // --------------------------------------------------
    // INITIAL STATE
    // --------------------------------------------------

    const currentHash = window.location.hash;

    if (currentHash) {
        const matchingLink = navLinks.find(
            (link) => link.getAttribute("href") === currentHash
        );

        if (matchingLink) {
            setActiveLink(currentHash);
        }
    }

    console.info("Tounou is ready.");
});

// --------------------------------------------------
// TOUNOU MASCOT (images live in the same folder as this file)
// --------------------------------------------------
(() => {
    "use strict";
    const base = document.currentScript ? document.currentScript.src : window.location.href;
    const src = (file) => new URL(file, base).href;
    const poses = { wave: src("11.png"), happy: src("22.png"), sleep: src("333.png") };

    const makeImage = (pose) => {
        const img = document.createElement("img");
        img.className = `tounou-img tounou-${pose}`;
        img.src = poses[pose];
        img.alt = "";
        return img;
    };

    // Swap only once the file has loaded, so a wrong path leaves the old design
    const place = (selector, pose) => {
        document.querySelectorAll(selector).forEach((target) => {
            const img = makeImage(pose);
            img.addEventListener("load", () => target.replaceChildren(img));
        });
    };

    const setUpSidebar = () => {
        const scene = document.querySelector(".mascot-scene");
        if (!scene) return;

        const button = document.createElement("button");
        button.type = "button";
        button.className = "tounou-button";
        button.setAttribute("aria-label", "Say hi to Tounou");

        const img = makeImage("wave");
        button.append(img);
        img.addEventListener("load", () => scene.replaceChildren(button), { once: true });

        let pose = "wave";
        let idleTimer;
        let happyTimer;

        const show = (next) => {
            pose = next;
            img.src = poses[next];
            img.className = `tounou-img tounou-${next}`;
        };

        const restartIdle = () => {
            window.clearTimeout(idleTimer);
            idleTimer = window.setTimeout(() => show("sleep"), 40000);
        };

        const onActivity = () => {
            if (pose === "sleep") show("wave");
            restartIdle();
        };

        button.addEventListener("click", () => {
            window.clearTimeout(happyTimer);
            show("happy");
            happyTimer = window.setTimeout(() => show("wave"), 2200);
        });

        ["pointermove", "pointerdown", "keydown", "scroll"].forEach((type) => {
            document.addEventListener(type, onActivity, { passive: true });
        });
        restartIdle();

        if (document.querySelector(".flash-message.success")) {
            show("happy");
            happyTimer = window.setTimeout(() => show("wave"), 3000);
        }
    };

    const setUpPopup = () => {
        const popup = document.getElementById("add-expense");
        if (!popup) return;
        const toggle = (open) => {
            popup.classList.toggle("open", open);
            document.body.classList.toggle("modal-open", open);
            if (open) popup.querySelector("#amount")?.focus();
        };
        document.querySelectorAll('a[href="#add-expense"]').forEach((link) => {
            link.addEventListener("click", (event) => {
                event.preventDefault();
                toggle(true);
            });
        });
        popup.querySelector(".popup-close")?.addEventListener("click", () => toggle(false));
        popup.addEventListener("click", (event) => {
            if (event.target === popup) toggle(false);
        });
        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape") toggle(false);
        });
    };

    const start = () => {
        setUpSidebar();
        setUpPopup();
        place(".side-note-illustration", "happy");
        place(".empty-state-art, .chart-empty span", "sleep");
        place(".flash-message.success .flash-symbol", "happy");
    };

    Object.values(poses).forEach((url) => { new Image().src = url; });

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start);
    } else {
        start();
    }
})();

// Use the visitor's own date in the add-expense form
document.addEventListener("DOMContentLoaded", () => {
    const input = document.getElementById("date");
    if (!input) return;
    const now = new Date();
    const local = new Date(now - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    input.max = local;
    input.value = local;
});
