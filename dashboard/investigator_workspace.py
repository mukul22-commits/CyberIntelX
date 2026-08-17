import streamlit as st
import sqlite3
import pandas as pd

from processing.case_prioritizer import prioritize_cases
from processing.case_intelligence import build_case_intelligence
from processing.fraud_ring_detector import detect_fraud_rings
from processing.campaign_detector import detect_campaigns
from ui_components import page_header, section_header, data_table

def investigator_workspace():

    page_header("Investigator Workspace", subtitle="Manage priority cases and detect emerging threat patterns.", icon="🕵️")

    cases = prioritize_cases()

    section_header("Priority Cases")

    data_table(
        cases[
            [
                "id",
                "name",
                "category",
                "risk_score",
                "priority"
            ]
        ]
    )

    section_header("Case Intelligence")

    data_table(
        build_case_intelligence()
    )

    section_header("Fraud Ring Detection")

    data_table(
        detect_fraud_rings()
    )

    section_header("Campaign Detection")

    data_table(
        detect_campaigns()
    )
