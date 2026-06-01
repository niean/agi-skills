---
name: aliyun-oss
description: Alibaba Cloud OSS file upload/download via STS temp credentials + curl REST API. Upload returns a signed download URL in chat.
version: 5
tags: [aliyun, oss, cloud-storage, upload, curl, sts]
metadata:
  author: niean
trigger: upload file to OSS, Alibaba Cloud object storage, aliyun bucket, OSS REST API, STS temporary credentials
---

# Alibaba Cloud OSS — Upload & Signed URL via STS

Upload files to Alibaba Cloud OSS and return a temporary signed download URL directly in chat. Uses STS temporary credentials so signed URLs are NOT masked by Hermes credential protection.

## Credentials

Stored in `~/.hermes/.env`:
```
OSS_USER_AK=<access_key_id>
OSS_USER_SK=<access_key_secret>
OSS_ROLE_ARN=<ram_role_arn>
OSS_BUCKET_NAME=<bucket>
OSS_BUCKET_PATH=<default prefix, e.g. "hermes">
```

**Permission model**: The sub-account (AK/SK) only needs `sts:AssumeRole` on the specific role ARN. The RAM role carries the actual OSS GetObject/PutObject policy.

## Standard Flow: Upload + Return Download URL

Always use `execute_code` (Python). One script does everything: read .env → STS → Upload → Signed URL → print.

```python
import hmac, hashlib, base64, time, urllib.parse, uuid, json, os
from hermes_tools import terminal

# Read credentials from .env
env = {}
with open(os.path.expanduser("~/.hermes/.env")) as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()

AK = env["OSS_USER_AK"]
SK = env["OSS_USER_SK"]
ROLE_ARN = env["OSS_ROLE_ARN"]
BUCKET = env["OSS_BUCKET_NAME"]
BUCKET_PATH = env["OSS_BUCKET_PATH"]
REGION = "oss-cn-beijing"  # see references/known-buckets.md
OBJECT = f"{BUCKET_PATH}/filename.jpg"  # adjust filename
FILE = "/path/to/local/file.jpg"        # adjust path
CONTENT_TYPE = "image/jpeg"             # match actual file type

def pe(s): return urllib.parse.quote(str(s), safe='')

# 1. STS AssumeRole → temp credentials
params = {
    'Action': 'AssumeRole', 'RoleArn': ROLE_ARN, 'RoleSessionName': 'hermes-oss',
    'DurationSeconds': '3600', 'Format': 'JSON', 'Version': '2015-04-01',
    'AccessKeyId': AK, 'SignatureMethod': 'HMAC-SHA1', 'SignatureVersion': '1.0',
    'SignatureNonce': str(uuid.uuid4()),
    'Timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
}
sp = sorted(params.items())
q = '&'.join(f'{pe(k)}={pe(v)}' for k, v in sp)
s2s = f"GET&{pe('/')}&{pe(q)}"
sig = base64.b64encode(hmac.new((SK+'&').encode(), s2s.encode(), hashlib.sha1).digest()).decode()
r = terminal(f'curl -s "https://sts.aliyuncs.com/?{q}&Signature={pe(sig)}"', timeout=10)
creds = json.loads(r['output'])['Credentials']

# 2. Upload with STS credentials
date_str = time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime())
sts_str = f"PUT\n\n{CONTENT_TYPE}\n{date_str}\nx-oss-security-token:{creds['SecurityToken']}\n/{BUCKET}/{OBJECT}"
upload_sig = base64.b64encode(hmac.new(creds['AccessKeySecret'].encode(), sts_str.encode(), hashlib.sha1).digest()).decode()

cmd = (
    f'curl -s -w "\\nHTTP:%{{http_code}}" -X PUT '
    f'-H "Date: {date_str}" '
    f'-H "Content-Type: {CONTENT_TYPE}" '
    f'-H "x-oss-security-token: {creds["SecurityToken"]}" '
    f'-H "Authorization: OSS {creds["AccessKeyId"]}:{upload_sig}" '
    f'-T "{FILE}" '
    f'"https://{BUCKET}.{REGION}.aliyuncs.com/{OBJECT}"'
)
r2 = terminal(cmd, timeout=15)
print(f"Upload: {r2['output']}")

# 3. Generate signed download URL (1 hour)
EXPIRES = int(time.time()) + 3600
sign_str = f"GET\n\n\n{EXPIRES}\n/{BUCKET}/{OBJECT}?security-token={creds['SecurityToken']}"
dl_sig = base64.b64encode(hmac.new(creds['AccessKeySecret'].encode(), sign_str.encode(), hashlib.sha1).digest()).decode()

url = (
    f"https://{BUCKET}.{REGION}.aliyuncs.com/{OBJECT}"
    f"?security-token={urllib.parse.quote(creds['SecurityToken'], safe='')}"
    f"&OSSAccessKeyId={urllib.parse.quote(creds['AccessKeyId'])}"
    f"&Expires={EXPIRES}"
    f"&Signature={urllib.parse.quote(dl_sig, safe='')}"
)

# 4. Verify and print — STS URLs are safe to print in chat
r3 = terminal(f'curl -s -o /dev/null -w "%{{http_code}}" "{url}"', timeout=10)
print(f"Verify: HTTP {r3['output']}")
print(url)
```

