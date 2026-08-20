import secrets
import string


def generate_officer_credentials(
    officer_name,
    case_id
):

    username = (
        officer_name.lower().replace(" ", "")
        + "_"
        + str(case_id)
    )

    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    password = "".join(
        secrets.choice(alphabet) for _ in range(16)
    )

    return {

        "username": username,
        "password": password

    }