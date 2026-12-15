"""RSA digital signature from lab 3 as one standalone file.

This is the program that lab 6 obfuscates. It repeats lab3/hashing.py,
lab3/signature.py and the needed part of helpers/numtheory.py without imports
from the project, so every obfuscated copy can be run on its own:

    python3 ecp_original.py                 # the example from the lab manual
    python3 ecp_original.py sign БГУИР      # signature with the default keys

Signing:       m = h(M),  S = m^d mod r
Verification:  m = S^e mod r,  m' = h(M'),  valid if m = m'
Hash:          H_i = (H_{i-1} + m_i)^2 mod r,  H_0 = 100
"""

import sys

# Letter codes from the manual: А = 1, Б = 2, ..., Я = 33, then Latin letters and digits
ALPHABET = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ" + "0123456789"

# Keys and hash start value of the manual's example
P = 17
Q = 19
E = 43
H0 = 100


def letter_code(symbol):
    """Code of a symbol, 0 for spaces and punctuation (they are skipped)."""
    position = ALPHABET.find(symbol.upper())
    return position + 1


def quad_hash(text, modulus, start):
    """Quadratic hash H_i = (H_{i-1} + m_i)^2 mod n over the coded symbols."""
    value = start % modulus
    for symbol in text:
        code = letter_code(symbol)
        if code > 0:
            value = (value + code) ** 2 % modulus
    return value


def fast_exp(base, power, modulus):
    """base^power mod modulus by repeated squaring (right-to-left binary method)."""
    result = 1 % modulus
    base = base % modulus
    while power > 0:
        if power % 2 == 1:
            result = result * base % modulus
        base = base * base % modulus
        power = power // 2
    return result


def inverse(value, modulus):
    """Inverse of value modulo modulus by the extended Euclidean algorithm."""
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
    """Key pair: public Ko = (e, r), secret Kc = (d, r)."""
    r = p * q
    phi = (p - 1) * (q - 1)
    d = inverse(e, phi)
    return e, d, r


def sign(text, d, r):
    """S = h(M)^d mod r."""
    return fast_exp(quad_hash(text, r, H0), d, r)


def verify(text, signature, e, r):
    """Returns (m', m, valid): hash of the text, hash recovered from S, verdict."""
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
