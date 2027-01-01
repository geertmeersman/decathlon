"""Constants for the Decathlon integration."""

DOMAIN = "decathlon"

# Decathlon Belgium web & OAuth endpoints
BASE_URL = "https://www.decathlon.be"
OAUTH_EU_BASE_URL = "https://api-eu.decathlon.net"
OAUTH_GLOBAL_BASE_URL = "https://api-global.decathlon.net"
LOGIN_BASE_URL = "https://login.decathlon.net"

# Public web OAuth client parameters (from www.decathlon.be web login flow)
OAUTH_CLIENT_ID = "40491109-1269-4b2f-8dd6-aae3977f8f4b"
LOGIN_API_KEY = "550f5954-c884-48f9-808f-a43deb9d43b6"  # nosec B105

# Supported languages on decathlon.be
COUNTRY_CODE = "BE"
DEFAULT_LANGUAGE = "nl"
SUPPORTED_LANGUAGES = ["nl", "fr"]

# Update interval
DEFAULT_SCAN_INTERVAL = 1800  # 30 minutes

# Frontend card
CARD_FILENAME = "decathlon-card.js"
CARD_URL = "/decathlon/decathlon-card.js"
CARD_ICON_FILENAME = "decathlon-icon.png"
CARD_ICON_URL = "/decathlon/decathlon-icon.png"
CARD_REGISTERED = "card_registered"

# Config keys
CONF_LANGUAGE = "language"
CONF_SESSION_TOKEN = "session_token"
CONF_COOKIES = "cookies"
CONF_AUTH_SERVICE = "auth_service"

# Auth-service
AUTH_SERVICE_DEFAULT_URL = "http://10.0.0.2:8099"
AUTH_SERVICE_LOGIN_PATH = "/decathlon/login"
AUTH_SERVICE_OTP_PATH = "/decathlon/otp"
CONF_AUTH_SERVICE_URL = "auth_service_url"
CONF_API_KEY = "api_key"
