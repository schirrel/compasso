from django.utils.deprecation import MiddlewareMixin
from .correlation import set_correlation_id, get_correlation_id, HEADER_NAME, HEADER_NAME_FORMATED

class CorrelationIdMiddleware(MiddlewareMixin):
    def process_request(self, request):
        incoming = request.META.get(f"HTTP_{HEADER_NAME_FORMATED}")
        set_correlation_id(incoming)

    def process_response(self, request, response):
        response[HEADER_NAME] = get_correlation_id()
        return response
