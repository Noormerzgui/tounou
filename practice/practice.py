import csv

expenses = [
    {
        "amount": 12,
        "category": "Food",
        "description": "Lunch",
        "date": "2026-11-29"
    },
    {
        "amount": 8,
        "category": "Transportation",
        "description": "Bus",
        "date": "2026-11-29"
    },
    {
        "amount": 25,
        "category": "Shopping",
        "description": "Shirt",
        "date": "2026-11-28"
    }
]

# SAVE expenses into CSV

with open("expenses.csv", "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["amount", "category", "description", "date"]
    )
    writer.writeheader()
    writer.writerows(expenses)

print("Expenses saved successfully!")


# READ expenses from CSV

with open("expenses.csv", "r", newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)
    loaded_expenses = list(reader)

print("\n===== LOADED EXPENSES =====")
print(loaded_expenses)


# CONVERT amounts into numbers

for expense in loaded_expenses:
    expense["amount"] = float(expense["amount"])

print("\n===== AFTER CONVERSION =====")
print(loaded_expenses)
total = 0

for expense in loaded_expenses:
    total += expense["amount"]

print("\n===== TOTAL EXPENSES =====")
print(total, "TND")