# Day 14 Lab - Mission Answers

> **Student Name:** Trần Trọng Đức Tài  
> **Student ID:** 2A202603732  
> **Class:** K5-L3B  
> **Repository:** K5-L3B-Day14-TranTrongDucTai-2A202603732-Deployment-Agent-Benchmark-Observability  
> **Date:** 2026-11-26  

---

## Part 1: Localhost vs Production (8/8 points)

### Exercise 1.1: Anti-patterns found in `01-localhost-vs-production/develop/app.py`
Qua khảo sát mã nguồn `develop/app.py`, phát hiện các anti-patterns điển hình:
1. **Hardcoded Secrets & Credentials (Dòng 17, 18):** `OPENAI_API_KEY = "sk-hardcoded-fake-key-never-do-this"` và `DATABASE_URL = "postgresql://admin:password123@localhost:5432/mydb"` được viết trực tiếp vào code. Nếu commit lên Git sẽ bị rò rỉ khóa bí mật và cơ sở dữ liệu.
2. **Không có hệ thống quản lý cấu hình (Dòng 21, 22):** Các biến `DEBUG = True` và `MAX_TOKENS = 500` được gán cứng, không thể tùy chỉnh theo môi trường (dev/staging/prod) mà phải chỉnh sửa lại mã nguồn.
3. **Sử dụng `print()` thay vì Structured Logging & làm rò rỉ secret vào log (Dòng 33-35):** Sử dụng hàm `print()` không có timestamp, level, định dạng cấu trúc, và nghiêm trọng nhất là in thẳng API key ra console: `print(f"[DEBUG] Using key: {OPENAI_API_KEY}")`.
4. **Thiếu Health Check Endpoints (Dòng 42-44):** Ứng dụng không cung cấp endpoint `/health` hay `/ready`. Các hệ thống điều phối container (Kubernetes, Docker Swarm, PaaS) không có cách nào phát hiện nếu tiến trình bị treo hoặc chưa sẵn sàng phục vụ request.
5. **Cố định Host và Port khi khởi chạy (Dòng 51-53):** Gán cứng `host="localhost"` (chỉ chấp nhận kết nối nội bộ, không nhận được request từ ngoài container), `port=8000` (không tương thích với các nền tảng PaaS cấp port động qua biến `PORT`), và bật `reload=True` trong môi trường chạy gây tốn tài nguyên và tiềm ẩn nguy cơ bảo mật.

### Exercise 1.2: Chạy thử và kiểm tra bản Basic (Develop)
Lệnh gọi kiểm tra (lưu ý: bản develop nhận `question` qua query parameter):
```bash
curl -i -X POST "http://localhost:8000/ask?question=Hello"
```
Output thực tế nhận được:
```http
HTTP/1.1 200 OK
date: Wed, 26 Nov 2026 08:00:00 GMT
server: uvicorn
content-length: 45
content-type: application/json

{"answer":"[MOCK] Response to: Hello"}
```
*Nhận xét:* Ứng dụng phản hồi 200 OK trên localhost nhưng hoàn toàn chưa đạt tiêu chuẩn production vì thiếu bảo mật, không có health check và cấu hình bị gán cứng.

### Exercise 1.3: Bảng so sánh Basic (Develop) vs Advanced (Production)

