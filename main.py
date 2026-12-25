
import os
import csv
import json
import sqlite3
from datetime import datetime

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# =====================================================
# CONFIGURATION
# =====================================================

DATABASE_NAME = "tracker.db"
CSV_BACKUP = "tracker_expenses.csv"
SETTINGS_FILE = "tracker_settings.json"

CATEGORIES = [
    "Food",
    "Transportation",
    "Shopping",
    "Living",
    "Entertainment"
]

expenses = []
monthly_budget = 0.0
category_limits = {}


# =====================================================
# DATABASE
# =====================================================

def create_database():
    connection = sqlite3.connect(DATABASE_NAME)
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            date TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS app_settings_v2 (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT
        )
    """)

    connection.commit()
    connection.close()


def migrate_csv_to_database():
    connection = sqlite3.connect(DATABASE_NAME)
    cursor = connection.cursor()

    cursor.execute("""
        SELECT setting_value
        FROM app_settings_v2
        WHERE setting_key = 'csv_migration_completed'
    """)

    result = cursor.fetchone()

    if result and result[0] == "yes":
        connection.close()
        return

    cursor.execute("SELECT COUNT(*) FROM expenses")
    expense_count = cursor.fetchone()[0]

    if expense_count > 0:
        cursor.execute("""
            INSERT OR REPLACE INTO app_settings_v2
            (setting_key, setting_value)
            VALUES ('csv_migration_completed', 'yes')
        """)

        connection.commit()
        connection.close()
        print("Existing database records preserved.")
        return

    if not os.path.exists(CSV_BACKUP):
        cursor.execute("""
            INSERT OR REPLACE INTO app_settings_v2
            (setting_key, setting_value)
            VALUES ('csv_migration_completed', 'yes')
        """)

        connection.commit()
        connection.close()
        return

    try:
        with open(CSV_BACKUP, "r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)

            for row in reader:
                amount = float(row.get("amount", 0))
                category = row.get("category", "Food")
                description = row.get("description", "")
                date = row.get(
                    "date",
                    datetime.today().strftime("%Y-%m-%d")
                )

                cursor.execute("""
                    INSERT INTO expenses
                    (amount, category, description, date)
                    VALUES (?, ?, ?, ?)
                """, (amount, category, description, date))

        cursor.execute("""
            INSERT OR REPLACE INTO app_settings_v2
            (setting_key, setting_value)
            VALUES ('csv_migration_completed', 'yes')
        """)

        connection.commit()
        print("CSV migration completed.")

    except Exception as error:
        connection.rollback()
        print("CSV migration error:", error)

    finally:
        connection.close()


def load_expenses():
    global expenses

    connection = sqlite3.connect(DATABASE_NAME)
    connection.row_factory = sqlite3.Row

    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, amount, category, description, date
        FROM expenses
        ORDER BY id
    """)

    expenses = [dict(row) for row in cursor.fetchall()]
    connection.close()


def add_expense_to_database(amount, category, description, date):
    connection = sqlite3.connect(DATABASE_NAME)
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO expenses
        (amount, category, description, date)
        VALUES (?, ?, ?, ?)
    """, (amount, category, description, date))

    expense_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return expense_id


def update_expense_in_database(
    expense_id, amount, category, description, date
):
    connection = sqlite3.connect(DATABASE_NAME)
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE expenses
        SET amount = ?, category = ?, description = ?, date = ?
        WHERE id = ?
    """, (amount, category, description, date, expense_id))

    connection.commit()
    connection.close()


def delete_expense_from_database(expense_id):
    connection = sqlite3.connect(DATABASE_NAME)
    cursor = connection.cursor()

    cursor.execute(
        "DELETE FROM expenses WHERE id = ?",
        (expense_id,)
    )

    connection.commit()
    connection.close()


# =====================================================
# SETTINGS
# =====================================================

def save_settings():
    settings = {
        "monthly_budget": monthly_budget,
        "category_limits": category_limits
    }

    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as file:
            json.dump(settings, file, indent=4)

    except OSError as error:
        print("Could not save settings:", error)


def load_settings():
    global monthly_budget, category_limits

    if not os.path.exists(SETTINGS_FILE):
        return

    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as file:
            settings = json.load(file)

        monthly_budget = float(settings.get("monthly_budget", 0))
        category_limits = settings.get("category_limits", {})

    except (ValueError, json.JSONDecodeError, OSError):
        print("Settings could not be loaded. Using defaults.")


# =====================================================
# INPUT VALIDATION
# =====================================================

