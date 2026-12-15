"""The same signature program after identifier obfuscation.

Every function and variable is renamed to a meaningless token, so the names no
longer tell what the code does. The structure, the literals and the control flow
are exactly those of ecp_original.py; only the identifiers changed:

    letter_code -> f01   quad_hash -> f02   fast_exp -> f03   inverse -> f04
    make_keys   -> f05   sign      -> f06   verify   -> f07   main    -> f08

Running it prints the same result as the original.
"""

import sys

s00 = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ" + "0123456789"

v01 = 17
v02 = 19
v03 = 43
v04 = 100


def f01(a0):
    a1 = s00.find(a0.upper())
    return a1 + 1


def f02(a0, a1, a2):
    v0 = a2 % a1
    for a3 in a0:
        v1 = f01(a3)
        if v1 > 0:
            v0 = (v0 + v1) ** 2 % a1
    return v0


def f03(a0, a1, a2):
    v0 = 1 % a2
    a0 = a0 % a2
    while a1 > 0:
        if a1 % 2 == 1:
            v0 = v0 * a0 % a2
        a0 = a0 * a0 % a2
        a1 = a1 // 2
    return v0


def f04(a0, a1):
    v0, v1 = a1, a0 % a1
    v2, v3 = 0, 1
    while v1 != 0:
        v4 = v0 // v1
        v0, v1 = v1, v0 - v4 * v1
        v2, v3 = v3, v2 - v4 * v3
    if v0 != 1:
        raise ValueError("e and phi(r) are not coprime")
    return v2 % a1


def f05(a0, a1, a2):
    v0 = a0 * a1
    v1 = (a0 - 1) * (a1 - 1)
    v2 = f04(a2, v1)
    return a2, v2, v0


def f06(a0, a1, a2):
    return f03(f02(a0, a2, v04), a1, a2)


def f07(a0, a1, a2, a3):
    v0 = f02(a0, a3, v04)
    v1 = f03(a1, a2, a3)
    return v0, v1, v0 == v1


def f08(a0):
    v0, v1, v2 = f05(v01, v02, v03)
    if len(a0) == 2 and a0[0] == "sign":
        print(f06(a0[1], v1, v2))
        return
    print("Keys: p = %d, q = %d, r = %d, e = %d, d = %d" % (v01, v02, v2, v0, v1))
    v3 = "БГУИР"
    v4 = f06(v3, v1, v2)
    print("h(%s) = %d, S = %d" % (v3, f02(v3, v2, v04), v4))
    for v5 in (v3, "БРУИР"):
        v6, v7, v8 = f07(v5, v4, v0, v2)
        v9 = "VALID" if v8 else "INVALID"
        print("%s: m' = %d, m = %d, %s" % (v5, v6, v7, v9))


if __name__ == "__main__":
    f08(sys.argv[1:])
