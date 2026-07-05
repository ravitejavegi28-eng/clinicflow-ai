import json


def handler(request):
    """Vercel Python function entrypoint.

    Returns a JSON response with instructions because this repo uses Streamlit.
    """
    body = {"message": "This repository contains a Streamlit app. Deploy the Streamlit app locally or on Streamlit Cloud."}
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


# Export aliases expected by some runtimes/importers
app = handler
application = handler