def get_valid_amount(message="Enter amount (TND): "):
    while True:
        try:
            amount = float(input(message))

            if amount <= 0:
                print("Amount must be greater than zero.")
                continue

            return amount

        except ValueError:
            print("Please enter a valid number.")


def is_more_than_ten_years_old(date_value):
    today = datetime.today().date()

    try:
        cutoff_date = today.replace(year=today.year - 10)
    except ValueError:
        cutoff_date = today.replace(
            year=today.year - 10,
            day=28
        )

    return date_value < cutoff_date


def get_valid_date(message="Enter date (YYYY-MM-DD): "):
    while True:
        date_text = input(message).strip()

        try:
            parsed_date = datetime.strptime(
                date_text,
                "%Y-%m-%d"
            ).date()

            today = datetime.today().date()

            if parsed_date > today:
                print("Future dates are not allowed.")
                print(f"Today's date is {today}. Please try again.")
                continue

            if is_more_than_ten_years_old(parsed_date):
                print("\nWARNING: This date is more than 10 years old.")
                print(f"You entered: {date_text}")

                confirmation = input(
                    "Are you sure this date is correct? (yes/no): "
                ).strip().lower()

                if confirmation == "yes":
                    return date_text

                print("Date cancelled. Please enter another date.")
                continue

            return date_text

        except ValueError:
            print("Invalid date. Use YYYY-MM-DD.")
            print("Example: 2026-12-20.")


def choose_category():
    print("\nAvailable categories:")

    for index, category in enumerate(CATEGORIES, start=1):
        print(f"{index}. {category}")

    while True:
        try:
            choice = int(input("Choose category: "))

            if 1 <= choice <= len(CATEGORIES):
                return CATEGORIES[choice - 1]

            print("Invalid category number.")

        except ValueError:
            print("Please enter a number.")


def find_expense_by_id(expense_id):
    for expense in expenses:
        if expense["id"] == expense_id:
            return expense

    return None


# =====================================================
# EXPENSE MANAGEMENT
# =====================================================

def add_expense():
    print("\n===== ADD EXPENSE =====")

    amount = get_valid_amount()
    category = choose_category()
    description = input("Enter description: ").strip()
    date = get_valid_date()

    expense_id = add_expense_to_database(
        amount, category, description, date
    )

    expenses.append({
        "id": expense_id,
        "amount": amount,
        "category": category,
        "description": description,
        "date": date
    })

    print("\nExpense added successfully!")


def view_expenses():
    print("\n===== ALL EXPENSES =====")

    if not expenses:
        print("No expenses found.")
        return

    for expense in expenses:
        print(
            f"ID: {expense['id']} | "
            f"Amount: {expense['amount']:.2f} TND | "
            f"Category: {expense['category']} | "
            f"Description: {expense['description']} | "
            f"Date: {expense['date']}"
        )

    total = sum(expense["amount"] for expense in expenses)

    print("--------------------------------")
    print(f"Total expenses: {total:.2f} TND")


def edit_expense():
    print("\n===== EDIT EXPENSE =====")
    view_expenses()

    if not expenses:
        return

    try:
        expense_id = int(input("\nEnter expense ID to edit: "))
    except ValueError:
        print("Invalid ID.")
        return

    expense = find_expense_by_id(expense_id)

    if expense is None:
        print("Expense not found.")
        return

    amount = get_valid_amount()
    category = choose_category()
    description = input("Enter new description: ").strip()
    date = get_valid_date()

    update_expense_in_database(
        expense_id, amount, category, description, date
    )

    expense.update({
        "amount": amount,
        "category": category,
        "description": description,
        "date": date
    })

    print("Expense updated successfully!")


def delete_expense():
    print("\n===== DELETE EXPENSE =====")
    view_expenses()

    if not expenses:
        return

    try:
        expense_id = int(input("\nEnter expense ID to delete: "))
    except ValueError:
        print("Invalid ID.")
        return

    expense = find_expense_by_id(expense_id)

    if expense is None:
        print("Expense not found.")
        return

    confirmation = input(
        f"Delete '{expense['description']}'? (yes/no): "
    ).strip().lower()

    if confirmation == "yes":
        delete_expense_from_database(expense_id)
        expenses.remove(expense)
        print("Expense deleted successfully!")
    else:
        print("Deletion cancelled.")


# =====================================================
# SEARCH AND FILTER
# =====================================================

