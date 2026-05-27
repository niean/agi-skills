# Known OSS Buckets

Template for registering OSS buckets used by this skill.

## Example Entry

```
## my-bucket
- **Region**: oss-cn-beijing
- **Endpoint**: my-bucket.oss-cn-beijing.aliyuncs.com
- **Usage**: <describe purpose>
- **Env vars**: OSS_BUCKET_NAME, OSS_BUCKET_PATH, OSS_USER_AK, OSS_USER_SK, OSS_ROLE_ARN
- **STS role**: <role_name> — <policy scope>
- **Path convention**: files go under <prefix>/
- **Custom domain**: bound / NOT bound
```
