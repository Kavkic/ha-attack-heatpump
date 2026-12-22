"""Constants of the ATTACK heat pump integration."""

DOMAIN = "attack_heatpump"

CONF_CLOUD = "cloud"
CONF_CLOUD_HOST = "cloud_host"
CONF_ALLOW_CONTROL = "allow_control"

DEFAULT_PORT = 18899
DEFAULT_CLOUD_HOST = "heatpump.attack.sk"
CLOUD_PORT = 18899

# Settings parameters whose meaning was confirmed on a real unit.
SET_MODE = 3
SET_CURVE = 23
SET_WATER = 37
SET_DHW = 54
SET_ZONE2 = 66
SET_CURVE_2 = 68  # derived from the layout of circuit 1, not from a recorded write
SET_WATER_2 = 74
# Heating curve: outdoor temperature -> water temperature, five points.
# Circuit 2 was derived from its identical layout, not from recorded writes.
_CURVE_OUTDOOR = (24, 25, 26, 27, 28)
_CURVES = {"curve": (29, 30, 31, 32, 33), "curve2": (69, 70, 71, 72, 73)}

# (key, water parameter, outdoor parameter)
CURVE_POINTS = tuple(
    (f"{name}_{point}", water, outdoor)
    for name, waters in _CURVES.items()
    for point, (outdoor, water) in enumerate(
        zip(_CURVE_OUTDOOR, waters, strict=True), 1
    )
)

# Only modes the panel was seen to confirm.
MODES = {1: "heating", 3: "dhw", 4: "heating_dhw"}