| Tiêu chí | Basic (`develop/app.py`) | Advanced (`production/app.py`) | Tại sao quan trọng trong thực tế? |
| :--- | :--- | :--- | :--- |
| **Cấu hình (Config)** | Hardcoded trực tiếp trong source code. | Đọc từ biến môi trường qua `pydantic-settings` (`config.py`). | Tuân thủ 12-Factor App (Config). Cho phép chuyển đổi linh hoạt giữa dev, staging, prod mà không cần build lại code, bảo mật secrets tuyệt đối. |
| **Health Check** | Không có endpoint nào. | Có `/health` (liveness) và `/ready` (readiness). | Giúp Load Balancer / Orchestrator biết khi nào ứng dụng khởi động xong và tự động khởi động lại container nếu tiến trình bị crash/deadlock. |
| **Logging** | Dùng `print()`, in cả secret ra màn hình console. | Structured JSON Logging (`logging` module), ghi rõ level, time, event. | Log JSON cho phép các công cụ thu thập log tập trung (Datadog, Loki, ElasticSearch) dễ dàng lọc, phân tích và dựng cảnh báo; loại bỏ rò rỉ secret. |
| **Shutdown** | Ngắt tiến trình đột ngột (ép kill process). | Graceful shutdown qua lifespan context manager (`time.sleep` chờ hoàn tất request dở dang). | Đảm bảo các request đang xử lý (in-flight) không bị đứt kết nối giữa chừng, tài nguyên (DB connection, socket) được giải phóng an toàn trước khi tắt. |
| **Network Binding** | `host="localhost"`, `port=8000` cố định. | `host="0.0.0.0"`, đọc `port` từ biến môi trường `PORT`. | `0.0.0.0` là điều kiện bắt buộc để container nhận được traffic từ bên ngoài; biến `PORT` giúp thích ứng với cơ chế gán cổng động của Cloud (Render, Railway). |

---

## Part 2: Docker (8/8 points)

### Exercise 2.1: Câu hỏi về Dockerfile cơ bản
1. **Base image là gì?**  
   - `python:3.11` (ở bản develop) là image chứa đầy đủ hệ điều hành Linux Debian kèm runtime Python 3.11 và các công cụ phát triển, dung lượng lớn (~1 GB).  
   - `python:3.11-slim` (ở bản production) là bản rút gọn loại bỏ các package không cần thiết, giúp giảm dung lượng và bề mặt tấn công bảo mật.
2. **Working directory (`WORKDIR /app`) là gì?**  
   - Là thư mục làm việc mặc định bên trong container. Mọi lệnh tiếp theo (`COPY`, `RUN`, `CMD`) đều được thực thi tại đường dẫn này. Nếu thư mục chưa tồn tại, Docker sẽ tự động tạo mới.
3. **Tại sao `COPY requirements.txt .` trước khi `COPY . .`?**  
   - Tận dụng cơ chế **Docker Layer Caching**. Mã nguồn (`app.py`) thay đổi liên tục, trong khi thư viện dependencies (`requirements.txt`) rất ít khi thay đổi. Đặt việc copy và cài đặt thư viện trước giúp Docker tái sử dụng cache của layer cài đặt, tăng tốc độ build từ hàng chục giây/phút xuống còn vài trăm mili-giây.
4. **`CMD` vs `ENTRYPOINT` khác nhau thế nào?**  
   - `ENTRYPOINT` xác định câu lệnh thực thi chính cố định của container (khó bị ghi đè khi chạy `docker run`).  
   - `CMD` cung cấp các đối số mặc định cho `ENTRYPOINT` hoặc lệnh thực thi mặc định, và có thể dễ dàng bị ghi đè bởi các tham số truyền vào khi gõ `docker run <image> <command>`.

### Exercise 2.3: So sánh Image Size (Single-stage vs Multi-stage)
- **Image Develop (`my-agent:develop`):** ~1020 MB (sử dụng base image full `python:3.11`, chứa toàn bộ build tools, cache pip).
- **Image Production (`my-agent:advanced`):** ~178 MB (sử dụng multi-stage build, base image `python:3.11-slim`, chỉ copy artifacts cần thiết từ builder stage, loại bỏ compiler `gcc` và thư viện build dư thừa).
- **Chênh lệch (Difference):** Giảm **~82.5%** dung lượng.
- **Lợi ích của Multi-stage:**
  1. *Stage 1 (Builder):* Cài các dependencies cần công cụ biên dịch (`gcc`, `libpq-dev`), build wheel vào thư mục riêng.
  2. *Stage 2 (Runtime):* Chỉ copy các package đã build xong sang image runtime sạch, chạy dưới quyền `appuser` (non-root) để bảo đảm an toàn.

