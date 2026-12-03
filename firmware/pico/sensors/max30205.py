"""MAX30205 skin-temperature sensor on I2C. Measures SKIN temperature, not core temperature."""

ADDRESSES = tuple(range(0x48, 0x50))
REG_TEMP = 0x00
REG_CONFIG = 0x01
LSB_C = 0.00390625
PHYSICAL_RANGE = (25.0, 45.0)   # outside this a reading on a baby's skin is impossible -> sensor fault


def raw_to_celsius(msb, lsb):
    raw = (msb << 8) | lsb
    if raw & 0x8000:
        raw -= 1 << 16
    return raw * LSB_C


def validate(temp_c):
    """Returns (temperature or None, ok flag)."""
    if temp_c is None:
        return None, False
    if not (PHYSICAL_RANGE[0] <= temp_c <= PHYSICAL_RANGE[1]):
        return round(temp_c, 2), False
    return round(temp_c, 2), True


class MAX30205:
    def __init__(self, i2c):
        self.i2c = i2c
        self.addr = None
        self.detect()

    def detect(self):
        try:
            found = [a for a in self.i2c.scan() if a in ADDRESSES]
        except OSError:
            found = []
        self.addr = found[0] if found else None
        if self.addr is not None:
            try:
                self.i2c.writeto_mem(self.addr, REG_CONFIG, b"\x00")   # continuous conversion, normal format
            except OSError:
                self.addr = None
        return self.addr

    def read(self):
        """Returns (temperature_c or None, ok)."""
        if self.addr is None and self.detect() is None:
            return None, False
        try:
            b = self.i2c.readfrom_mem(self.addr, REG_TEMP, 2)
        except OSError:
            self.addr = None           # bus error: re-scan next time
            return None, False
        return validate(raw_to_celsius(b[0], b[1]))
