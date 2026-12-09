from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    detail = response.data
    if isinstance(detail, dict) and "success" in detail:
        return response

    if isinstance(detail, dict) and "detail" in detail:
        message = str(detail["detail"])
        errors = None
    elif isinstance(detail, list) and detail:
        message = str(detail[0])
        errors = detail
    else:
        message = "Request failed."
        errors = detail

    payload = {
        "success": False,
        "message": message,
        "data": None,
    }
    if errors is not None:
        payload["errors"] = errors

    response.data = payload
    return response
