import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px

from ui_components import page_header, section_header, chart


def fraud_prediction():
    page_header("Fraud Trend Prediction", subtitle="Predict the most active fraud categories.", icon="🤖")

    conn = sqlite3.connect("database/complaints.db")

    complaints = pd.read_sql("SELECT * FROM complaints", conn)

    conn.close()

    if len(complaints) == 0:
        st.warning("No complaint data available")
        return

    category_df = complaints["category"].value_counts().reset_index()

    category_df.columns = ["Category", "Cases"]

    section_header("Most Common Fraud Types", icon="📊")

    fig = px.bar(category_df, x="Category", y="Cases")

    chart(fig)

    predicted = category_df.iloc[0]["Category"]

    st.success(f"Predicted Most Active Fraud Trend: {predicted}")