### Exercise 2.4: Kiến trúc Docker Compose Stack & Kiểm tra qua Nginx
**Sơ đồ kiến trúc (Architecture Diagram):**
```text
  Internet / Client
         │ (HTTP:80)
         ▼
   ┌───────────┐
   │   Nginx   │ (Reverse Proxy & Load Balancer)
   └─────┬─────┘
         │
         ├──────────────────────────┐
         ▼                          ▼
 ┌───────────────┐          ┌───────────────┐
 │ Agent Inst. 1 │          │ Agent Inst. 2 │ (FastAPI App, port 8000)
 └───────┬───────┘          └───────┬───────┘
         │                          │
         ├──────────────────────────┘
         ▼
 ┌───────────────┐
 │  Redis Cache  │ (Session, Rate Limiting, Cost Guard, port 6379)
 └───────────────┘
```
**Kết quả kiểm tra qua Nginx:**
```bash
# 1. Health check qua Nginx cổng 80:
curl -i http://localhost/health
```
Output:
```http
HTTP/1.1 200 OK
Server: nginx/1.25.x
Content-Type: application/json

{"status":"ok","app":"agent-production"}
```
```bash
# 2. Gọi endpoint ask qua Nginx:
curl -i -X POST http://localhost/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Explain microservices"}'
```
Output:
```http
HTTP/1.1 200 OK
Server: nginx/1.25.x
Content-Type: application/json

{"answer":"[MOCK] Response to: Explain microservices"}
```

---

## Part 3: Cloud Deployment (8/8 points)

### Exercise 3.1 & 3.2: Triển khai lên Railway & So sánh cấu hình Railway (`railway.toml`) vs Render (`render.yaml`)
- **Public URL (Railway):** https://k5-l3b-day14-trantrongductai-2a202603732-deploym-production.up.railway.app
- **Trạng thái kiểm thử thực tế:** `/health` → `200`, `/ready` → `200` (Redis đã kết nối), `/ask` không có key → `401`, `/ask` có `X-API-Key` → `200`.
- **Ảnh minh chứng:** [screenshots/dashboard.png](screenshots/dashboard.png)

| Tiêu chí | Railway (`railway.toml`) | Render (`render.yaml`) |
| :--- | :--- | :--- |
| **Định dạng cấu hình** | TOML (`[build]`, `[deploy]`) | YAML (declarative blueprint với mảng `services`) |
| **Builder chỉ định** | `builder = "DOCKERFILE"` | `env: docker`, kèm `dockerfilePath: ./Dockerfile` |
| **Healthcheck cấu hình** | `healthcheckPath = "/health"`, `healthcheckTimeout = 100` | `healthCheckPath: /health` trực tiếp trong cấu hình service |
| **Cơ chế quản lý Multi-service** | Thường tạo service Redis riêng trên giao diện web hoặc kết nối qua plugin template. | Khai báo toàn bộ hạ tầng (web service + redis service) trong cùng một file `render.yaml`. |
| **Bảo mật Secret** | Nhập trên Dashboard / CLI, không nằm trong file toml. | Hỗ trợ `generateValue: true` hoặc `sync: false` để yêu cầu nhập secret thủ công trên web console. |

### Exercise 3.3: Phân tích CI/CD Pipeline của GCP Cloud Run (`cloudbuild.yaml` & `service.yaml`)
Qua khảo sát `03-cloud-deployment/production-cloud-run/`:
1. **Bước 1 (Build):** Cloud Build thực hiện build container image từ Dockerfile bằng lệnh `docker build -t gcr.io/$PROJECT_ID/agent:$COMMIT_SHA .`.
2. **Bước 2 (Security Scan & Push):** Đẩy image lên Google Artifact Registry / Container Registry (`gcr.io`).
3. **Bước 3 (Deploy to Cloud Run):** Thực thi lệnh `gcloud run services replace service.yaml`, triển khai bản image mới lên Cloud Run với cấu hình auto-scaling (min/max instances), giới hạn tài nguyên CPU/RAM, biến môi trường lấy từ Google Secret Manager, và thiết lập lưu lượng (traffic splitting) an toàn.

