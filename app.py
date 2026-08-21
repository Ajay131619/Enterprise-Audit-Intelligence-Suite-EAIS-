from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import pandas as pd
import io
import os
import uuid
import json
from datetime import datetime

app = Flask(__name__)
CORS(app)

UPLOAD_DIR = "uploads"
EXPORT_DIR = "exports"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(EXPORT_DIR, exist_ok=True)

RATE_RULES = [
    {"product": "Gold Ornaments 14K", "minRate": 8740, "maxRate": 10000},
    {"product": "Gold Ornaments 18K", "minRate": 11800, "maxRate": 12000},
    {"product": "Customer Gold Ornaments 18K", "minRate": 11800, "maxRate": 12000},
    {"product": "Customer Gold Ornaments 22K", "minRate": 14500, "maxRate": 15000},
    {"product": "Gold Ornaments 22K", "minRate": 14500, "maxRate": 15000},
    {"product": "Gold Ornaments Jadau", "minRate": 14500, "maxRate": 14999},
]

ALLOWED_UOM = {
    "grams", "gram", "g", "gm",
    "carats", "carat", "ct",
    "pcs", "piece", "pieces",
    "kg", "kilogram", "kgs"
}

LAST_RESULT = None


def clean_column_name(value):
    return str(value).strip().lower().replace("\n", " ").replace("_", " ")


def normalize_columns(df):
    mapping = {}
    for col in df.columns:
        normalized = clean_column_name(col)
        mapping[col] = normalized
    return df.rename(columns=mapping)


def find_column(df, candidates):
    normalized = {clean_column_name(c): c for c in df.columns}
    for candidate in candidates:
        c = clean_column_name(candidate)
        if c in normalized:
            return normalized[c]
    return None


def parse_number(value):
    if pd.isna(value):
        return None
    try:
        s = str(value).replace(",", "").replace("₹", "").strip()
        if not s:
            return None
        return float(s)
    except Exception:
        return None


def load_dataframe(file_storage):
    filename = file_storage.filename.lower()
    raw = file_storage.read()
    if filename.endswith(".csv"):
        return pd.read_csv(io.BytesIO(raw))
    if filename.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(raw))
    raise ValueError("Only CSV, XLSX and XLS files are supported.")


def find_rate_rule(product):
    if not product:
        return None
    p = str(product).strip().lower()
    for rule in RATE_RULES:
        if rule["product"].lower() == p:
            return rule
    return None


def run_audit(df): 
    original_columns = list(df.columns)
    df = normalize_columns(df)

    product_col = find_column(df, ["product", "item", "product name", "item name"])
    uom_col = find_column(df, ["uom", "unit", "unit of measure"])
    rate_col = find_column(df, ["unit rate", "rate", "unitrate", "price"])
    qty_col = find_column(df, ["quantity", "qty"])
    date_col = find_column(df, ["date", "invoice date", "voucher date"])
    voucher_col = find_column(df, ["voucher no", "voucher number", "invoice no", "invoice number"])
    party_col = find_column(df, ["name of the party", "party", "party name", "customer", "customer name"])
    account_col = find_column(df, ["sales account", "account"])
    pan_col = find_column(df, ["pan", "pan number"])

    result = df.copy()

    messages = []
    types = []

    for _, row in result.iterrows():
        row_messages = []
        row_types = []

        product = row.get(product_col) if product_col else None
        uom = row.get(uom_col) if uom_col else None
        rate = parse_number(row.get(rate_col)) if rate_col else None

        if uom is not None and not pd.isna(uom):
            u = str(uom).strip().lower()
            if u not in ALLOWED_UOM:
                row_messages.append("Invalid UOM")
                row_types.append("uom")

        rule = find_rate_rule(product)
        if rule and rate is not None:
            if rate < rule["minRate"] or rate > rule["maxRate"]:
                row_messages.append(
                    f"Rate outside allowed range ({rule['minRate']:,.0f} - {rule['maxRate']:,.0f})"
                )
                row_types.append("range")

        if not row_messages:
            row_messages.append("")
            row_types.append("")

        messages.append("; ".join(row_messages))
        types.append(",".join(row_types))

    result["Message"] = messages
    result["Audit Type"] = types

    error_mask = result["Message"].astype(str).str.strip().ne("")
    error_rows = int(error_mask.sum())
    range_deviations = int(result["Audit Type"].astype(str).str.contains("range").sum())
    invalid_uom = int(result["Audit Type"].astype(str).str.contains("uom").sum())

    product_average_rates = 0
    if product_col and qty_col and rate_col:
        temp = pd.DataFrame({
            "product": result[product_col].astype(str),
            "qty": pd.to_numeric(result[qty_col].map(parse_number), errors="coerce"),
            "rate": pd.to_numeric(result[rate_col].map(parse_number), errors="coerce")
        })
        product_average_rates = int(temp.dropna(subset=["product", "qty", "rate"])["product"].nunique())

    total_rows = len(result)
    compliance = round(((total_rows - error_rows) / total_rows) * 100, 1) if total_rows else 100.0

    records = []
    for idx, row in result.iterrows():
        records.append({
            "sno": idx + 1,
            "date": str(row.get(date_col, "")) if date_col else "",
            "voucher": str(row.get(voucher_col, "")) if voucher_col else "",
            "party": str(row.get(party_col, "")) if party_col else "",
            "account": str(row.get(account_col, "")) if account_col else "",
            "product": str(row.get(product_col, "")) if product_col else "",
            "uom": str(row.get(uom_col, "")) if uom_col else "",
            "qty": row.get(qty_col, "") if qty_col else "",
            "rate": row.get(rate_col, "") if rate_col else "",
            "pan": str(row.get(pan_col, "")) if pan_col else "",
            "message": row.get("Message", ""),
            "type": row.get("Audit Type", "")
        })

    return {
        "totalRows": total_rows,
        "errorRows": error_rows,
        "salesLedgerMismatch": 0,
        "rangeDeviations": range_deviations,
        "invalidUom": invalid_uom,
        "compliance": compliance,
        "productAverageRates": product_average_rates,
        "records": records,
        "dataframe": result,
        "originalColumns": original_columns
    }


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "service": "Enterprise Audit API"})


