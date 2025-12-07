# app.py
import os
import re
import uuid
from pathlib import Path
from datetime import datetime

import pdfplumber
import pandas as pd
from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, send_from_directory
)
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET", "dev-secret")

OUTPUT_DIR = Path("outputs")
OUTPUT_DIR.mkdir(exist_ok=True, parents=True)


# ---------------------------
# Parsing helpers
# ---------------------------
date_pattern = re.compile(r"^\s*(\d{1,2}\s+[A-Za-z]{3}\s+'?\d{2})")  # e.g. 01 Dec '25 or 1 Dec 25

def parse_amount_token(tok: str) -> float:
    """Convert tokens like '₹1,234.56' or '-₹1,234' or '1,234' to float (positive number if credit)."""
    if tok is None:
        return 0.0
    s = str(tok)
    s = s.replace("₹", "").replace(",", "").strip()
    # handle parentheses or minus
    s = s.replace("(", "-").replace(")", "")
    try:
        return float(s)
    except Exception:
        # final fallback: extract digits with regex
        m = re.search(r"-?[\d,]+(?:\.\d+)?", s)
        return float(m.group(0).replace(",", "")) if m else 0.0


def parse_pdf_lines_to_records(pdf_path: str):
    """Return list of records: dict(date, description, amount, balance)"""
    records = []
    with pdfplumber.open(pdf_path) as pdf:
        lines = []
        for page in pdf.pages:
            text = page.extract_text() or ""
            # split into lines and add
            page_lines = text.splitlines()
            lines.extend(page_lines)

    # Heuristic parsing:
    # Look for lines that start with a date; then try to extract amount & balance from end of line.
    # If no amounts found on same line, try to pick from next tokens.
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue

        # If line begins with a date
        m = date_pattern.match(line)
        if m:
            date_str = m.group(1).strip()
            # Try parse date to normalized ISO-like date
            parsed_date = None
            for fmt in ("%d %b '%y", "%d %b %y", "%d %b %Y", "%d %b '%Y"):
                try:
                    parsed_date = datetime.strptime(date_str, fmt).date()
                    break
                except Exception:
                    pass
            if parsed_date is None:
                # fallback: keep raw
                parsed_date = date_str

            rest = line[m.end():].strip()

            # Try to find all rupee-like numbers in rest (last two are amount and balance)
            rupee_numbers = re.findall(r"₹\s*[-\d,]+(?:\.\d+)?|[-\d,]+\.\d+|[-\d,]+", rest)
            # Clean tokens: keep ones that look like amounts (digits or ₹)
            rupee_numbers = [t for t in rupee_numbers if re.search(r"\d", t)]

            amount = None
            balance = None
            description = rest

            if len(rupee_numbers) >= 2:
                # Assume last is balance, second-last is amount
                balance = parse_amount_token(rupee_numbers[-1])
                amount = parse_amount_token(rupee_numbers[-2])
                # remove the trailing amount+balance parts from description for clarity
                # find the index of the second-last rupee token in rest and slice before it
                try:
                    # build a regex to find the last two numeric tokens in the string and cut before the second-last
                    pattern = re.compile(r"(.*?)([-\d,₹\.\s]+\b" + re.escape(rupee_numbers[-2]) + r")", re.DOTALL)
                    desc_match = pattern.match(rest)
                    if desc_match:
                        description = desc_match.group(1).strip()
                    else:
                        # fall back: remove last 40 characters (best-effort)
                        description = rest[:-40].strip()
                except Exception:
                    description = rest

            elif len(rupee_numbers) == 1:
                # Only one numeric token: treat as amount and leave balance None
                amount = parse_amount_token(rupee_numbers[-1])
                balance = None
                # remove amount token from description
                description = re.sub(re.escape(rupee_numbers[-1]), "", rest).strip()
            else:
                # No numeric tokens found on same line, maybe on next line(s).
                # Try next up to 2 lines to find numeric tokens.
                lookahead = ""
                j = 1
                found = []
                while i + j < len(lines) and j <= 2:
                    lookahead += " " + lines[i + j].strip()
                    found = re.findall(r"₹\s*[-\d,]+(?:\.\d+)?|[-\d,]+\.\d+|[-\d,]+", lookahead)
                    found = [t for t in found if re.search(r"\d", t)]
                    if found:
                        break
                    j += 1
                if found:
                    if len(found) >= 2:
                        amount = parse_amount_token(found[-2])
                        balance = parse_amount_token(found[-1])
                    else:
                        amount = parse_amount_token(found[-1])
                        balance = None
                    description = rest

            # Determine sign: credit vs debit
            desc_lower = (rest + " " + description).lower()
            is_credit = False
            is_debit = False
            if "credit" in desc_lower or "cr." in desc_lower or "upi credit" in desc_lower or "credited" in desc_lower:
                is_credit = True
            if "debit" in desc_lower or "dr." in desc_lower or "withdrawal" in desc_lower or "-" in str(amount):
                is_debit = True

            # If amount is negative numeric already, keep sign
            if amount is not None:
                # If amount parsed negative, keep it; otherwise infer from credit/debit
                if amount > 0 and is_debit:
                    amount = -abs(amount)
                if amount < 0 and is_credit:
                    amount = abs(amount)

            # Append record
            records.append({
                "Date": str(parsed_date),
                "Description": description.strip() or rest,
                "Amount": amount if amount is not None else 0.0,
                "Balance": balance
            })

        i += 1

    # If parsing returned nothing, try fallback: parse any line with ₹ present
    if not records:
        for line in lines:
            if "₹" in line or re.search(r"\d[\d,]*\.\d{2}", line):
                # naive split tokens
                toks = line.split()
                nums = [t for t in toks if re.search(r"\d", t)]
                records.append({
                    "Date": "",
                    "Description": line,
                    "Amount": parse_amount_token(nums[-2]) if len(nums) >= 2 else 0.0,
                    "Balance": parse_amount_token(nums[-1]) if nums else None
                })

    return records