def search_expenses():
    print("\n===== SEARCH EXPENSES =====")

    keyword = input(
        "Enter description or category: "
    ).strip().lower()

    results = [
        expense for expense in expenses
        if keyword in expense["description"].lower()
        or keyword in expense["category"].lower()
    ]

    if not results:
        print("No matching expenses found.")
        return

    for expense in results:
        print(
            f"ID: {expense['id']} | "
            f"{expense['amount']:.2f} TND | "
            f"{expense['category']} | "
            f"{expense['description']} | "
            f"{expense['date']}"
        )


def filter_by_category():
    print("\n===== FILTER BY CATEGORY =====")

    category = choose_category()

    results = [
        expense for expense in expenses
        if expense["category"] == category
    ]

    if not results:
        print("No expenses in this category.")
        return

    total = 0

    for expense in results:
        print(
            f"{expense['amount']:.2f} TND | "
            f"{expense['description']} | "
            f"{expense['date']}"
        )

        total += expense["amount"]

    print(f"\nTotal for {category}: {total:.2f} TND")


# =====================================================
# BUDGET MANAGEMENT
# =====================================================

def set_monthly_budget():
    global monthly_budget

    print("\n===== SET MONTHLY BUDGET =====")

    monthly_budget = get_valid_amount(
        "Enter your monthly budget (TND): "
    )

    save_settings()

    print(f"Monthly budget set to {monthly_budget:.2f} TND.")


def set_category_limits():
    global category_limits

    print("\n===== CATEGORY BUDGET LIMITS =====")

    for index, category in enumerate(CATEGORIES, start=1):
        print(f"{index}. {category}")

    print("0. Return")

    try:
        choice = int(input("Choose a category: "))
    except ValueError:
        print("Invalid choice.")
        return

    if choice == 0:
        return

    if choice < 1 or choice > len(CATEGORIES):
        print("Invalid category.")
        return

    category = CATEGORIES[choice - 1]

    limit = get_valid_amount(
        f"Enter monthly limit for {category} (TND): "
    )

    category_limits[category] = limit
    save_settings()

    print(f"Monthly limit for {category}: {limit:.2f} TND.")


def get_current_month_expenses():
    current_month = datetime.today().strftime("%Y-%m")

    return [
        expense for expense in expenses
        if expense["date"].startswith(current_month)
    ]


def remaining_budget():
    print("\n===== REMAINING MONTHLY BUDGET =====")

    if monthly_budget <= 0:
        print("You have not set a monthly budget yet.")
        return

    current_expenses = get_current_month_expenses()

    spent = sum(
        expense["amount"] for expense in current_expenses
    )

    remaining = monthly_budget - spent

    print(f"Monthly budget: {monthly_budget:.2f} TND")
    print(f"Spent this month: {spent:.2f} TND")
    print(f"Remaining budget: {remaining:.2f} TND")

    if remaining < 0:
        print("Warning: Monthly budget exceeded!")


def budget_alerts():
    print("\n===== BUDGET ALERTS =====")

    current_expenses = get_current_month_expenses()

    total_spent = sum(
        expense["amount"] for expense in current_expenses
    )

    if monthly_budget > 0:
        print("\nOverall budget:")

        if total_spent > monthly_budget:
            print("ALERT: Monthly budget exceeded!")
        elif total_spent >= monthly_budget * 0.8:
            print("WARNING: At least 80% of your budget is used.")
        else:
            print("Your overall budget is under control.")

    print("\nCategory alerts:")

    for category, limit in category_limits.items():
        spent = sum(
            expense["amount"]
            for expense in current_expenses
            if expense["category"] == category
        )

        print(f"\n{category}: {spent:.2f} / {limit:.2f} TND")

        if spent > limit:
            print("ALERT: Category limit exceeded!")
        elif spent >= limit * 0.8:
            print("WARNING: At least 80% of this limit is used.")
        else:
            print("Within category limit.")


def monthly_summary():
    print("\n===== MONTHLY SUMMARY =====")

    month = input(
        "Enter month (YYYY-MM), or press Enter for current month: "
    ).strip()

    if not month:
        month = datetime.today().strftime("%Y-%m")

    try:
        datetime.strptime(month, "%Y-%m")
    except ValueError:
        print("Invalid month format.")
        return

    month_expenses = [
        expense for expense in expenses
        if expense["date"].startswith(month)
    ]

    if not month_expenses:
        print(f"No expenses found for {month}.")
        return

    total = sum(
        expense["amount"] for expense in month_expenses
    )

    print(f"\nMonth: {month}")
    print(f"Number of expenses: {len(month_expenses)}")
    print(f"Total spent: {total:.2f} TND")

    print("\nSpending by category:")

    for category in CATEGORIES:
        category_total = sum(
            expense["amount"]
            for expense in month_expenses
            if expense["category"] == category
        )

        if category_total > 0:
            print(f"{category}: {category_total:.2f} TND")


