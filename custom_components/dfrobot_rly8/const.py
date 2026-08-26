"""Constants for the integration."""

CONNECT_TIMEOUT = 5.0  # seconds
READ_TIMEOUT = 5.0  # seconds
WRITE_TIMEOUT = 5.0  # seconds

RELAY_COUNT = 8

UPDATE_INTERVAL = 10  # seconds

DOMAIN = "dfrobot_rly8"

DEFAULT_PORT = 2000

SERVICE_PULSE_RELAY = "pulse_relay"

ATTR_DURATION = "duration"

DEFAULT_PULSE_DURATION = 0.1
MIN_PULSE_DURATION = 0.01
MAX_PULSE_DURATION = 3600.0
