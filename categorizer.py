# import pandas as pd

# def categorize_dataframe(df):
#     def cat(desc):
#         d = str(desc).lower()

#         # ----- FOOD & DINING -----
#         if any(x in d for x in ["swiggy", "zomato", "dominos", "kfc", "restaurant", "food", "eatery", "ubereats"]):
#             return "Food & Dining"

#         # ----- TRAVEL -----
#         if any(x in d for x in ["uber", "ola", "rapido", "redbus", "irctc", "flight", "indigo", "airasia", "vistara"]):
#             return "Travel"

#         # ----- FUEL -----
#         if any(x in d for x in ["petrol", "diesel", "fuel", "hpcl", "bpcl", "iocl"]):
#             return "Fuel"

#         # ----- SHOPPING -----
#         if any(x in d for x in ["amazon", "flipkart", "myntra", "ajio", "shoppers", "reliance trends"]):
#             return "Shopping"

#         # ----- GROCERY -----
#         if any(x in d for x in ["grocery", "bigbasket", "blinkit", "dmart", "mart", "milk", "vegetables"]):
#             return "Groceries"

#         # ----- ELECTRICITY BILL -----
#         if any(x in d for x in ["tneb", "bills", "electricity", "biller", "power", "tata power"]):
#             return "Electricity Bill"

#         # ----- WATER BILL -----
#         if any(x in d for x in ["water bill", "municipal water", "hmwssb"]):
#             return "Water Bill"

#         # ----- INTERNET / RECHARGE -----
#         if any(x in d for x in ["jio", "airtel", "vi recharge", "broadband", "wifi"]):
#             return "Internet / Mobile Recharge"

#         # ----- SUBSCRIPTIONS -----
#         if any(x in d for x in ["netflix", "prime", "spotify", "youtube", "hotstar", "zee5"]):
#             return "Subscriptions"

#         # ----- EMI / LOANS -----
#         if any(x in d for x in ["emi", "loan", "bajaj finance", "hdfc loan", "sbi loan", "axis loan"]):
#             return "EMI / Loan Payment"

#         # ----- INCOME / SALARY -----
#         if any(x in d for x in ["salary", "credited", "payment received", "income"]):
#             return "Income"

#         # ----- ATM / CASH -----
#         if any(x in d for x in ["atm", "cash withdrawal"]):
#             return "ATM / Cash Withdrawal"

#         if any(x in d for x in ["cash deposit"]):
#             return "Cash Deposit"

#         # ----- HEALTHCARE -----
#         if any(x in d for x in ["hospital", "clinic", "pharmacy", "apollo", "medplus", "health"]):
#             return "Healthcare"

#         # ----- INSURANCE -----
#         if any(x in d for x in ["insurance", "lic", "premium"]):
#             return "Insurance"

#         # ----- EDUCATION -----
#         if any(x in d for x in ["school", "college", "exam fee", "coaching", "course"]):
#             return "Education"

#         # ----- ENTERTAINMENT -----
#         if any(x in d for x in ["movie", "bookmyshow", "cinema", "theatre"]):
#             return "Entertainment"

#         # ----- RENT -----
#         if any(x in d for x in ["rent", "house rent", "room rent"]):
#             return "Rent"

#         # ----- UPI TRANSFERS -----
#         if any(x in d for x in ["upi", "paytm", "gpay", "phonepe"]):
#             return "UPI Transfer"

#         # ----- DEFAULT -----
#         return "Other"

#     df["Category"] = df["Description"].apply(cat)
#     return df