# =====================================================
# NUMPY ANALYSIS
# =====================================================

def numpy_expense_statistics(expense_list):
    print("\n===== NUMPY EXPENSE STATISTICS =====")

    if not expense_list:
        print("No expenses available.")
        return

    amounts = np.array([
        expense["amount"] for expense in expense_list
    ])

    print(f"Number of expenses: {len(amounts)}")
    print(f"Total: {np.sum(amounts):.2f} TND")
    print(f"Average: {np.mean(amounts):.2f} TND")
    print(f"Highest: {np.max(amounts):.2f} TND")
    print(f"Lowest: {np.min(amounts):.2f} TND")
    print(f"Standard deviation: {np.std(amounts):.2f} TND")

    print("\nAnalysis completed using NumPy.")


# =====================================================
# PANDAS DATAFRAME
# =====================================================

def create_expense_dataframe(expense_list):
    columns = [
        "id",
        "amount",
        "category",
        "description",
        "date"
    ]

    return pd.DataFrame(expense_list, columns=columns)


# =====================================================
# TASK 35 — PANDAS EXPENSE ANALYSIS
# =====================================================

def pandas_expense_analysis():
    print("\n===== PANDAS EXPENSE ANALYSIS =====")

    if not expenses:
        print("No expenses available.")
        return

    dataframe = create_expense_dataframe(expenses)

    dataframe["amount"] = pd.to_numeric(
        dataframe["amount"],
        errors="coerce"
    )

    print("\n--- EXPENSE DATAFRAME ---")
    print(dataframe.to_string(index=False))

    print("\n--- GENERAL STATISTICS ---")

    print(f"Number of expenses: {len(dataframe)}")
    print(f"Total spending: {dataframe['amount'].sum():.2f} TND")
    print(f"Average expense: {dataframe['amount'].mean():.2f} TND")
    print(f"Highest expense: {dataframe['amount'].max():.2f} TND")
    print(f"Lowest expense: {dataframe['amount'].min():.2f} TND")

    print("\n--- SPENDING BY CATEGORY ---")

    category_summary = (
        dataframe.groupby("category")["amount"]
        .agg(["count", "sum", "mean"])
        .sort_values(by="sum", ascending=False)
    )

    category_summary.columns = [
        "Number of expenses",
        "Total spent (TND)",
        "Average (TND)"
    ]

    print(category_summary.to_string())

    print("\n--- SPENDING BY MONTH ---")

    dataframe["date"] = pd.to_datetime(
        dataframe["date"],
        errors="coerce"
    )

    dataframe["month"] = dataframe["date"].dt.strftime("%Y-%m")

    monthly_data = (
        dataframe.dropna(subset=["month"])
        .groupby("month")["amount"]
        .sum()
        .sort_index()
    )

    if monthly_data.empty:
        print("No valid dates available.")
    else:
        for month, total in monthly_data.items():
            print(f"{month}: {total:.2f} TND")

    print("\nPandas analysis completed successfully!")


# =====================================================
# TASK 36 — DATA CLEANING AND VALIDATION
# =====================================================

