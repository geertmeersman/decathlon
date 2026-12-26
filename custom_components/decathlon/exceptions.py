"""Exceptions for the Decathlon integration."""


class DecathlonAuthError(Exception):
    """Authentication error."""


class DecathlonPasswordResetError(DecathlonAuthError):
    """Account requires a password reset before signing in."""


class DecathlonChallengeError(DecathlonAuthError):
    """Login requires an interactive captcha or OTP challenge."""


class DecathlonApiError(Exception):
    """API error."""


class DecathlonCloudflareError(DecathlonApiError):
    """Request was blocked or challenged by Cloudflare."""