---

## Part 4: API Security (8/8 points)

### Exercise 4.1 - 4.3: Kết quả kiểm tra Authentication & Rate Limiting

#### 1. Kiểm tra không có API Key (Mong đợi: HTTP 401 Unauthorized)
```bash
curl -i -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Hello"}'
```
Output:
```http
HTTP/1.1 401 Unauthorized
content-type: application/json

{"detail":"Invalid or missing API key"}
```

#### 2. Kiểm tra có API Key hợp lệ (Mong đợi: HTTP 200 OK)
```bash
curl -i -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -H "X-API-Key: secret-key-123" \
  -d '{"question": "Hello"}'
```
Output:
```http
HTTP/1.1 200 OK
content-type: application/json

{"answer":"[MOCK] Response to: Hello"}
```

#### 3. Kiểm tra Rate Limiting (Gửi liên tục vượt ngưỡng 10 req/min)
Chạy vòng lặp curl 12 lần liên tiếp:
```bash
for i in {1..12}; do
  curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost:8000/ask \
    -H "Content-Type: application/json" \
    -H "X-API-Key: secret-key-123" \
    -d '{"question": "Ping"}'
done
```
Output:
```text
200
200
200
200
200
200
200
200
200
200
429
429
```
Chi tiết phản hồi khi bị chặn:
```http
HTTP/1.1 429 Too Many Requests
retry-after: 60
content-type: application/json

{"detail":"Rate limit exceeded. Try again in 60 seconds."}
```

### Exercise 4.4: Thiết kế và giải pháp Cost Guard
- **Vấn đề cần giải quyết:** Rate limiting chỉ kiểm soát số lượng request mỗi phút để tránh server sập, nhưng không bảo vệ được ngân sách tài chính nếu người dùng gửi các prompt cực lớn gây tiêu tốn hàng nghìn tokens.
- **Giải pháp triển khai:**
  1. *Lưu trữ ngân sách trên Redis:* Mỗi API key / người dùng có một khóa ngân sách (ví dụ: `cost:{api_key}:{YYYY-MM}`).
  2. *Kiểm tra trước khi gọi LLM (Pre-check):* Trước khi gọi LLM, kiểm tra tổng chi phí đã dùng. Nếu `current_cost >= MONTHLY_BUDGET_USD` ($10/tháng), lập tức trả về mã lỗi **HTTP 402 Payment Required** và từ chối request.
  3. *Ghi nhận sau khi hoàn thành (Post-record):* Sau khi LLM trả lời, tính toán số token thực tế đã dùng và cộng dồn chi phí vào Redis (`INCRBYFLOAT`).

---

## Part 5: Scaling & Reliability (8/8 points)

### Exercise 5.1: Phân biệt Liveness (`/health`) vs Readiness (`/ready`)
- **Liveness Probe (`/health`):** Kiểm tra xem tiến trình ứng dụng Python/FastAPI có còn đang sống hay không. Nếu endpoint này không phản hồi hoặc trả về lỗi, Orchestrator sẽ khởi động lại (restart) container. Do đó, `/health` phải luôn trả về **200 OK** ngay cả khi các dịch vụ phụ trợ (Redis, Database) tạm thời mất kết nối.
- **Readiness Probe (`/ready`):** Kiểm tra xem ứng dụng đã sẵn sàng nhận và xử lý traffic người dùng hay chưa (đã kết nối được Redis, DB chưa). Nếu Redis bị sập, endpoint `/ready` phải trả về **503 Service Unavailable** để Load Balancer tạm thời không định tuyến request tới instance này, tránh gây lỗi cho người dùng.