# ---------------------------
# Categorizer (rich rule-based)
# ---------------------------
def categorize_description(desc: str) -> str:
    d = str(desc).lower()
    # Food & Dining
    if any(x in d for x in ["swiggy", "zomato", "ubereats", "dominos", "pizza hut", "kfc", "restaurant", "cafe"]):
        return "Food & Dining"
    # Groceries
    if any(x in d for x in ["bigbasket", "dmart", "blinkit", "grocery", "supermarket", "grocer"]):
        return "Groceries"
    # Travel / Rides
    if any(x in d for x in ["uber", "ola", "rapido", "redbus", "irctc", "metro", "bus", "flight", "indigo", "vistara"]):
        return "Travel"
    # Fuel
    if any(x in d for x in ["petrol", "diesel", "fuel", "hpcl", "bpcl", "iocl"]):
        return "Fuel"
    # Shopping / E-commerce
    if any(x in d for x in ["amazon", "flipkart", "myntra", "ajio", "snapdeal", "reliance", "shop"]):
        return "Shopping"
    # Utilities
    if any(x in d for x in ["electricity", "power", "tneb", "biller", "water bill", "municipal", "bill payment"]):
        return "Utilities"
    # Internet / Mobile / Recharge
    if any(x in d for x in ["jio", "airtel", "vi recharge", "recharge", "broadband", "wifi", "data pack"]):
        return "Internet / Mobile"
    # Subscriptions / Streaming
    if any(x in d for x in ["netflix", "prime", "spotify", "youtube", "hotstar", "zee5", "disney+"]):
        return "Subscriptions"
    # EMI / Loan
    if any(x in d for x in ["emi", "loan", "equated", "repayment", "repay"]):
        return "EMI / Loan"
    # Salary / Income
    if any(x in d for x in ["salary", "credited", "income", "salary credit", "payroll"]):
        return "Income"
    # ATM / Cash
    if any(x in d for x in ["atm", "cash withdrawal", "withdrawn", "withdrawal"]):
        return "ATM / Cash"
    # Transfers / UPI / NEFT
    if any(x in d for x in ["upi", "gpay", "phonepe", "paytm", "neft", "imps", "rtgs", "transfer"]):
        return "Transfer / UPI"
    # Healthcare
    if any(x in d for x in ["hospital", "clinic", "pharmacy", "med", "health"]):
        return "Healthcare"
    # Insurance
    if any(x in d for x in ["insurance", "premium", "lic", "policy"]):
        return "Insurance"
    # Education
    if any(x in d for x in ["school", "college", "exam fee", "coaching", "course"]):
        return "Education"
    # Entertainment / Movies
    if any(x in d for x in ["bookmyshow", "movie", "cinema", "pvr", "ticket"]):
        return "Entertainment"
    # Rent / Housing
    if any(x in d for x in ["rent", "landlord", "house rent"]):
        return "Rent"
    # Finance / Card payments
    if any(x in d for x in ["card", "sbi cards", "hdfc card", "credit card", "card payment", "billdesk"]):
        return "Card Payment"
    # Default
    return "Other"


# ---------------------------
# Routes
# ---------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        flash("No file uploaded. Use the PDF upload field.")
        return redirect(url_for("index"))

    file = request.files["file"]
    if file.filename == "":
        flash("No file selected.")
        return redirect(url_for("index"))

    if not file.filename.lower().endswith(".pdf"):
        flash("Please upload a PDF file (bank statement). CSV uploads are disabled.")
        return redirect(url_for("index"))

    # Save temp PDF
    tmp_id = uuid.uuid4().hex
    tmp_pdf_path = OUTPUT_DIR / f"{tmp_id}.pdf"
    file.save(tmp_pdf_path)

    try:
        # Parse PDF lines to transaction records
        records = parse_pdf_lines_to_records(str(tmp_pdf_path))

        # Build DataFrame
        df = pd.DataFrame(records)

        # Clean & normalize columns
        if "Date" in df.columns:
            # try to normalize date strings where possible
            def normalize_date(v):
                try:
                    if isinstance(v, str) and v.strip():
                        # try common formats
                        for fmt in ("%Y-%m-%d", "%d %b %Y", "%d %b %y", "%d %b '%y"):
                            try:
                                return datetime.strptime(v, fmt).date().isoformat()
                            except:
                                pass
                        return v
                    return v
                except:
                    return v
            df["Date"] = df["Date"].apply(normalize_date)

        # Fill missing numeric amounts with 0
        df["Amount"] = df["Amount"].fillna(0.0).astype(float)

        # Category
        df["Category"] = df["Description"].apply(categorize_description)

        # Save CSV for download
        out_id = uuid.uuid4().hex
        out_path = OUTPUT_DIR / f"{out_id}.csv"
        df.to_csv(out_path, index=False)

        rows = df.to_dict(orient="records")
        columns = list(df.columns)
        return render_template("results.html", rows=rows, columns=columns, download_id=out_id)

    except Exception as e:
        app.logger.exception("Failed to parse PDF")
        flash(f"Failed to parse PDF: {e}")
        return redirect(url_for("index"))


@app.route("/download/<download_id>")
def download(download_id):
    file_path = OUTPUT_DIR / f"{download_id}.csv"
    if not file_path.exists():
        flash("File not found or expired.")
        return redirect(url_for("index"))
    return send_from_directory(
        directory=str(OUTPUT_DIR),
        path=f"{download_id}.csv",
        as_attachment=True,
        download_name="categorized_transactions.csv"
    )


if __name__ == "__main__":
    app.run(debug=True)
