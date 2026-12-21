"""Local clipboard heuristics. No network calls or content logging."""
import re

SECRET=re.compile(
    r"(?i)(?:验证码|校验码|动态码|一次性密码|verification code|one.time (?:code|password)|\botp\b)"
    r"[^\d\n]{0,24}\d{4,8}(?!\d)|(?<!\d)\d{4,8}[^\d\n]{0,24}(?:验证码|校验码|verification code|\botp\b)"
    r"|(?:password|passwd|密码|api[_ -]?key|access[_ -]?token|client_secret)[\"']?\s*[:=：]\s*\S+"
    r"|(?:bearer\s+|sk-|gh[pousr]_|github_pat_)[a-z0-9_.\-]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)

PAIR_SECRET=re.compile(r"""(?i)["']?(?:token|encryption)["']?\s*[:=]\s*["']?[0-9a-f]{64}(?![0-9a-f])""")

def pairing_secret(text, pair=None):
    if pair and any(pair.get(k) and pair[k] in text for k in ("token","encryption")):
        return True
    return bool(PAIR_SECRET.search(text))

def sensitive(text):
    return bool(SECRET.search(text))

def classify(text):
    value=text.strip()
    if not value or len(value)>4096:return ""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):return ""
    if re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",value):return "邮箱"
    if re.fullmatch(r"\+?\d[() \d-]{5,22}\d",value) and 8<=sum(c.isdigit() for c in value)<=15:return "电话"
    if re.fullmatch(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{5})?",value):return "色值"
    if re.match(r"^(?:[A-Za-z]:[\\/]|\\\\[^\\]+\\)",value):return "路径"
    return ""
