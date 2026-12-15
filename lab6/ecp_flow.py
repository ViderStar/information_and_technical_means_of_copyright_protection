"""The same signature program after control-flow obfuscation.

The chosen method is control-flow flattening (уплощение потока управления): the
loop of fast_exp is removed and its body is cut into basic blocks. A single
`while True` dispatcher holds the current state in `state` and jumps between
blocks through a `when`-style chain; the natural order of the squaring loop is
lost even though the computation is unchanged.

State table of the flattened fast_exp (labels are deliberately out of order):

    state  action
    0x29   loop head: bits of the exponent left? -> 0x0c, else exit -> 0x49
    0x0c   low bit set? multiply -> 0x39, else square -> 0x1a
    0x39   result = result * base mod n,            go to 0x1a
    0x1a   base = base*base mod n, power >>= 1,      back to head 0x29
    0x49   return result

All other functions keep the original structure; only fast_exp is flattened.
The output is identical to ecp_original.py.
"""

import sys

ALPHABET = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ" + "0123456789"

P = 17
Q = 19
E = 43
H0 = 100

# Symbolic names of the dispatcher states, so the transitions read as a graph
HEAD, BIT, MUL, SQR, DONE = 0x29, 0x0C, 0x39, 0x1A, 0x49


def letter_code(symbol):
    position = ALPHABET.find(symbol.upper())
    return position + 1


def quad_hash(text, modulus, start):
    value = start % modulus
    for symbol in text:
        code = letter_code(symbol)
        if code > 0:
            value = (value + code) ** 2 % modulus
    return value


def fast_exp(base, power, modulus):
    """base^power mod modulus, written as a flattened state machine."""
    result = 1 % modulus
    base = base % modulus
    state = HEAD
    while True:
        if state == HEAD:
            state = BIT if power > 0 else DONE
        elif state == BIT:
            state = MUL if power % 2 == 1 else SQR
        elif state == MUL:
            result = result * base % modulus
            state = SQR
        elif state == SQR:
            base = base * base % modulus
            power = power // 2
            state = HEAD
        elif state == DONE:
            return result


def inverse(value, modulus):
    old_r, r = modulus, value % modulus
    old_y, y = 0, 1
    while r != 0:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_y, y = y, old_y - q * y
    if old_r != 1:
        raise ValueError("e and phi(r) are not coprime")
    return old_y % modulus


def make_keys(p, q, e):
    r = p * q
    phi = (p - 1) * (q - 1)
    d = inverse(e, phi)
    return e, d, r


def sign(text, d, r):
    return fast_exp(quad_hash(text, r, H0), d, r)


def verify(text, signature, e, r):
    computed = quad_hash(text, r, H0)
    recovered = fast_exp(signature, e, r)
    return computed, recovered, computed == recovered


def main(args):
    e, d, r = make_keys(P, Q, E)
    if len(args) == 2 and args[0] == "sign":
        print(sign(args[1], d, r))
        return
    print("Keys: p = %d, q = %d, r = %d, e = %d, d = %d" % (P, Q, r, e, d))
    text = "БГУИР"
    signature = sign(text, d, r)
    print("h(%s) = %d, S = %d" % (text, quad_hash(text, r, H0), signature))
    for message in (text, "БРУИР"):
        computed, recovered, valid = verify(message, signature, e, r)
        verdict = "VALID" if valid else "INVALID"
        print("%s: m' = %d, m = %d, %s" % (message, computed, recovered, verdict))


if __name__ == "__main__":
    main(sys.argv[1:])
