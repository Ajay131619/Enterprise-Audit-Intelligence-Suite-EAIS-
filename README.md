# Enterprise Audit Suite

A real HTML/CSS/JavaScript frontend connected to a Python Flask audit backend.

## What it does

- Upload CSV/XLSX/XLS files
- Detect product rate deviations
- Detect invalid UOM values
- Calculate total rows, error rows, range deviations, invalid UOM and compliance
- Display exception rows in the browser
- Export the processed audit to CSV or Excel
- Configure Gold/Silver rate rules through an API

## Run

### 1. Create a virtual environment

Windows:

```bash
python -m venv venv
venv\Scripts\activate
```

macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Start backend

```bash
python app.py
```

Backend:

http://localhost:5000

### 4. Open frontend

Open:

```text
frontend/index.html
```

For the cleanest local development experience, use VS Code Live Server for the frontend.

## API

### Health

GET `/api/health`

### Upload and validate

POST `/api/audit/validate`

Form field:

```text
file=<your Excel or CSV file>
```

### Latest result

GET `/api/audit/latest`

### Rates

GET `/api/rates`

PUT `/api/rates`

### Export

GET `/api/audit/export/csv`

GET `/api/audit/export/excel`

## Expected input columns

The backend attempts to recognize common names automatically, including:

- Product / Item
- UOM / Unit
- Quantity / Qty
- Unit Rate / Rate
- Date
- Voucher No / Invoice No
- Party / Customer
- Sales Account
- PAN

The exact column names in your Excel file can be different because the backend normalizes common variants.

## Important

The rate rules in `app.py` are the demo rules taken from the prototype. Change them to the actual business rules before production use.