def pandas_data_cleaning_report():
    print("\n===== DATA CLEANING & VALIDATION =====")

    if not expenses:
        print("No expenses available to inspect.")
        return

    dataframe = create_expense_dataframe(expenses).copy()

    for column in ["category", "description", "date"]:
        dataframe[column] = (
            dataframe[column]
            .astype("string")
            .str.strip()
        )

    dataframe["amount_numeric"] = pd.to_numeric(
        dataframe["amount"],
        errors="coerce"
    )

    dataframe["date_parsed"] = pd.to_datetime(
        dataframe["date"],
        format="%Y-%m-%d",
        errors="coerce"
    )

    missing_amount = (
        dataframe["amount"].isna()
        | dataframe["amount_numeric"].isna()
    )

    invalid_amount = (
        dataframe["amount_numeric"].notna()
        & (dataframe["amount_numeric"] <= 0)
    )

    missing_category = (
        dataframe["category"].isna()
        | dataframe["category"].eq("").fillna(False)
    )

    invalid_category = (
        dataframe["category"].notna()
        & dataframe["category"].ne("").fillna(False)
        & ~dataframe["category"].isin(CATEGORIES)
    )

    missing_description = (
        dataframe["description"].isna()
        | dataframe["description"].eq("").fillna(False)
    )

    missing_date = (
        dataframe["date"].isna()
        | dataframe["date"].eq("").fillna(False)
    )

    invalid_date = (
        ~missing_date
        & dataframe["date_parsed"].isna()
    )

    duplicate_mask = dataframe.duplicated(
        subset=[
            "amount_numeric",
            "category",
            "description",
            "date"
        ],
        keep=False
    )

    issue_rows = []

    for index, row in dataframe.iterrows():
        issues = []

        if missing_amount.loc[index]:
            issues.append("Missing or non-numeric amount")
        elif invalid_amount.loc[index]:
            issues.append("Amount must be greater than zero")

        if missing_category.loc[index]:
            issues.append("Missing category")
        elif invalid_category.loc[index]:
            issues.append("Unrecognized category")

        if missing_description.loc[index]:
            issues.append("Missing description")

        if missing_date.loc[index]:
            issues.append("Missing date")
        elif invalid_date.loc[index]:
            issues.append("Invalid date; expected YYYY-MM-DD")

        if duplicate_mask.loc[index]:
            issues.append("Possible duplicate transaction")

        if issues:
            issue_rows.append({
                "id": row["id"],
                "description": row["description"],
                "issues": "; ".join(issues)
            })

    print("\n--- DATA QUALITY SUMMARY ---")

    print(f"Transactions inspected: {len(dataframe)}")
    print(f"Missing/invalid amounts: {int(missing_amount.sum())}")
    print(f"Non-positive amounts: {int(invalid_amount.sum())}")
    print(f"Missing categories: {int(missing_category.sum())}")
    print(f"Unrecognized categories: {int(invalid_category.sum())}")
    print(f"Missing descriptions: {int(missing_description.sum())}")
    print(f"Missing dates: {int(missing_date.sum())}")
    print(f"Invalid dates: {int(invalid_date.sum())}")
    print(f"Possible duplicate rows: {int(duplicate_mask.sum())}")

    if not issue_rows:
        print("\nGreat! No data quality issues were detected.")
    else:
        print("\n--- TRANSACTIONS THAT NEED REVIEW ---")
        report = pd.DataFrame(issue_rows)
        print(report.to_string(index=False))

    print("\nIMPORTANT:")
    print("This is a diagnostic report only.")
    print("Your SQLite database and original transactions were NOT changed.")
    print("Possible duplicates are flagged, not automatically deleted.")


# =====================================================
# TASK 37 — DETAILED CATEGORY GROUPING
# =====================================================

def pandas_category_grouping():
    print("\n===== DETAILED CATEGORY ANALYSIS =====")

    if not expenses:
        print("No expenses available.")
        return

    dataframe = create_expense_dataframe(expenses).copy()

    dataframe["amount"] = pd.to_numeric(
        dataframe["amount"],
        errors="coerce"
    )

    dataframe = dataframe.dropna(
        subset=["category", "amount"]
    )

    if dataframe.empty:
        print("No valid transactions available for grouping.")
        return

    grouped = dataframe.groupby("category")["amount"]

    category_summary = grouped.agg(
        transaction_count="count",
        total_spent="sum",
        average_expense="mean",
        highest_expense="max",
        lowest_expense="min"
    )

    overall_total = dataframe["amount"].sum()

    if overall_total != 0:
        category_summary["percentage_of_total"] = (
            category_summary["total_spent"] / overall_total
        ) * 100
    else:
        category_summary["percentage_of_total"] = 0

    category_summary = category_summary.sort_values(
        by="total_spent",
        ascending=False
    )

    print("\n--- CATEGORY SPENDING REPORT ---")

    print(
        category_summary.rename(columns={
            "transaction_count": "Transactions",
            "total_spent": "Total (TND)",
            "average_expense": "Average (TND)",
            "highest_expense": "Highest (TND)",
            "lowest_expense": "Lowest (TND)",
            "percentage_of_total": "Share (%)"
        }).round(2).to_string()
    )

    print("\n--- CATEGORY RANKING ---")

    for rank, (category, row) in enumerate(
        category_summary.iterrows(),
        start=1
    ):
        print(
            f"{rank}. {category} — "
            f"{row['total_spent']:.2f} TND "
            f"({row['percentage_of_total']:.2f}% of total spending)"
        )

    highest_category = category_summary.index[0]
    highest_total = category_summary.iloc[0]["total_spent"]

    lowest_category = category_summary.index[-1]
    lowest_total = category_summary.iloc[-1]["total_spent"]

    print("\n--- KEY FINDINGS ---")
    print(
        f"Highest spending category: "
        f"{highest_category} ({highest_total:.2f} TND)"
    )
    print(
        f"Lowest spending category: "
        f"{lowest_category} ({lowest_total:.2f} TND)"
    )
    print(f"Overall spending: {overall_total:.2f} TND")

    print("\nCategory grouping completed using Pandas groupby() and agg().")


