# ANC board ID decode (ANC-IF §5.5, §6).
import board_constants as K

NONE = 'NONE'
INVALID = 'INVALID'
DEV = 'DEV'

# code, nominal ratio V_ID / 3V3
CODES = (
    ('ID1', 0.099), ('ID2', 0.199), ('ID3', 0.302), ('ID4', 0.399),
    ('ID5', 0.500), ('ID6', 0.600), ('ID7', 0.699), ('ID8', 0.801),
    (DEV, 0.901),
)
WINDOW = 0.04
SHORT_BELOW = 0.05
OPEN_ABOVE = 0.96


def decode(ratio):
    if ratio < SHORT_BELOW:
        return INVALID
    if ratio >= OPEN_ABOVE:
        return NONE
    for code, nominal in CODES:
        if abs(ratio - nominal) <= WINDOW:
            return code
    return INVALID


def read_ratio(hal):
    total = 0
    for _ in range(K.ID_SAMPLES):
        total += hal.adc_id()
    return total / (K.ID_SAMPLES * K.ADC_FULL)


def read(hal):
    return decode(read_ratio(hal))
