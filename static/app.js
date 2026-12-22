
let revenueChart = null;
let quantityChart = null;
let categoryChart = null;
let averagePriceChart = null;

const uploadBtn = document.getElementById("uploadBtn");
const csvFile = document.getElementById("csvFile");
const uploadStatus = document.getElementById("uploadStatus");

uploadBtn.addEventListener("click", async () => {

    const file = csvFile.files[0];

    if (!file) {
        uploadStatus.textContent = "Please select a CSV file.";
        uploadStatus.style.color = "red";
        return;
    }

    if (!file.name.toLowerCase().endsWith(".csv")) {
        uploadStatus.textContent = "Please select a valid CSV file.";
        uploadStatus.style.color = "red";
        return;
    }

    const formData = new FormData();
    formData.append("file", file);

    uploadBtn.disabled = true;
    uploadBtn.textContent = "Analyzing...";

    uploadStatus.textContent = "Processing sales data...";
    uploadStatus.style.color = "#2563eb";

    try {

        const response = await fetch("/upload", {
            method: "POST",
            body: formData
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Unable to process CSV."
            );
        }

        const analytics = result.analytics;
        const products = result.product_performance;

        // Update KPI Cards
        document.getElementById("totalRevenue").textContent =
            "₹" + Number(analytics.total_revenue).toLocaleString("en-IN");

        document.getElementById("totalOrders").textContent =
            Number(analytics.total_units_sold).toLocaleString("en-IN");

        document.getElementById("averagePrice").textContent =
            "₹" + Number(analytics.average_product_price).toLocaleString("en-IN");

        document.getElementById("bestProduct").textContent =
            analytics.best_performing_product.product;

        // Generate all four charts
        updateCharts(products);

        uploadStatus.textContent =
            "Analysis completed successfully!";

        uploadStatus.style.color = "green";

        // Automatically scroll to the charts
        document.getElementById("analyticsDashboard").scrollIntoView({
            behavior: "smooth",
            block: "start"
        });

    } catch (error) {

        uploadStatus.textContent = error.message;
        uploadStatus.style.color = "red";

    } finally {

        uploadBtn.disabled = false;
        uploadBtn.textContent = "Upload & Analyze";

    }

});


function updateCharts(products) {

    // Destroy previous charts before creating new ones
    if (revenueChart) revenueChart.destroy();
    if (quantityChart) quantityChart.destroy();
    if (categoryChart) categoryChart.destroy();
    if (averagePriceChart) averagePriceChart.destroy();

    const labels = products.map(item => item.Product);
    const revenue = products.map(item => Number(item.Revenue));
    const quantity = products.map(item => Number(item.Quantity));

    // Calculate average selling price per product
    const averagePrices = products.map((item, index) => {

        return quantity[index] > 0
            ? revenue[index] / quantity[index]
            : 0;

    });


    // 1. Revenue by Product
    revenueChart = new Chart(
        document.getElementById("revenueChart"),
        {
            type: "bar",

            data: {
                labels: labels,

                datasets: [{
                    label: "Revenue",
                    data: revenue,
                    backgroundColor: "#3b82f6",
                    borderRadius: 6
                }]
            },

            options: {
                responsive: true,
                maintainAspectRatio: false
            }
        }
    );


    // 2. Quantity by Product
    quantityChart = new Chart(
        document.getElementById("quantityChart"),
        {
            type: "bar",

            data: {
                labels: labels,

                datasets: [{
                    label: "Quantity Sold",
                    data: quantity,
                    backgroundColor: "#14b8a6",
                    borderRadius: 6
                }]
            },

            options: {
                responsive: true,
                maintainAspectRatio: false
            }
        }
    );


    // 3. Revenue Distribution by Product
    categoryChart = new Chart(
        document.getElementById("categoryChart"),
        {
            type: "doughnut",

            data: {
                labels: labels,

                datasets: [{
                    label: "Revenue Distribution",
                    data: revenue,

                    backgroundColor: [
                        "#3b82f6",
                        "#14b8a6",
                        "#f59e0b",
                        "#8b5cf6",
                        "#ec4899",
                        "#64748b",
                        "#ef4444",
                        "#06b6d4"
                    ],

                    borderWidth: 2,
                    borderColor: "#ffffff"
                }]
            },

            options: {
                responsive: true,
                maintainAspectRatio: false,

                plugins: {
                    legend: {
                        position: "bottom"
                    },

                    tooltip: {
                        callbacks: {
                            label: function(context) {

                                const value = Number(context.raw);

                                return context.label + ": ₹" +
                                    value.toLocaleString("en-IN");

                            }
                        }
                    }
                }
            }
        }
    );


    // 4. Average Selling Price by Product
    averagePriceChart = new Chart(
        document.getElementById("averagePriceChart"),
        {
            type: "bar",

            data: {
                labels: labels,

                datasets: [{
                    label: "Average Selling Price",
                    data: averagePrices,
                    backgroundColor: "#8b5cf6",
                    borderRadius: 6
                }]
            },

            options: {
                responsive: true,
                maintainAspectRatio: false,

                plugins: {
                    tooltip: {
                        callbacks: {
                            label: function(context) {

                                return "₹" +
                                    Number(context.raw).toLocaleString("en-IN");

                            }
                        }
                    }
                }
            }
        }
    );

}