# =====================================================
# TASK 38 — MONTHLY SPENDING ANALYSIS
# =====================================================

def pandas_monthly_spending_analysis():
    print("\n===== MONTHLY SPENDING ANALYSIS =====")

    if not expenses:
        print("No expenses available.")
        return

    dataframe = create_expense_dataframe(expenses).copy()

    dataframe["amount"] = pd.to_numeric(
        dataframe["amount"],
        errors="coerce"
    )

    dataframe["date"] = pd.to_datetime(
        dataframe["date"],
        format="%Y-%m-%d",
        errors="coerce"
    )

    dataframe = dataframe.dropna(
        subset=["amount", "date"]
    )

    if dataframe.empty:
        print("No valid transactions with dates and amounts.")
        return

    dataframe["month"] = dataframe["date"].dt.to_period("M")

    monthly_summary = (
        dataframe.groupby("month")
        .agg(
            transaction_count=("amount", "count"),
            total_spent=("amount", "sum"),
            average_expense=("amount", "mean"),
            highest_expense=("amount", "max"),
            lowest_expense=("amount", "min")
        )
        .sort_index()
    )

    monthly_summary["previous_month"] = (
        monthly_summary["total_spent"].shift(1)
    )

    monthly_summary["spending_change"] = (
        monthly_summary["total_spent"]
        - monthly_summary["previous_month"]
    )

    monthly_summary["change_percentage"] = np.where(
        monthly_summary["previous_month"].notna()
        & (monthly_summary["previous_month"] != 0),
        (
            monthly_summary["spending_change"]
            / monthly_summary["previous_month"]
        ) * 100,
        np.nan
    )

    print("\n--- MONTHLY SPENDING REPORT ---")

    display_summary = monthly_summary[
        [
            "transaction_count",
            "total_spent",
            "average_expense",
            "highest_expense",
            "lowest_expense"
        ]
    ].copy()

    display_summary.index = display_summary.index.astype(str)

    display_summary.columns = [
        "Transactions",
        "Total (TND)",
        "Average (TND)",
        "Highest (TND)",
        "Lowest (TND)"
    ]

    print(display_summary.round(2).to_string())

    highest_month = monthly_summary["total_spent"].idxmax()
    lowest_month = monthly_summary["total_spent"].idxmin()

    highest_total = monthly_summary.loc[
        highest_month, "total_spent"
    ]

    lowest_total = monthly_summary.loc[
        lowest_month, "total_spent"
    ]

    print("\n--- MONTHLY RANKING ---")

    ranking = monthly_summary.sort_values(
        by="total_spent",
        ascending=False
    )

    for rank, (month, row) in enumerate(
        ranking.iterrows(),
        start=1
    ):
        print(
            f"{rank}. {month} — "
            f"{row['total_spent']:.2f} TND "
            f"({int(row['transaction_count'])} transactions)"
        )

    print("\n--- MONTH-TO-MONTH CHANGES ---")

    for month, row in monthly_summary.iterrows():
        if pd.isna(row["previous_month"]):
            print(f"{month}: First month in the available data.")

        elif row["previous_month"] == 0:
            print(
                f"{month}: Previous month had zero spending; "
                "percentage change cannot be calculated."
            )

        else:
            change = row["spending_change"]
            percentage = row["change_percentage"]

            if change > 0:
                direction = "increased"
            elif change < 0:
                direction = "decreased"
            else:
                direction = "did not change"

            print(
                f"{month}: Spending {direction} by "
                f"{abs(change):.2f} TND "
                f"({abs(percentage):.2f}%)."
            )

    print("\n--- KEY FINDINGS ---")

    print(
        f"Highest spending month: {highest_month} "
        f"({highest_total:.2f} TND)"
    )

    print(
        f"Lowest spending month: {lowest_month} "
        f"({lowest_total:.2f} TND)"
    )

    print(f"Number of months analyzed: {len(monthly_summary)}")

    print(
        f"Total spending across all months: "
        f"{monthly_summary['total_spent'].sum():.2f} TND"
    )

    print("\nMonthly spending analysis completed successfully!")


