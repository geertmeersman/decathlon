"""Exceptions for the Decathlon integration."""


class DecathlonAuthError(Exception):
    """Authentication error."""


class DecathlonApiError(Exception):
    """API error."""


class DecathlonCloudflareError(DecathlonApiError):
    """Request was blocked or challenged by Cloudflare."""
