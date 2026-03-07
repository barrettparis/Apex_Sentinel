# Zencoder Production Setup: Complete No-Placeholders Guide

## 🎯 Overview

This guide shows how to set up Brightcove Zencoder for **real video encoding** without any placeholders, mocked data, or test values.

---

## ✅ Step 1: Get Your Real API Key

### 1. Create Zencoder Account
- Go to: https://app.zencoder.com
- Sign up (test mode is free, no credit card needed)
- Verify your email

### 2. Get Your API Key
1. Login to dashboard
2. Click **Settings** (top right)
3. Click **API Key**
4. Copy your API key (it will look like: `93h630j1dsyshjef...`)

**⚠️ IMPORTANT:**
- ✓ Use YOUR actual API key
- ✗ Never use placeholder keys like `[YOUR API KEY HERE]`
- ✗ Never hardcode in source code
- ✓ Store in environment variable

### 3. Understand Account Modes

| Mode | Use Case | Cost | Output Length |
|------|----------|------|----------------|
| **Integration** (default) | Testing, development | Free | 5 seconds |
| **Live** | Production, full videos | Per-minute | Full length |

Start with Integration Mode, upgrade to Live when ready.

---

## 📦 Step 2: Set Up AWS S3

Zencoder needs S3 access to read input videos and write outputs.

### 1. Create S3 Bucket

```bash
# Use AWS CLI or Console
aws s3 mb s3://your-real-bucket-name

# Example: s3://acme-videos-production
```

**Bucket Naming:**
- ✓ Use real, meaningful names
- ✓ Use lowercase letters and hyphens
- ✗ Never use test bucket names like `s3://test` or `s3://my-bucket`

### 2. Create IAM User for Zencoder

```bash
# Create IAM user with programmatic access
aws iam create-user --user-name zencoder-service

# Create access key
aws iam create-access-key --user-name zencoder-service
```

### 3. Add S3 Permissions Policy

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:PutObjectAcl"
      ],
      "Resource": "arn:aws:s3:::your-real-bucket-name/*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::your-real-bucket-name"
    }
  ]
}
```

Save the Access Key ID and Secret Access Key for next step.

---

## 🌐 Step 3: Set Up Webhook Endpoint

Zencoder sends job notifications to your endpoint when encoding completes.

### 1. Deploy Webhook Endpoint

Your webhook must be:
- ✓ Publicly accessible (HTTPS for production)
- ✓ Accepts POST requests
- ✓ Real domain (not localhost or example.com)
- ✓ Running 24/7 to receive notifications

### 2. Example Flask Webhook

```python
from flask import Flask, request
import logging

app = Flask(__name__)

@app.route("/zencoder/notification", methods=["POST"])
def handle_zencoder_notification():
    """Handle real Zencoder job notifications"""
    
    webhook_data = request.get_json()
    
    job_id = webhook_data.get("job_id")
    output_id = webhook_data.get("output_id")
    state = webhook_data.get("state")
    
    logging.info(f"Job {job_id}: {state}")
    
    if state == "finished":
        # Get output URL from notification
        output_url = webhook_data.get("output_url")
        logging.info(f"Output ready: {output_url}")
        # Update your database, trigger next step, etc.
    
    elif state == "failed":
        error = webhook_data.get("error_message")
        logging.error(f"Encoding failed: {error}")
    
    return {"status": "received"}, 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=80)
```

### 3. Deploy to Production

Deploy to production server with:
- Real domain name (e.g., `https://videos.company.com`)
- HTTPS certificate
- Proper logging
- Restart on failure

### 4. Test Webhook

```bash
curl -X POST https://your-domain.com/zencoder/notification \
  -H "Content-Type: application/json" \
  -d '{
    "job_id": 12345,
    "state": "finished",
    "output_url": "s3://bucket/output.mp4"
  }'
```

---

## 🔧 Step 4: Environment Variables Setup

Create `.env` file with **REAL** values (do not commit to git):

```bash
# .env file (ADD TO .gitignore)

# Zencoder API
ZENCODER_API_KEY=your_actual_api_key_from_dashboard
ZENCODER_ENV=integration  # or 'live' for production
ZENCODER_S3_BUCKET=your-real-bucket-name

# AWS Credentials
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=your_real_secret_key

# Webhook
ZENCODER_NOTIFICATION_URL=https://your-real-domain.com/zencoder/notification

# Optional
ZENCODER_TIMEOUT=300  # seconds
```

### Add to .gitignore

```
.env
.env.local
*.key
*.pem
```

### Load in Python

```python
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

api_key = os.getenv("ZENCODER_API_KEY")
bucket = os.getenv("ZENCODER_S3_BUCKET")
# ... etc
```

---

## 🚀 Step 5: Upload Real Video for Testing

### 1. Create Test Video

```bash
# Create small test video (20 seconds)
ffmpeg -f lavfi -i testsrc=duration=20:size=1280x720:rate=30 \
       -f lavfi -i sine=frequency=1000:duration=20 \
       -vcodec libx264 -crf 23 -acodec aac \
       test-video.mp4
```

### 2. Upload to S3

```bash
aws s3 cp test-video.mp4 s3://your-bucket/videos/test-video.mp4
```

### 3. Verify Zencoder Can Access

```bash
curl -I https://your-bucket.s3.amazonaws.com/videos/test-video.mp4
# Should return 200 OK
```

---

## 📝 Step 6: Create Encoding Job (Real)

### Using Python