# =====================================================
# TASK 39 — ADVANCED STATISTICAL ANALYSIS
# =====================================================

def pandas_advanced_statistics():
    print("\n===== ADVANCED STATISTICAL ANALYSIS =====")

    if not expenses:
        print("No expenses available.")
        return

    dataframe = create_expense_dataframe(expenses).copy()

    dataframe["amount"] = pd.to_numeric(
        dataframe["amount"],
        errors="coerce"
    )

    amounts = dataframe.loc[
        dataframe["amount"].notna()
        & (dataframe["amount"] > 0),
        "amount"
    ]

    if amounts.empty:
        print("No valid positive expense amounts to analyze.")
        return

    mean_value = amounts.mean()
    median_value = amounts.median()
    variance_value = amounts.var(ddof=0)
    standard_deviation = amounts.std(ddof=0)

    q1 = amounts.quantile(0.25)
    q2 = amounts.quantile(0.50)
    q3 = amounts.quantile(0.75)
    interquartile_range = q3 - q1

    print("\n--- CENTRAL TENDENCY ---")
    print(f"Number of valid transactions: {len(amounts)}")
    print(f"Mean (average): {mean_value:.2f} TND")
    print(f"Median: {median_value:.2f} TND")

    print("\n--- DISPERSION ---")
    print(f"Variance: {variance_value:.2f} TND squared")
    print(f"Standard deviation: {standard_deviation:.2f} TND")
    print(f"Minimum: {amounts.min():.2f} TND")
    print(f"Maximum: {amounts.max():.2f} TND")
    print(f"Range: {amounts.max() - amounts.min():.2f} TND")

    print("\n--- QUARTILES ---")
    print(f"Q1 (25th percentile): {q1:.2f} TND")
    print(f"Q2 (50th percentile): {q2:.2f} TND")
    print(f"Q3 (75th percentile): {q3:.2f} TND")
    print(f"Interquartile range (IQR): {interquartile_range:.2f} TND")

    lower_bound = q1 - (1.5 * interquartile_range)
    upper_bound = q3 + (1.5 * interquartile_range)

    outlier_mask = (
        (amounts < lower_bound)
        | (amounts > upper_bound)
    )

    outliers = amounts[outlier_mask]

    print("\n--- OUTLIER DETECTION (IQR METHOD) ---")
    print(f"Lower outlier boundary: {lower_bound:.2f} TND")
    print(f"Upper outlier boundary: {upper_bound:.2f} TND")

    if outliers.empty:
        print("No statistical outliers detected.")
    else:
        print(f"Potential outliers detected: {len(outliers)}")

        outlier_details = dataframe.loc[
            outliers.index,
            ["id", "amount", "category", "description", "date"]
        ]

        print(outlier_details.to_string(index=False))
        print(
            "These transactions are flagged for review only; "
            "they are not automatically removed."
        )

    print("\n--- SPENDING DISTRIBUTION ---")

    if amounts.nunique() == 1:
        print(
            f"All valid transactions have the same amount: "
            f"{amounts.iloc[0]:.2f} TND."
        )
    else:
        try:
            distribution = pd.cut(
                amounts,
                bins=5,
                include_lowest=True,
                duplicates="drop"
            ).value_counts(sort=False)

            for interval, count in distribution.items():
                print(f"{interval}: {count} transaction(s)")

        except ValueError:
            print("Could not create spending intervals for this dataset.")

    print("\n--- STATISTICAL INTERPRETATION ---")

    if mean_value > median_value:
        print(
            "The mean is higher than the median. "
            "Some larger expenses may be pulling the average upward."
        )
    elif mean_value < median_value:
        print(
            "The mean is lower than the median. "
            "Some smaller expenses may be pulling the average downward."
        )
    else:
        print("The mean and median are equal.")

    if standard_deviation > mean_value:
        print(
            "Spending amounts vary considerably compared with the average."
        )
    else:
        print(
            "Spending amounts show a relatively lower level of variation "
            "compared with the average."
        )

    if not outliers.empty:
        print(
            "Review the flagged outliers to check whether they are unusual "
            "but valid expenses or possible data-entry mistakes."
        )
    else:
        print("No unusually distant values were detected by the IQR rule.")

    print("\nStatistical analysis completed using Pandas and NumPy.")
    print("Your original transactions and SQLite database were not changed.")


# =====================================================
# TASK 40 — MATPLOTLIB BAR CHART
# =====================================================

