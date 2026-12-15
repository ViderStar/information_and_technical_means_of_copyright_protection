"""All three obfuscation methods applied to the signature program at once.

This is the final variant of lab 6: lexical obfuscation (comments removed,
numbers in hexadecimal, strings as \\u escapes), identifier obfuscation (every
name is a meaningless token) and control-flow flattening of the exponentiation
(a `while True` dispatcher over the states of f03). The program still prints the
same result as ecp_original.py.
"""
import sys
s00="АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ""ABCDEFGHIJKLMNOPQRSTUVWXYZ""0123456789"
v01=0x11;v02=0x13;v03=0x2b;v04=0x64
def f01(a0):
    a1=s00.find(a0.upper());return a1+0x1
def f02(a0,a1,a2):
    v0=a2%a1
    for a3 in a0:
        v1=f01(a3)
        if v1>0x0:v0=(v0+v1)**0x2%a1
    return v0
def f03(a0,a1,a2):
    v0=0x1%a2;a0=a0%a2;st=0x29
    while True:
        if st==0x29:st=0xc if a1>0x0 else 0x49
        elif st==0xc:st=0x39 if a1%0x2==0x1 else 0x1a
        elif st==0x39:v0=v0*a0%a2;st=0x1a
        elif st==0x1a:a0=a0*a0%a2;a1=a1//0x2;st=0x29
        elif st==0x49:return v0
def f04(a0,a1):
    v0,v1=a1,a0%a1;v2,v3=0x0,0x1
    while v1!=0x0:
        v4=v0//v1;v0,v1=v1,v0-v4*v1;v2,v3=v3,v2-v4*v3
    if v0!=0x1:raise ValueError("err")
    return v2%a1
def f05(a0,a1,a2):
    v0=a0*a1;v1=(a0-0x1)*(a1-0x1);v2=f04(a2,v1);return a2,v2,v0
def f06(a0,a1,a2):
    return f03(f02(a0,a2,v04),a1,a2)
def f07(a0,a1,a2,a3):
    v0=f02(a0,a3,v04);v1=f03(a1,a2,a3);return v0,v1,v0==v1
def f08(a0):
    v0,v1,v2=f05(v01,v02,v03)
    if len(a0)==0x2 and a0[0x0]=="sign":print(f06(a0[0x1],v1,v2));return
    print("Keys: p = %d, q = %d, r = %d, e = %d, d = %d"%(v01,v02,v2,v0,v1))
    v3="БГУИР";v4=f06(v3,v1,v2)
    print("h(%s) = %d, S = %d"%(v3,f02(v3,v2,v04),v4))
    for v5 in(v3,"БРУИР"):
        v6,v7,v8=f07(v5,v4,v0,v2)
        v9="VALID"if v8 else"INVALID"
        print("%s: m' = %d, m = %d, %s"%(v5,v6,v7,v9))
if __name__=="__main__":f08(sys.argv[0x1:])