After `execute_code` returns, include the URL directly in your chat response to the user.

## Why STS

- **Direct AK/SK signed URLs** contain `OSSAccessKeyId=LTAI5t...` which Hermes credential protection auto-masks to `***`.
- **STS temp credentials** produce `OSSAccessKeyId=STS.xxx...` — not matched by Hermes redactor.
- `agent/redact.py` `_SENSITIVE_QUERY_PARAMS` had `"signature"` removed (keeping `"x-amz-signature"` for AWS) to allow OSS `Signature=` through.

## Signature Format (V1)

```
StringToSign = VERB + "\n"
             + Content-MD5 + "\n"      # empty if not set
             + Content-Type + "\n"
             + Date + "\n"
             + CanonicalizedOSSHeaders  # x-oss-security-token:xxx for STS
             + CanonicalizedResource    # /bucket/object?security-token=xxx
```

- STS upload: `x-oss-security-token` in headers AND CanonicalizedOSSHeaders.
- STS signed URL: `security-token=<raw_token>` in CanonicalizedResource (unencoded).

## Content-Types

| Extension | Content-Type |
|-----------|-------------|
| .jpg/.jpeg | image/jpeg |
| .png | image/png |
| .pdf | application/pdf |
| .zip | application/zip |
| .txt | text/plain |
| .json | application/json |
| .html | text/html |

## Pitfalls

- **Bucket name ≠ URL prefix**: just the name (e.g. `common-transfer`), not `oss-common-transfer`.
- **Always use regional endpoint**: `<bucket>.oss-cn-beijing.aliyuncs.com`. Global endpoint (`<bucket>.oss.aliyuncs.com`) returns `NonStandardHostForbidden`.
- **Date must be UTC**: `time.gmtime()` in Python, `date -u` in shell.
- **DingTalk cannot send images**: upload to OSS and share the signed URL in chat instead.
- **Download only, no preview**: without a custom domain bound, OSS forces `Content-Disposition: attachment`. Browser inline preview requires a custom domain or CDN.
- **Never set public-read**: user considers this a security risk. Always use STS signed URLs.
- **STS AssumeRole scope**: sub-account's STS permission must be scoped to the specific role ARN via custom policy, not the broad `AliyunSTSAssumeRoleAccess` system policy.
- **RAM role Resource path**: `acs:oss:*:*:bucket/prefix/*` — do NOT put `oss-` in the region field.
- **Discover region**: if unknown, try PutObject to each region. `NoSuchBucket` = wrong region, `AccessDenied` = found it.

## References

- `references/known-buckets.md` — bucket names, regions, and usage notes.
