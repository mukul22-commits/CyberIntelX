import sqlite3
import pandas as pd

"""Generates a summary intelligence report from complaint data."""


def generate_intelligence_report():
    """Build a text report of complaint totals, high-risk cases and category counts."""
    conn = sqlite3.connect("database/complaints.db")
    complaints = pd.read_sql("SELECT * FROM complaints", conn)
    conn.close()

    report = f"""
Total Complaints:
{len(complaints)}

High Risk Cases:
{len(complaints[complaints["risk_score"] >= 70])}

Categories:

{complaints["category"].value_counts().to_string()}
"""

    return report
