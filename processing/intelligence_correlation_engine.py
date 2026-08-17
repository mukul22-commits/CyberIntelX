import pandas as pd

"""Correlates indicators of compromise against known threat intelligence."""


def correlate(ioc):
    """Return a DataFrame of known threat correlations for the given IOC."""
    findings = []

    if "185.220.101.1" in ioc:
        findings.append("Known Tor Exit Node")

    if "fakebank.com" in ioc:
        findings.append("Associated With Fraud Emails")

    if "paytm-security.xyz" in ioc:
        findings.append("Known Phishing Domain")

    return pd.DataFrame([{
        "ioc": ioc,
        "correlations": ", ".join(findings),
        "count": len(findings)
    }])