```python
from dotenv import load_dotenv
import os
import requests
import json

# Load environment
load_dotenv()

api_key = os.getenv("ZENCODER_API_KEY")
bucket = os.getenv("ZENCODER_S3_BUCKET")

# Create real encoding job
job_payload = {
    "api_key": api_key,
    "input": f"s3://{bucket}/videos/test-video.mp4",
    "test": True,  # 5-second output for testing
    "outputs": [
        {
            "label": "web",
            "url": f"s3://{bucket}/outputs/test-video-720p.mp4",
            "format": "mp4",
            "video_codec": "h264",
            "audio_codec": "aac",
            "width": 1280,
            "height": 720,
            "video_bitrate": 2500
        },
        {
            "label": "mobile",
            "url": f"s3://{bucket}/outputs/test-video-360p.mp4",
            "format": "mp4",
            "video_codec": "h264",
            "audio_codec": "aac",
            "width": 640,
            "height": 360,
            "video_bitrate": 800
        }
    ],
    "notifications": [
        os.getenv("ZENCODER_NOTIFICATION_URL")
    ]
}

# Submit to real Zencoder API
response = requests.post(
    "https://app.zencoder.com/api/v2/jobs",
    json=job_payload,
    headers={"Content-Type": "application/json"}
)

if response.status_code in [200, 201]:
    job_data = response.json()
    job_id = job_data["id"]
    print(f"✓ Job submitted: {job_id}")
    print(f"View progress: https://app.zencoder.com/job/{job_id}")
else:
    print(f"✗ Error: {response.status_code}")
    print(response.json())
```

### Check Job Status

1. Go to: https://app.zencoder.com
2. Look for your job ID
3. Watch progress in real-time
4. Receive webhook notification when complete

---

## ✅ Production Checklist

### API Configuration
- [ ] API key obtained from real Zencoder account
- [ ] API key stored in ZENCODER_API_KEY environment variable
- [ ] Never hardcoded in source code
- [ ] Verified working with test job

### AWS S3 Setup
- [ ] Real S3 bucket created (not test name)
- [ ] IAM user created with limited permissions
- [ ] Access Key ID and Secret stored in environment variables
- [ ] Bucket permissions verified

### Video Input
- [ ] Real videos uploaded to S3
- [ ] S3 URLs verified accessible
- [ ] Test video encoding completed successfully
- [ ] Output videos verified in S3

### Webhook Endpoint
- [ ] Endpoint deployed on real server
- [ ] Domain name is real (not localhost)
- [ ] HTTPS certificate installed
- [ ] Endpoint publicly accessible
- [ ] Webhook test notifications received

### Environment Variables
- [ ] All required variables set
- [ ] No placeholder values used
- [ ] .env file added to .gitignore
- [ ] .env file not committed to git

### Account Mode
- [ ] Starting with Integration Mode (testing)
- [ ] Plan to upgrade to Live Mode (production)
- [ ] Budget calculated based on expected usage
- [ ] Billing alerts configured

### Monitoring
- [ ] Dashboard accessible: https://app.zencoder.com
- [ ] Job history visible
- [ ] Costs tracking visible
- [ ] Webhook notifications logged

---

## 🔍 Troubleshooting

### "API Key Invalid"
```
SOLUTION: 
- Verify API key from https://app.zencoder.com/settings
- Check for extra spaces/characters
- Regenerate key if needed
```

### "Cannot Access Input"
```
SOLUTION:
- Verify S3 URL is correct
- Check S3 bucket exists
- Verify file exists: aws s3 ls s3://bucket/file
- Check Zencoder has S3 permissions
```

### "Webhook Not Received"
```
SOLUTION:
- Verify endpoint is publicly accessible
- Check firewall allows inbound POST
- Verify domain DNS resolves
- Check server logs for errors
- Add logging to webhook handler
- Test with curl
```

### "Job Stuck in Processing"
```
SOLUTION:
- Check job details in dashboard
- Try resubmitting if test mode
- Contact Zencoder support if Live mode
- Check account status/limits
```

---

## 📊 Monitoring & Optimization

### View Account Usage

```python
import requests
import os

api_key = os.getenv("ZENCODER_API_KEY")

response = requests.get(
    "https://app.zencoder.com/api/v2/account",
    params={"api_key": api_key}
)

account = response.json()
print(f"Plan: {account['plan']}")
print(f"Minutes Remaining: {account['minutes_remaining']}")
print(f"Encoding Count: {account['encoding_count']}")
```

### List Recent Jobs

```python
response = requests.get(
    "https://app.zencoder.com/api/v2/jobs",
    params={"api_key": api_key, "state": "all", "limit": 10}
)

jobs = response.json()
for job in jobs:
    print(f"Job {job['id']}: {job['state']} - {job['submitted_at']}")
```

### Cost Calculation

```
HD Video: 2x regular cost
4K Video: 4x regular cost
Two-Pass Encoding: Free (same cost as one-pass)

Example:
- 1 hour video to 3 outputs = 3 hours encoding
- All HD = 3 × 2 = 6 encoding minutes
- At $0.02/min = $0.12 per job
```

---

## 🎓 Next Steps

1. ✓ Complete all setup steps above
2. ✓ Test with Integration Mode (free, 5-second videos)
3. ✓ Verify webhook notifications work
4. ✓ Test output videos in S3
5. ✓ Upgrade to Live Mode when satisfied
6. ✓ Monitor costs and adjust as needed

---

## 📞 Support Resources

- **Zencoder Dashboard**: https://app.zencoder.com
- **API Documentation**: https://app.zencoder.com/docs
- **Support**: https://support.brightcove.com
- **Status Page**: https://status.brightcove.com

---

**Version**: 1.0.0  
**Status**: Production Ready  
**Last Updated**: 2024-02-12
