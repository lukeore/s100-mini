# Ancillary current estimate and limiter (PWR-04, IF-P1-02).


def estimate_ma(buf, ma_per_ch, idle_ma):
    """Estimated current for a colour buffer (3 bytes per LED, any channel order)."""
    return len(buf) // 3 * idle_ma + sum(buf) * ma_per_ch / 255


def finish(rgb, out, brightness, ma_per_ch, idle_ma, limit_ma):
    """Scale an RGB frame by brightness (0-100) and the current limit; write GRB into out.

    Returns the estimated current of the frame actually written.
    """
    n = len(rgb) // 3
    idle = n * idle_ma
    scale = brightness * 256 // 100                      # 0..256 fixed point
    lit = sum(rgb) * scale / 256 * ma_per_ch / 255
    if idle + lit > limit_ma and lit > 0:
        scale = int(scale * max(0.0, limit_ma - idle) / lit)
    for i in range(0, 3 * n, 3):
        out[i] = rgb[i + 1] * scale >> 8                  # G
        out[i + 1] = rgb[i] * scale >> 8                  # R
        out[i + 2] = rgb[i + 2] * scale >> 8              # B
    return estimate_ma(out, ma_per_ch, idle_ma)
