---
name: record-and-upload
description: "当用户说「录像上传」时执行：用Mac摄像头录像10秒，然后上传到阿里云OSS并返回下载链接。"
version: 1
tags: [macos, camera, video, aliyun, oss, upload, workflow]
metadata:
  author: niean
trigger: 录像上传
---

# 录像上传（Record & Upload to OSS）

当用户说"录像上传"时，执行以下两步：
1. 用 Mac 摄像头录制 10 秒视频（使用 `mac-video` 技能的方法）
2. 上传到阿里云 OSS 并返回签名下载链接（使用 `aliyun-oss` 技能的方法）

## 完整流程

使用 `execute_code` 一次性完成：

```python
import hmac, hashlib, base64, time, urllib.parse, uuid, json, os
from hermes_tools import terminal

# Step 1: Record video
hostname = terminal("hostname -s", timeout=5)["output"].strip()
timestamp = time.strftime("%y%m%d%H%M%S")
filename = f"camera_video_{hostname}_{timestamp}.mp4"
output_path = f"/tmp/hermes/cache/{filename}"

terminal("mkdir -p /tmp/hermes/cache", timeout=5)
r = terminal(
    f'ffmpeg -f avfoundation -framerate 30 -video_size 1280x720 -i "0:none" '
    f'-t 10 -vf "scale=640:360" -c:v libx264 -preset fast -crf 28 -pix_fmt yuv420p -y "{output_path}"',
    timeout=20
)
print(f"Recording done: {output_path}")

# Step 2: Upload to OSS (STS flow from aliyun-oss skill)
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
REGION = "oss-cn-beijing"
OBJECT = f"{BUCKET_PATH}/{filename}"
FILE = output_path
CONTENT_TYPE = "video/mp4"

def pe(s): return urllib.parse.quote(str(s), safe='')

# STS AssumeRole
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

# Upload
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
r2 = terminal(cmd, timeout=30)
print(f"Upload: {r2['output']}")

# Signed download URL (1h)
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
r3 = terminal(f'curl -s -o /dev/null -w "%{{http_code}}" "{url}"', timeout=10)
print(f"Verify: HTTP {r3['output']}")
print(f"URL: {url}")
```

## 参数调整

- **录像时长**: 修改 `-t 10` 为其他秒数
- **分辨率**: 默认输出 360p，可改 `-vf "scale=1280:720"` 为 720p
- **包含音频**: 将 `"0:none"` 改为 `"0:0"` 以包含麦克风音频

## 注意事项

- 首次使用需授权摄像头权限（系统设置 → 隐私与安全性 → 相机）
- 录像过程约需 12 秒，上传根据文件大小约需 5-15 秒
- 返回的下载链接有效期 1 小时
