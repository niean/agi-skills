---
name: aliyun-oss
description: Upload files to Alibaba Cloud OSS via STS temporary credentials and return a signed download URL. No SDK required — pure curl + Python.
version: 5
author: niean
license: MIT
tags: [aliyun, oss, cloud-storage, upload, curl, sts]
trigger: upload file to OSS, Alibaba Cloud object storage, aliyun bucket, OSS REST API, STS temporary credentials
---

# Alibaba Cloud OSS — Upload & Signed URL via STS

Upload files to Alibaba Cloud OSS and return a temporary signed download URL. Uses STS temporary credentials for security — no long-lived AK/SK exposed in URLs.

## Prerequisites

- An Alibaba Cloud RAM sub-account with `sts:AssumeRole` permission (scoped to a specific role ARN)
- A RAM role with OSS `GetObject` / `PutObject` policy on the target bucket/prefix
- `curl` and `python3` available

## Environment Variables

```
OSS_USER_AK=<access_key_id>          # RAM sub-account AK
OSS_USER_SK=<access_key_secret>      # RAM sub-account SK
OSS_ROLE_ARN=<ram_role_arn>           # e.g. acs:ram::1234567890:role/myrole
OSS_BUCKET_NAME=<bucket>             # e.g. common-transfer
OSS_BUCKET_PATH=<prefix>             # e.g. hermes (object key prefix)
OSS_REGION=<region>                   # e.g. oss-cn-beijing (optional, default: oss-cn-beijing)
```

**Permission model**: The sub-account only needs `sts:AssumeRole` on the specific role ARN — it does NOT need direct OSS permissions. The RAM role carries the actual OSS read/write policy. Scope the STS permission via custom policy, not the broad `AliyunSTSAssumeRoleAccess` system policy.

## Standard Flow: Upload + Return Download URL

Complete Python script: STS AssumeRole → Upload → Generate signed URL → print.

```python
import hmac, hashlib, base64, time, urllib.parse, uuid, json, os, subprocess

# Read env vars
AK = os.environ["OSS_USER_AK"]
SK = os.environ["OSS_USER_SK"]
ROLE_ARN = os.environ["OSS_ROLE_ARN"]
BUCKET = os.environ["OSS_BUCKET_NAME"]
BUCKET_PATH = os.environ.get("OSS_BUCKET_PATH", "")
REGION = os.environ.get("OSS_REGION", "oss-cn-beijing")

OBJECT = f"{BUCKET_PATH}/filename.jpg"  # adjust filename
FILE = "/path/to/local/file.jpg"         # adjust path
CONTENT_TYPE = "image/jpeg"              # match actual file type

def pe(s): return urllib.parse.quote(str(s), safe='')

def curl(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=15)
    return r.stdout

# 1. STS AssumeRole → temp credentials
params = {
    'Action': 'AssumeRole', 'RoleArn': ROLE_ARN, 'RoleSessionName': 'agent-oss',
    'DurationSeconds': '3600', 'Format': 'JSON', 'Version': '2015-04-01',
    'AccessKeyId': AK, 'SignatureMethod': 'HMAC-SHA1', 'SignatureVersion': '1.0',
    'SignatureNonce': str(uuid.uuid4()),
    'Timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
}
sp = sorted(params.items())
q = '&'.join(f'{pe(k)}={pe(v)}' for k, v in sp)
s2s = f"GET&{pe('/')}&{pe(q)}"
sig = base64.b64encode(hmac.new((SK+'&').encode(), s2s.encode(), hashlib.sha1).digest()).decode()
resp = curl(f'curl -s "https://sts.aliyuncs.com/?{q}&Signature={pe(sig)}"')
creds = json.loads(resp)['Credentials']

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
result = curl(cmd)
print(f"Upload: {result}")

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

# 4. Verify and output
verify = curl(f'curl -s -o /dev/null -w "%{{http_code}}" "{url}"')
print(f"Verify: HTTP {verify}")
print(url)
```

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
- **Download only, no preview**: without a custom domain bound, OSS forces `Content-Disposition: attachment`. Browser inline preview requires a custom domain or CDN. This is an OSS platform limitation.
- **Never set public-read**: always use STS signed URLs for security.
- **STS AssumeRole scope**: sub-account's STS permission must be scoped to the specific role ARN via custom policy, not the broad `AliyunSTSAssumeRoleAccess` system policy.
- **RAM role Resource path**: `acs:oss:*:*:bucket/prefix/*` — do NOT put `oss-` in the region field.
- **Discover region**: if unknown, try PutObject to each region. `NoSuchBucket` = wrong region, `AccessDenied` = found it.

## References

- `references/known-buckets.md` — bucket registry template.