@app.get("/api/rates")
def get_rates():
    return jsonify(RATE_RULES)


@app.put("/api/rates")
def update_rates():
    global RATE_RULES
    data = request.get_json(silent=True)
    if not isinstance(data, list):
        return jsonify({"error": "Expected a JSON array of rate rules."}), 400
    RATE_RULES = data
    return jsonify({"message": "Rates saved successfully.", "rates": RATE_RULES})


@app.post("/api/audit/validate")
def validate_audit():
    global LAST_RESULT

    if "file" not in request.files:
        return jsonify({"error": "No file uploaded. Use form field 'file'."}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "No filename supplied."}), 400

    try:
        df = load_dataframe(file)
        audit = run_audit(df)

        audit_id = f"AUD-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"

        result_json = {
            "auditId": audit_id,
            "status": "completed",
            "filename": file.filename,
            "createdAt": datetime.now().isoformat(),
            "summary": {
                "totalRows": audit["totalRows"],
                "errorRows": audit["errorRows"],
                "salesLedgerMismatch": audit["salesLedgerMismatch"],
                "rangeDeviations": audit["rangeDeviations"],
                "invalidUom": audit["invalidUom"],
                "compliance": audit["compliance"],
                "productAverageRates": audit["productAverageRates"]
            },
            "records": audit["records"],
            "originalColumns": audit["originalColumns"]
        }

        LAST_RESULT = {
            **result_json,
            "dataframe": audit["dataframe"]
        }

        return jsonify({k: v for k, v in LAST_RESULT.items() if k != "dataframe"})

    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@app.get("/api/audit/latest")
def latest_audit():
    if not LAST_RESULT:
        return jsonify({"error": "No audit results available."}), 404
    return jsonify({k: v for k, v in LAST_RESULT.items() if k != "dataframe"})


@app.get("/api/audit/export/csv")
def export_csv():
    if not LAST_RESULT:
        return jsonify({"error": "Run an audit first."}), 404

    path = os.path.join(EXPORT_DIR, "audit_exception_report.csv")
    LAST_RESULT["dataframe"].to_csv(path, index=False)
    return send_file(path, as_attachment=True, download_name="audit_exception_report.csv")


@app.get("/api/audit/export/excel")
def export_excel():
    if not LAST_RESULT:
        return jsonify({"error": "Run an audit first."}), 404

    path = os.path.join(EXPORT_DIR, "audit_exception_report.xlsx")
    LAST_RESULT["dataframe"].to_excel(path, index=False)
    return send_file(path, as_attachment=True, download_name="audit_exception_report.xlsx")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