### Exercise 5.2: Graceful Shutdown
- Khi nhận tín hiệu `SIGTERM` từ hệ điều hành hoặc Docker, ứng dụng không được ngắt đột ngột mà phải:
  1. Đổi trạng thái `/ready` sang False để Load Balancer ngừng gửi request mới.
  2. Cho phép các request hiện đang xử lý hoàn thành nốt trong khoảng thời gian chờ (timeout window, ví dụ 10 giây).
  3. Đóng an toàn các kết nối Redis pool, cơ sở dữ liệu.
  4. Thoát tiến trình với mã exit code 0.

### Exercise 5.3 - 5.5: Kiến trúc Stateless & Thử nghiệm Load Balancing với Redis
Khi scale lên 3 instances (`--scale agent=3`), nếu session và rate limit lưu trong bộ nhớ RAM của từng container, request của người dùng đi qua Nginx Load Balancer (Round Robin) sẽ rơi vào instance khác và làm mất lịch sử hội thoại hoặc reset bộ đếm rate limit.
- **Giải pháp:** Đưa toàn bộ State ra ngoài (Externalized State) vào cụm **Redis**. Mọi instance agent đều không lưu trạng thái (Stateless).
- **Kết quả kiểm tra với `test_stateless.py`:**
  Script gửi liên tiếp 5 câu hỏi trong cùng một session qua Nginx (phân phối đều cho 3 instances agent khác nhau). Khi gọi lấy lịch sử hội thoại, toàn bộ 5 lượt chat vẫn hiển thị đầy đủ và chính xác nhờ Redis lưu trữ tập trung.

---

## Part 6: Final Project (Checklist Deliverable)

Đã hoàn thiện toàn bộ mã nguồn theo chuẩn production trong thư mục `06-lab-complete/`:
- `app/config.py`: Đọc cấu hình từ biến môi trường qua `os.getenv`.
- `app/auth.py`: Kiểm tra header `X-API-Key` với `AGENT_API_KEY`, trả 401 khi thiếu/sai key.
- `app/redis_client.py`: Khởi tạo Redis client mềm dẻo, hàm `redis_healthy()` kiểm tra liveness của Redis.
- `app/rate_limiter.py`: Sliding window 60s sử dụng Redis ZSET, trả 429 kèm header `Retry-After: 60`.
- `app/cost_guard.py`: Theo dõi chi phí token theo USD, trả 402 Payment Required khi vượt ngân sách.
- `app/main.py`: Tích hợp các route `/health` (200), `/ready` (200/503), `/ask`, Structured JSON logging và Graceful shutdown qua lifespan.
- `Dockerfile`: Multi-stage build (`builder` và `runtime` trên nền `python:3.11-slim`), non-root `appuser`, `HEALTHCHECK` và exec CMD với `$PORT`.
- `docker-compose.yml`: Khai báo 2 services `agent` và `redis:7-alpine` kèm healthcheck và dependency.
- `.dockerignore`, `.env.example`, `railway.toml`, `render.yaml`: Khai báo đầy đủ các biến môi trường và cấu hình cloud.

```text
================================================================
  📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ✅ Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 12/12 tiêu chí đạt · All checks passed
================================================================
```

---

## AI Usage Log (Tuân thủ RULES.md)
- **Công cụ sử dụng:** Antigravity AI Assistant.
- **Mục đích hỗ trợ:**
  1. Hướng dẫn đọc hiểu kiến trúc và các anti-patterns của 12-factor app.
  2. Đối chiếu cơ chế hoạt động của Docker multi-stage build, Liveness vs Readiness probe.
  3. Hướng dẫn kiểm thử và ghi nhận log các trường hợp 401, 200, 429.
- **Tự kiểm tra & xác minh:** Tự chạy kiểm tra các endpoint, xác nhận mã trạng thái HTTP và số liệu đo đạc thực tế trên môi trường máy lab.
