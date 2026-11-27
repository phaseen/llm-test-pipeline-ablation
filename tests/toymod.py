"""A tiny module used only to test the harness itself (not a study subject)."""


def clamp(x, lo, hi):
    """Return x limited to the closed interval [lo, hi].

    If lo is greater than hi, raise ValueError. Values below lo give lo and values above hi give hi.
    """
    if lo > hi:
        raise ValueError("lo must not exceed hi")
    if x < lo:
        return lo
    if x > hi:
        return hi
    return x
