
from flask import Flask, request, jsonify
import pandas as pd
import re

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

COLUMN_ALIASES = {
    "product": [
        "product", "productname", "item", "itemname",
        "productcategory", "category", "description"
    ],
    "quantity": [
        "quantity", "qty", "units", "unitssold",
        "quantitysold", "numberofunits"
    ],
    "price": [
        "price", "unitprice", "priceperunit",
        "sellingprice", "productprice"
    ],
    "revenue": [
        "revenue", "sales", "totalsales",
        "totalamount", "totalrevenue", "salesamount"
    ]
}


def normalize_column(name):
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def find_column(dataframe, column_type):
    normalized_columns = {
        normalize_column(column): column
        for column in dataframe.columns
    }

    for alias in COLUMN_ALIASES[column_type]:
        normalized_alias = normalize_column(alias)

        if normalized_alias in normalized_columns:
            return normalized_columns[normalized_alias]

    return None


def convert_to_numeric(series):
    return pd.to_numeric(
        series.astype(str).str.replace(",", "", regex=False),
        errors="coerce"
    )


def process_csv(dataframe):
    product_column = find_column(dataframe, "product")
    quantity_column = find_column(dataframe, "quantity")
    price_column = find_column(dataframe, "price")
    revenue_column = find_column(dataframe, "revenue")

    if product_column is None:
        raise ValueError("Could not identify a product column.")

    if quantity_column is None:
        raise ValueError("Could not identify a quantity column.")

    if price_column is None and revenue_column is None:
        raise ValueError("Could not identify a price or revenue column.")

    dataframe[quantity_column] = convert_to_numeric(
        dataframe[quantity_column]
    )

    if price_column is not None:
        dataframe[price_column] = convert_to_numeric(
            dataframe[price_column]
        )

    if revenue_column is not None:
        dataframe[revenue_column] = convert_to_numeric(
            dataframe[revenue_column]
        )

    dataframe = dataframe.dropna(
        subset=[product_column, quantity_column]
    )

    if dataframe.empty:
        raise ValueError("The CSV contains no valid data.")

    if revenue_column is not None:
        dataframe["Calculated_Revenue"] = dataframe[revenue_column]
    else:
        dataframe["Calculated_Revenue"] = (
            dataframe[quantity_column] * dataframe[price_column]
        )

    dataframe = dataframe.dropna(subset=["Calculated_Revenue"])

    if dataframe.empty:
        raise ValueError("The CSV contains no valid revenue data.")

    product_performance = (
        dataframe.groupby(product_column)
        .agg(
            total_quantity=(quantity_column, "sum"),
            total_revenue=("Calculated_Revenue", "sum")
        )
        .reset_index()
    )

    total_revenue = float(dataframe["Calculated_Revenue"].sum())
    total_units = float(dataframe[quantity_column].sum())

    average_product_price = (
        total_revenue / total_units if total_units else 0
    )

    best_product = product_performance.loc[
        product_performance["total_revenue"].idxmax()
    ]

    lowest_product = product_performance.loc[
        product_performance["total_revenue"].idxmin()
    ]

    analytics = {
        "total_revenue": total_revenue,
        "total_units_sold": total_units,
        "average_product_price": average_product_price,
        "best_performing_product": {
            "product": str(best_product[product_column]),
            "revenue": float(best_product["total_revenue"])
        },
        "lowest_performing_product": {
            "product": str(lowest_product[product_column]),
            "revenue": float(lowest_product["total_revenue"])
        }
    }

    product_performance = product_performance.rename(
        columns={
            product_column: "product",
            "total_quantity": "quantity",
            "total_revenue": "revenue"
        }
    )

    return analytics, product_performance.to_dict(orient="records")


@app.route("/api/health")
def health():
    return jsonify({
        "status": "healthy",
        "application": "Analytix"
    })


@app.route("/api/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file was uploaded."}), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({"error": "No file selected."}), 400

    if not file.filename.lower().endswith(".csv"):
        return jsonify({"error": "Please upload a CSV file."}), 400

    try:
        try:
            dataframe = pd.read_csv(file, encoding="utf-8-sig")
        except UnicodeDecodeError:
            file.seek(0)
            dataframe = pd.read_csv(file, encoding="latin-1")

        analytics, product_performance = process_csv(dataframe)

        return jsonify({
            "message": "File processed successfully.",
            "filename": file.filename,
            "analytics": analytics,
            "product_performance": product_performance,
            "columns": list(dataframe.columns),
            "rows": len(dataframe)
        })

    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    except Exception:
        return jsonify({"error": "An error occurred while processing the CSV file."}), 500


@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "error": "File is too large. Maximum allowed size is 16 MB."
    }), 413


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
