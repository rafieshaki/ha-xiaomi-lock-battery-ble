"""Constants."""

DOMAIN = "serrure_ble"
CONF_LTMK = "ltmk"
CONF_LOCK_ENTITY = "lock_entity"
MODEL = "xiaomi.lock.d100e"
MIOT_DOMAIN = "xiaomi_miot"
# MIoT spec of the model: Battery service (21), lock-mah (1) and keypad-mah (2).
BATTERIES = {"serrure": (21, 1), "clavier": (21, 2)}
# Automatic reading after the chosen lock entity becomes locked, in seconds.
READ_DELAY = 60
RETRY_DELAY = 300
