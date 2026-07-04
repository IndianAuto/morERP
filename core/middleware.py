"""Request middleware that manages the thread-local active vertical.

The actual binding of the vertical happens in the JWT authentication class
(``authentication.authentication.VerticalJWTAuthentication``) once the token is
validated. This middleware guarantees the thread-local is cleared before and
after every request so a value can never leak across requests that reuse a
worker thread.
"""

from core.models import clear_current_vertical


class CurrentVerticalMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        clear_current_vertical()
        try:
            return self.get_response(request)
        finally:
            clear_current_vertical()
