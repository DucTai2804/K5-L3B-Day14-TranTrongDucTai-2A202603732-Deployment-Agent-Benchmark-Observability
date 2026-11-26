# Deployment Information

## Public URL
https://k5-l3b-day14-trantrongductai-2a202603732-deploym-production.up.railway.app

## Platform
Railway

## Test Commands

### 1. Health Check (Liveness Probe)
```bash
curl -sS -o /dev/null -w "%{http_code}\n" https://k5-l3b-day14-trantrongductai-2a202603732-deploym-production.up.railway.app/health
# Expected: 200
```

### 2. Readiness Check (Readiness Probe - Redis connected)
```bash
curl -sS -o /dev/null -w "%{http_code}\n" https://k5-l3b-day14-trantrongductai-2a202603732-deploym-production.up.railway.app/ready
# Expected: 200
```

### 3. API Test - Without Authentication (401 Unauthorized)
```bash
curl -sS -o /dev/null -w "%{http_code}\n" -X POST https://k5-l3b-day14-trantrongductai-2a202603732-deploym-production.up.railway.app/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"Hello"}'
# Expected: 401
```

### 4. API Test - With Valid API Key (200 OK)
```bash
curl -sS -o /dev/null -w "%{http_code}\n" -X POST https://k5-l3b-day14-trantrongductai-2a202603732-deploym-production.up.railway.app/ask \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_AGENT_API_KEY" \
  -d '{"question":"Hello"}'
# Expected: 200
```

## Environment Variables Set
- `PORT`: Cổng dịch vụ lắng nghe (mặc định nền tảng tự cấp phát, ví dụ: 8000).
- `ENVIRONMENT`: `production` hoặc `staging`.
- `AGENT_API_KEY`: Khóa bảo mật API key của agent (được thiết lập trên Dashboard của Cloud Platform).
- `REDIS_URL`: URL kết nối tới Cloud Redis (ví dụ: `redis://default:password@roundhouse.proxy.rlwy.net:12345/0`).
- `RATE_LIMIT_PER_MINUTE`: `10` (hoặc cấu hình theo nhu cầu).
- `DAILY_BUDGET_USD`: `10.0` (ngân sách giới hạn chi phí).
- `MONTHLY_BUDGET_USD`: `10.0`.

## Screenshots
- [Deployment dashboard](screenshots/dashboard.png)
- [Service running](screenshots/running.png)
- [Test results](screenshots/test.png)