def plot_expenses_by_category():
    print("\n===== EXPENSE CHART BY CATEGORY =====")

    if not expenses:
        print("No expenses available to display.")
        return

    dataframe = create_expense_dataframe(expenses).copy()

    dataframe["amount"] = pd.to_numeric(
        dataframe["amount"],
        errors="coerce"
    )

    dataframe = dataframe.dropna(
        subset=["amount", "category"]
    )

    dataframe = dataframe[dataframe["amount"] > 0]

    if dataframe.empty:
        print("No valid expense data available for the chart.")
        return

    category_totals = (
        dataframe.groupby("category")["amount"]
        .sum()
        .sort_values(ascending=False)
    )

    if category_totals.empty:
        print("No category totals available.")
        return

    print("\n--- SPENDING BY CATEGORY ---")

    for category, total in category_totals.items():
        print(f"{category}: {total:.2f} TND")

    total_spending = category_totals.sum()

    print("--------------------------------")
    print(f"Total spending: {total_spending:.2f} TND")
    print("\nOpening chart window...")

    try:
        figure, axis = plt.subplots(figsize=(10, 6))

        bars = axis.bar(
            category_totals.index,
            category_totals.values
        )

        axis.set_title(
            "Personal Expense Tracker - Spending by Category",
            fontsize=14,
            fontweight="bold"
        )

        axis.set_xlabel("Expense Category")
        axis.set_ylabel("Total Spending (TND)")

        axis.set_ylim(
            0,
            max(category_totals.values) * 1.15
        )

        axis.grid(
            axis="y",
            linestyle="--",
            alpha=0.4
        )

        axis.set_axisbelow(True)

        for bar in bars:
            height = bar.get_height()

            axis.annotate(
                f"{height:.2f} TND",
                xy=(
                    bar.get_x() + bar.get_width() / 2,
                    height
                ),
                xytext=(0, 5),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=9
            )

        plt.xticks(rotation=20)
        plt.tight_layout()
        plt.show()

        print("Chart closed successfully.")

    except Exception as error:
        print("Could not display the chart:", error)


# =====================================================
# MAIN MENU
# =====================================================

def display_menu():
    print("\n" + "=" * 45)
    print("       PERSONAL EXPENSE TRACKER")
    print("=" * 45)

    print("1. Add expense")
    print("2. View all expenses")
    print("3. Edit expense")
    print("4. Delete expense")
    print("5. Search expenses")
    print("6. Filter by category")
    print("7. Set monthly budget")
    print("8. Set category limits")
    print("9. View remaining budget")
    print("10. Budget alerts")
    print("11. Monthly summary")
    print("12. NumPy expense statistics")
    print("13. Pandas expense analysis")
    print("14. Data cleaning & validation")
    print("15. Detailed category grouping")
    print("16. Monthly spending analysis")
    print("17. Advanced statistical analysis")
    print("18. Expense chart by category")
    print("0. Exit")

    print("=" * 45)


# =====================================================
# START APPLICATION
# =====================================================

def main():
    print("Starting Personal Expense Tracker...")

    create_database()
    migrate_csv_to_database()
    load_expenses()
    load_settings()

    print(f"\nLoaded {len(expenses)} expenses.")
    print("Application ready!")

    while True:
        display_menu()

        choice = input("Enter your choice: ").strip()

        if choice == "1":
            add_expense()

        elif choice == "2":
            view_expenses()

        elif choice == "3":
            edit_expense()

        elif choice == "4":
            delete_expense()

        elif choice == "5":
            search_expenses()

        elif choice == "6":
            filter_by_category()

        elif choice == "7":
            set_monthly_budget()

        elif choice == "8":
            set_category_limits()

        elif choice == "9":
            remaining_budget()

        elif choice == "10":
            budget_alerts()

        elif choice == "11":
            monthly_summary()

        elif choice == "12":
            numpy_expense_statistics(expenses)

        elif choice == "13":
            pandas_expense_analysis()

        elif choice == "14":
            pandas_data_cleaning_report()

        elif choice == "15":
            pandas_category_grouping()

        elif choice == "16":
            pandas_monthly_spending_analysis()

        elif choice == "17":
            pandas_advanced_statistics()

        elif choice == "18":
            plot_expenses_by_category()

        elif choice == "0":
            print("\nThank you for using Personal Expense Tracker!")
            print("Goodbye!")
            break

        else:
            print("Invalid choice. Please try again.")


if __name__ == "__main__":
    main()
