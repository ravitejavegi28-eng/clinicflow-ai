from typing import Any


def handler(request: Any) -> tuple[dict[str, str], int]:
    return ({"message": "This repository contains a Streamlit app. Deploy the Streamlit app locally or on Streamlit Cloud."}, 200)
