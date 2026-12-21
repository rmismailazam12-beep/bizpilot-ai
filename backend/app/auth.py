"""Local, intentionally public demo credentials; do not deploy."""
import hashlib
import hmac
import secrets
import time
from .database import transaction

DEMO_ACCOUNTS=(
    ("owner@northline.example","Northline Owner","NorthlineDemo7!",1,"owner"),
    ("employee@northline.example","Northline Employee","EmployeeDemo7!",1,"employee"),
    ("owner@harbor.example","Harbor Owner","HarborDemo7!",2,"owner"),
    ("employee@harbor.example","Harbor Employee","HarborEmployee7!",2,"employee"),
)
SESSION_SECONDS=8*60*60
COOKIE_NAME="bizpilot_day7_session"

def derive(password,salt):
    # OWASP scrypt alternative parameters: N=2^15, r=8, p=3.
    return hashlib.scrypt(password.encode("utf-8"),salt=salt,n=2**15,r=8,p=3,dklen=32,maxmem=64*1024*1024)

def hash_password(password):
    salt=secrets.token_bytes(16)
    return "scrypt$32768$8$3$"+salt.hex()+"$"+derive(password,salt).hex()

def verify_password(password,encoded):
    try:
        name,n,r,p,salt,digest=encoded.split("$")
        if (name,n,r,p)!=("scrypt","32768","8","3"):
            return False
        return hmac.compare_digest(derive(password,bytes.fromhex(salt)),bytes.fromhex(digest))
    except (ValueError,TypeError):
        return False

def digest_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

IDENTITY_SQL="""SELECT u.id "userId",u.email,u.name,m.business_id "businessId",
    b.name "businessName",m.role FROM users u JOIN memberships m ON m.user_id=u.id
    JOIN businesses b ON b.id=m.business_id WHERE u.active=1 AND m.active=1"""

def authenticate(path,email,password,old_token=None):
    email=email.strip().lower()
    with transaction(path) as con:
        row=con.execute("SELECT id,password_hash FROM users WHERE email=? AND active=1",(email,)).fetchone()
    # Perform comparable work even for unknown accounts. No raw password stored in tables.
    if not row:
        derive(password,b"bizpilot-demo-v7")
        return None
    if not verify_password(password,row["password_hash"]):
        return None
    now=int(time.time())
    token=secrets.token_urlsafe(32)
    with transaction(path,write=True) as con:
        identity=con.execute(IDENTITY_SQL+" AND u.id=?",(row["id"],)).fetchone()
        if not identity:
            return None
        con.execute("DELETE FROM sessions WHERE expires_at<=?",(now,))
        if old_token:
            con.execute("DELETE FROM sessions WHERE token_hash=?",(digest_token(old_token),))
        con.execute("INSERT INTO sessions VALUES (?,?,?)",(digest_token(token),row["id"],now+SESSION_SECONDS))
        return token,dict(identity)

def session_identity(path,token):
    if not token or len(token)>200:
        return None
    with transaction(path) as con:
        row=con.execute(IDENTITY_SQL+""" AND EXISTS (SELECT 1 FROM sessions s
            WHERE s.user_id=u.id AND s.token_hash=? AND s.expires_at>?)""",
            (digest_token(token),int(time.time()))).fetchone()
        return dict(row) if row else None

def revoke_session(path,token):
    if token and len(token)<=200:
        with transaction(path,write=True) as con:
            con.execute("DELETE FROM sessions WHERE token_hash=?",(digest_token(token),))
