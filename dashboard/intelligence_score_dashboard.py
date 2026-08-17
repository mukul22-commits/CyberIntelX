import streamlit as st
import sqlite3
import pandas as pd

from processing.intelligence_score import (
    calculate_intelligence_score
)
from ui_components import page_header, data_table


def intelligence_score_dashboard():

    page_header("Intelligence Scoring Center", subtitle="Calculate intelligence scores for reported complaints.", icon="🧠")

    conn = sqlite3.connect(
        "database/complaints.db"
    )

    complaints = pd.read_sql(
        "SELECT * FROM complaints",
        conn
    )

    conn.close()

    rows = []

    for _, row in complaints.iterrows():

        score, level = (
            calculate_intelligence_score(
                row["risk_score"],
                1
            )
        )

        rows.append(
            {
                "Case ID": row["id"],
                "Category":
                row["category"],
                "Risk Score":
                row["risk_score"],
                "Intelligence Score":
                score,
                "Level":
                level
            }
        )

    data_table(pd.DataFrame(rows))
