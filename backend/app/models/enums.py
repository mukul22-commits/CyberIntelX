import enum


class ComplaintCategory(str, enum.Enum):
    FINANCIAL_FRAUD = "financial_fraud"
    UPI_PAYMENT_FRAUD = "upi_payment_fraud"
    PHISHING = "phishing"
    ACCOUNT_COMPROMISE = "account_compromise"
    IDENTITY_THEFT = "identity_theft"
    SOCIAL_MEDIA_ABUSE = "social_media_abuse"
    CYBER_STALKING = "cyber_stalking"
    EXTORTION = "extortion"
    MALWARE = "malware"
    RANSOMWARE = "ransomware"
    DATA_THEFT = "data_theft"
    ECOMMERCE_FRAUD = "ecommerce_fraud"
    INVESTMENT_SCAM = "investment_scam"
    IMPERSONATION = "impersonation"
    OTHER_CYBER_ENABLED = "other_cyber_enabled"


class ComplaintStatus(str, enum.Enum):
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    VERIFIED = "VERIFIED"
    CASE_CREATED = "CASE_CREATED"
    CLOSED = "CLOSED"


VALID_STATUS_TRANSITIONS: dict[ComplaintStatus, list[ComplaintStatus]] = {
    ComplaintStatus.SUBMITTED: [ComplaintStatus.UNDER_REVIEW, ComplaintStatus.CLOSED],
    ComplaintStatus.UNDER_REVIEW: [ComplaintStatus.VERIFIED, ComplaintStatus.CLOSED],
    ComplaintStatus.VERIFIED: [ComplaintStatus.CASE_CREATED, ComplaintStatus.CLOSED],
    ComplaintStatus.CASE_CREATED: [ComplaintStatus.CLOSED],
    ComplaintStatus.CLOSED: [],
}


STATUS_PUBLIC_LABELS: dict[ComplaintStatus, str] = {
    ComplaintStatus.SUBMITTED: "Submitted",
    ComplaintStatus.UNDER_REVIEW: "Under Review",
    ComplaintStatus.VERIFIED: "Verified",
    ComplaintStatus.CASE_CREATED: "Case Created",
    ComplaintStatus.CLOSED: "Closed",
}
