import sys
ALPHABET="АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ""ABCDEFGHIJKLMNOPQRSTUVWXYZ""0123456789"
P=0x11;Q=0x13;E=0x2b;H0=0x64
def letter_code(symbol):
    position=ALPHABET.find(symbol.upper());return position+0x1
def quad_hash(text,modulus,start):
    value=start%modulus
    for symbol in text:
        code=letter_code(symbol)
        if code>0x0:value=(value+code)**0x2%modulus
    return value
def fast_exp(base,power,modulus):
    result=0x1%modulus;base=base%modulus
    while power>0x0:
        if power%0x2==0x1:result=result*base%modulus
        base=base*base%modulus;power=power//0x2
    return result
def inverse(value,modulus):
    old_r,r=modulus,value%modulus;old_y,y=0x0,0x1
    while r!=0x0:
        q=old_r//r;old_r,r=r,old_r-q*r;old_y,y=y,old_y-q*y
    if old_r!=0x1:raise ValueError("e and phi")
    return old_y%modulus
def make_keys(p,q,e):
    r=p*q;phi=(p-0x1)*(q-0x1);d=inverse(e,phi);return e,d,r
def sign(text,d,r):
    return fast_exp(quad_hash(text,r,H0),d,r)
def verify(text,signature,e,r):
    computed=quad_hash(text,r,H0);recovered=fast_exp(signature,e,r);return computed,recovered,computed==recovered
def main(args):
    e,d,r=make_keys(P,Q,E)
    if len(args)==0x2 and args[0]=="sign":print(sign(args[0x1],d,r));return
    print("Keys: p = %d, q = %d, r = %d, e = %d, d = %d"%(P,Q,r,e,d))
    text="БГУИР";signature=sign(text,d,r)
    print("h(%s) = %d, S = %d"%(text,quad_hash(text,r,H0),signature))
    for message in(text,"БРУИР"):
        computed,recovered,valid=verify(message,signature,e,r)
        verdict="VALID"if valid else"INVALID"
        print("%s: m' = %d, m = %d, %s"%(message,computed,recovered,verdict))
if __name__=="__main__":main(sys.argv[0x1:])
