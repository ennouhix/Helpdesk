from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        data = response.data
        if isinstance(data, dict) and "detail" not in data and "errors" not in data:
            data = {"detail": "Requête invalide.", "errors": data}
            response.data = data
    return response
