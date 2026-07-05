import json
import traceback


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


def _wrapper(request):
    try:
        return handler(request)
    except Exception:
        tb = traceback.format_exc()
        body = {"error": "function crashed", "trace": tb}
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body),
        }

# Export wrapper as well (some platforms may call the wrapper)
handler = _wrapper
app = handler
application = handler
