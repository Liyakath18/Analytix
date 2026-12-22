
from flask import Flask, render_template, request, jsonify
import pandas as pd
import os
import re

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024


# --------------------------------
# COLUMN NAME RECOGNITION
# --------------------------------

COLUMN_ALIASES = {

    "product": [
        "product",
        "productname",
        "item",
        "itemname",
        "productcategory",
        "category",
        "description"
    ],

    "quantity": [
        "quantity",
        "qty",
        "units",
        "unitssold",
        "quantitysold",
        "numberofunits"
    ],

    "price": [
        "price",
        "unitprice",
        "priceperunit",
        "sellingprice",
        "productprice"
    ],

    "revenue": [
        "revenue",
        "sales",
        "totalsales",
        "totalamount",
        "totalrevenue",
        "salesamount"
    ]

}


def normalize_column(name):
    """
    Remove spaces and special characters
    to make column matching easier.
    """

    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def find_column(dataframe, column_type):

    normalized_columns = {
        normalize_column(column): column
        for column in dataframe.columns
    }

    for alias in COLUMN_ALIASES[column_type]:

        if alias in normalized_columns:
            return normalized_columns[alias]

    return None


def convert_to_numeric(series):

    cleaned = (
        series.astype(str)
        .str.replace(r"[^\d.\-]", "", regex=True)
    )

    return pd.to_numeric(cleaned, errors="coerce")


# --------------------------------
# CSV PROCESSING
# --------------------------------

def process_csv(dataframe):

    if dataframe.empty:
        raise ValueError("The uploaded CSV file is empty.")

    # Detect relevant columns
    product_col = find_column(dataframe, "product")
    quantity_col = find_column(dataframe, "quantity")
    price_col = find_column(dataframe, "price")
    revenue_col = find_column(dataframe, "revenue")

    # Validate required information
    if not product_col:
        raise ValueError(
            "Could not identify a Product or Category column."
        )

    if not quantity_col:
        raise ValueError(
            "Could not identify a Quantity or Units Sold column."
        )

    if not price_col and not revenue_col:
        raise ValueError(
            "Could not identify a Price or Revenue column."
        )

    # Prepare working dataframe
    data = pd.DataFrame()

    data["Product"] = (
        dataframe[product_col]
        .astype(str)
        .str.strip()
    )

    data["Quantity"] = convert_to_numeric(
        dataframe[quantity_col]
    )

    # Use existing revenue if available
    if revenue_col:

        data["Revenue"] = convert_to_numeric(
            dataframe[revenue_col]
        )

    else:

        price = convert_to_numeric(
            dataframe[price_col]
        )

        data["Revenue"] = (
            data["Quantity"] * price
        )

    # Remove invalid rows
    data = data.replace(
        [float("inf"), float("-inf")],
        float("nan")
    )

    data = data.dropna(
        subset=["Product", "Quantity", "Revenue"]
    )

    data = data[
        (data["Product"] != "") &
        (data["Product"].str.lower() != "nan") &
        (data["Quantity"] > 0) &
        (data["Revenue"] >= 0)
    ]

    if data.empty:
        raise ValueError(
            "No valid sales records were found. "
            "Please check the product, quantity and price data."
        )

    # Calculate average product price
    total_revenue = data["Revenue"].sum()
    total_units = data["Quantity"].sum()

    average_price = (
        total_revenue / total_units
        if total_units > 0 else 0
    )

    # Product-level performance
    product_performance = (
        data.groupby("Product", as_index=False)
        .agg({
            "Revenue": "sum",
            "Quantity": "sum"
        })
        .sort_values(
            by="Revenue",
            ascending=False
        )
    )

    # Best performing product
    best_product = product_performance.iloc[0]["Product"]

    # Lowest performing product
    lowest_product = product_performance.iloc[-1]["Product"]

    # Analytics summary
    analytics = {

        "total_revenue": round(float(total_revenue), 2),

        "total_units_sold": int(total_units),

        "average_product_price": round(
            float(average_price), 2
        ),

        "best_performing_product": {
            "product": str(best_product)
        },

        "lowest_performing_product": {
            "product": str(lowest_product)
        }

    }

    # Chart data
    product_performance["Revenue"] = (
        product_performance["Revenue"].round(2)
    )

    product_performance["Quantity"] = (
        product_performance["Quantity"].astype(int)
    )

    products = product_performance.to_dict(
        orient="records"
    )

    return analytics, products


# --------------------------------
# HOME PAGE
# --------------------------------

@app.route("/")
def home():

    return render_template("index.html")


# --------------------------------
# HEALTH CHECK
# --------------------------------

@app.route("/health")
def health():

    return jsonify({
        "status": "healthy",
        "application": "Analytix"
    })


# --------------------------------
# CSV UPLOAD API
# --------------------------------

@app.route("/upload", methods=["POST"])
def upload():

    try:

        if "file" not in request.files:
            return jsonify({
                "error": "No file was uploaded."
            }), 400

        file = request.files["file"]

        if file.filename == "":
            return jsonify({
                "error": "Please select a CSV file."
            }), 400

        if not file.filename.lower().endswith(".csv"):
            return jsonify({
                "error": "Only CSV files are supported."
            }), 400

        # Read CSV with encoding fallbacks
        try:

            dataframe = pd.read_csv(
                file,
                sep=None,
                engine="python",
                encoding="utf-8-sig"
            )

        except UnicodeDecodeError:

            file.stream.seek(0)

            dataframe = pd.read_csv(
                file,
                sep=None,
                engine="python",
                encoding="latin-1"
            )

        if dataframe.empty:
            return jsonify({
                "error": "The uploaded CSV contains no data."
            }), 400

        # Process dataset
        analytics, products = process_csv(dataframe)

        return jsonify({

            "message": "Analysis completed successfully.",

            "filename": file.filename,

            "analytics": analytics,

            "product_performance": products,

            "columns": dataframe.columns.tolist(),

            "rows": int(len(dataframe))

        })

    except ValueError as error:

        return jsonify({
            "error": str(error)
        }), 400

    except Exception:

        app.logger.exception("CSV processing failed")

        return jsonify({
            "error": "Unable to process this CSV file. "
                     "Please check its format and contents."
        }), 500


# --------------------------------
# FILE SIZE ERROR HANDLING
# --------------------------------

@app.errorhandler(413)
def file_too_large(error):

    return jsonify({
        "error": "File is too large. Maximum allowed size is 16 MB."
    }), 413


# --------------------------------
# RUN APPLICATION
# --------------------------------

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
