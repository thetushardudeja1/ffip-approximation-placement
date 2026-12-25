"""Python reference models for the approximate arithmetic operators used in C2,
so RTL (approx_adder.sv etc.) can be verified against them (locally via cocotb,
and as error-injection functions for the golden-model accuracy study).

Currently: LOA (Lower-part OR Adder), Mahdiani et al., IEEE TCAS-I 2010 — matches
code/rtl/approx_adder.sv bit-for-bit.
"""


def _to_signed(v, bits):
    v &= (1 << bits) - 1
    if v & (1 << (bits - 1)):
        v -= 1 << bits
    return v


def loa_add(a, b, width, approx_bits):
    """Signed Lower-part OR Adder. a, b are signed ints that fit in `width` bits.
    Returns the signed (width+1)-bit result, matching approx_adder.sv:
      - approx_bits == 0 -> exact signed a + b
      - approx_bits == L -> low L bits OR'd, approximate carry = a[L-1]&b[L-1],
        upper (width-L) bits exact signed add + that carry.
    """
    L = approx_bits
    if L <= 0:
        return a + b
    # Mirror approx_adder.sv's clamp: at least one exact upper bit must survive,
    # so a sweep can apply one L to sites of differing widths.
    if L >= width:
        L = width - 1

    ua = a & ((1 << width) - 1)   # two's-complement bit patterns
    ub = b & ((1 << width) - 1)

    lower = (ua & ((1 << L) - 1)) | (ub & ((1 << L) - 1))
    carry = ((ua >> (L - 1)) & 1) & ((ub >> (L - 1)) & 1)

    U = width - L
    up_a = _to_signed(ua >> L, U)
    up_b = _to_signed(ub >> L, U)
    upper = up_a + up_b + carry          # exact signed upper add
    return (upper << L) | lower          # upper already carries sign into high bits


def _self_test():
    import random
    rng = random.Random(0)
    for width in (9, 12):
        for L in (0, 1, 2, 3, 4):
            # exact case must equal true sum
            if L == 0:
                for _ in range(500):
                    a = rng.randint(-(1 << (width - 1)), (1 << (width - 1)) - 1)
                    b = rng.randint(-(1 << (width - 1)), (1 << (width - 1)) - 1)
                    assert loa_add(a, b, width, 0) == a + b
            # approx case: error must be bounded and only in low ~L bits region
            errs = []
            for _ in range(2000):
                a = rng.randint(-(1 << (width - 1)), (1 << (width - 1)) - 1)
                b = rng.randint(-(1 << (width - 1)), (1 << (width - 1)) - 1)
                approx = loa_add(a, b, width, L)
                errs.append(approx - (a + b))
            if L > 0:
                assert max(abs(e) for e in errs) < (1 << (L + 1)), \
                    f"width={width} L={L}: error too large ({max(abs(e) for e in errs)})"
    print("OK: loa_add exact for L=0 and bounded for L>0 (widths 9/12, L=0..4)")


if __name__ == "__main__":
    _self_test()
