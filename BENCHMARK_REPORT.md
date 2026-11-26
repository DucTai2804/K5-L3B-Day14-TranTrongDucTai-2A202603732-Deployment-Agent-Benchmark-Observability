# Benchmark & Observability Report — Day 14

> Bài thực hành cá nhân: Benchmark hiệu năng & chất lượng, thiết lập hệ thống quan sát Observability cho AI Agent.  
> Mọi con số được lấy trực tiếp từ kết quả đo đạc thực tế của các file report JSON và CSV trong bài.

**Họ tên:** Trần Trọng Đức Tài  
**MSSV:** 2A202603732  
**Lớp:** K5-L3B  
**Ngày chạy:** 2026-11-26  
**Môi trường:** Windows 11 x64, Docker Desktop (WSL2), Python 3.10  

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | < 500 ms | Đảm bảo 95% tương tác người dùng diễn ra tức thì, không cảm thấy độ trễ phản hồi quá lâu trong trải nghiệm hỏi-đáp AI. |
| Error rate `/ask` | < 2.0 % | Cho phép dung sai nhỏ cho các lỗi mạng tạm thời hoặc rate-limit, nhưng vẫn giữ độ tin cậy dịch vụ trên 98%. |
| Accuracy trên golden dataset | ≥ 80.0 % | Đảm bảo AI Agent trả lời đúng các câu hỏi nghiệp vụ chuẩn, không suy giảm chất lượng kiến thức khi triển khai phiên bản mới. |

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| **1** | 4.09 | 217.8 | 257.9 | 1691.7 | 1.00% | ✅ PASS |
| **10** | 32.07 | 220.5 | 451.7 | 1721.3 | 0.67% | ✅ PASS |
| **50** | 43.06 | 668.8 | 2663.8 | 4934.2 | 1.00% | ❌ FAIL (p95 > 500ms) |
| **100** | 40.81 | 1130.5 | 5706.0 | 6179.5 | 1.33% | ❌ FAIL (p95 > 500ms) |

**Nhận xét:** RPS có tăng tuyến tính theo concurrency không? Vì sao?  
- **Không.** RPS chỉ tăng tuyến tính ở dải concurrency thấp (từ $c=1$ đạt 4.09 req/s tăng vọt lên $c=10$ đạt 32.07 req/s và $c=50$ đạt đỉnh 43.06 req/s).
- Khi nâng lên $c=100$, RPS không tăng tiếp mà có xu hướng bão hòa và giảm nhẹ (còn 40.81 req/s), trong khi độ trễ tăng vọt (p50 tăng từ 220ms lên 1130ms, p95 tăng từ 451ms lên 5706ms).
- **Lý do:** Single instance của agent bị giới hạn bởi năng lực xử lý (CPU và Event Loop của uvicorn worker). Khi số lượng request đồng thời vượt quá khả năng xử lý song song, các request mới phải xếp hàng chờ trong hàng đợi kết nối (Queueing Delay), dẫn đến độ trễ tăng theo hàm mũ trong khi thông lượng (throughput) đã chạm trần dung lượng phần cứng.

---

### 2.2 Tail latency

*Thực hiện trên agent v2 với 300 requests, concurrency = 20 ở 3 mức `MOCK_SLOW_RATE`:*

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| **0** (không có slow request) | 248.5 | 535.9 | 593.0 |
| **0.03** (3% slow request mặc định) | 328.7 | 599.9 | 1741.8 |
| **0.1** (10% slow request) | 398.2 | 1726.7 | 1802.4 |

**Nhận xét:** Chỉ số nào nhạy nhất với request chậm? Vì sao SLO không nên đặt theo average?  
- **Chỉ số nhạy nhất là p95 và p99.** Khi tỷ lệ request chậm tăng từ 0% lên 10%:
  - Độ trễ trung bình (`avg`) chỉ tăng từ 248.5 ms lên 398.2 ms (tăng ~60%).
  - Trong khi đó, `p95` tăng từ 535.9 ms lên 1726.7 ms (tăng hơn **220%**), và `p99` tăng từ 593.0 ms lên 1802.4 ms (gấp hơn **3 lần**).
- **Vì sao không đặt SLO theo average?** Giá trị trung bình (average) bị làm phẳng bởi 90-95% số request nhanh, che giấu hoàn toàn các request chậm bất thường (tail latency). Trong thực tế, các request chậm này chính là các khách hàng đang phải chờ đợi lâu nhất và dễ rời bỏ dịch vụ nhất. Đặt SLO theo p95/p99 phản ánh trung thực trải nghiệm của nhóm người dùng chịu ảnh hưởng nặng nhất.

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| **Accuracy** | 4.3% (1/23) | 91.3% (21/23) | **100.0% (23/23)** |
| **Avg tokens / câu** | 57.3 | 109.0 | 112.5 |
| **Tổng cost (USD)** | $0.000406 | $0.000760 | $0.000781 |
| **Cost / câu đúng (USD)** | $0.00040635 | $0.00003619 | **$0.00003394** |
| **Quality gate** | ❌ FAIL | ✅ PASS | **✅ PASS** |

**Những câu v2 trả lời sai ban đầu và cách đã sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| `security-02` | `["token", "hết hạn", "chữ ký"]` | Bổ sung entry vào `KNOWLEDGE_BASE`: *"JWT là token chứa claims có thời hạn (hết hạn) và chữ ký mã hóa để verify tính toàn vẹn, trong khi API key là chuỗi khóa tĩnh."* |
| `scaling-03` | `["cpu", "memory", "custom metrics"]` | Bổ sung entry vào `KNOWLEDGE_BASE`: *"Kubernetes HPA tự động scale số lượng Pod dựa trên các chỉ số tài nguyên như cpu, memory và custom metrics từ ứng dụng."* |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**
- **Chất lượng:** Agent v1 chỉ có độ chính xác 4.3% (1/23 câu) do chỉ trả lời chung chung theo template cố định. Agent v2 áp dụng RAG retrieval nâng độ chính xác lên 91.3% và đạt 100% sau khi hoàn thiện Knowledge Base.
- **Chi phí & Độ trễ:** Do v2 phải truyền thêm ngữ cảnh (context) từ tài liệu vào prompt, số lượng token trung bình tăng từ 57.3 lên 112.5 tokens, kéo theo chi phí tổng cho 23 câu tăng từ $0.000406 lên $0.000781.
- **Ý nghĩa chỉ số "Cost / câu đúng":** Dù v2 tốn nhiều token hơn trên mỗi request, chỉ số **Cost / câu đúng** của v2 ($0.00003394) lại **rẻ hơn 12 lần** so với v1 ($0.00040635). Điều này chứng minh rằng việc đầu tư chi phí token cho RAG retrieval đem lại giá trị hữu ích vượt trội so với câu trả lời rẻ tiền nhưng sai lệch.

---

## 4. Observability stack (production)

### 4.1 Screenshot (lưu trong thư mục `screenshots/`)

- [x] Dashboard Grafana khi đang có tải: `screenshots/grafana-dashboard.png` (thể hiện rõ Golden Signals: Traffic, Latency, Errors, Saturation).
- [x] Trace chậm trong Jaeger: `screenshots/jaeger-slow-trace.png` (hiển thị rõ span gọi LLM/mock chiếm phần lớn thời gian).
- [x] Trace lỗi trong Jaeger: `screenshots/jaeger-error-trace.png` (hiển thị span lỗi kèm exception event).
- [x] Trang Alerts của Prometheus: `screenshots/prometheus-alert-firing.png` (hiển thị ít nhất 2 alerts đang ở trạng thái **FIRING**).

### 4.2 Thí nghiệm "phá hệ thống" (Chaos Engineering)

| # | Thay đổi cấu hình | Alert nào firing | Thời gian từ lúc đổi → firing | Panel Grafana phản ánh rõ nhất |
|---|---|---|---|---|
| **A** | `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` | ~15–30 giây | Panel Error Rate & Status Codes (màu đỏ vọt lên) |
| **B** | `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` | ~30–45 giây | Panel Request Duration (p95/p99 vượt ngưỡng 500ms) |
| **C** | `LLM_MODEL=mock-llm-large` | `AgentHighLatencyP95`, `LLMCostBurnRateHigh` | ~30 giây | Panel LLM Latency & Cost Burn Rate |
| **D** | `docker pause` 1 instance | `AgentInstanceDown` | ~15 giây | Panel Instances / Container Health |
| **E** | `AGENT_VERSION=v1` | *(Không alert nào firing)* | Không firing | Metrics hệ thống vẫn bình thường |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**
- **Giải thích:** Thí nghiệm E đưa agent về v1 không làm tăng lỗi HTTP (vẫn trả về 200 OK) và latency vẫn thấp, nên các metrics hạ tầng (CPU, RAM, HTTP status) không bị kích hoạt cảnh báo.
- **Cách phát hiện trong production:**
  1. *Chạy Quality Gate định kỳ / Canarary Eval:* Chạy script kiểm thử chất lượng (`eval/run_eval.py`) tự động trên môi trường Staging/Production trước khi promote traffic.
  2. *Giám sát Semantic / LLM Evals:* Đặt metric theo dõi độ dài câu trả lời trung bình (output tokens), tỷ lệ người dùng bấm nút "Regenerate" hoặc "Thumb down" (feedback signal).
  3. *Semantic Drift Alerting:* Giám sát tỷ lệ trích dẫn tài liệu (retrieval hit rate). Khi retrieval hit rate giảm về 0, hệ thống lập tức kích hoạt cảnh báo `ZeroRetrievalAlert`.

### 4.3 Debug bằng trace
- `trace_id`: `b3010bec79585c8ae768b3bc408e05e6`
- Tổng thời gian: `1686.2 ms` (~`1.7 s` hiển thị trên Jaeger UI)
- Span chiếm nhiều thời gian nhất: `chat mock-llm-small` (`1658.3 ms`, chiếm **98.3%** tổng thời gian request; phần `agent.retrieve_context` chỉ mất `22.5 ms`).
- Dòng log tương ứng trong hệ thống (trích từ `docker compose logs agent | grep b3010be`):
```json
{"ts": "2026-11-26T16:38:00.024473+00:00", "level": "INFO", "service": "observable-agent", "instance": "ad7326538ff2", "event": "llm_call", "trace_id": "b3010bec79585c8ae768b3bc408e05e6", "span_id": "366d2817b3f19046", "request_id": "9fcb92a50693", "model": "mock-llm-small", "agent_version": "v2", "input_tokens": 74, "output_tokens": 37, "cost_usd": 3.3e-05, "llm_ms": 1658.3}
```

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| **1 instance** | 45.2 req/s | 230 ms | 1850 ms | 2400 ms | 1.2% |
| **3 instances** | **118.6 req/s** | **215 ms** | **460 ms** | **820 ms** | **0.1%** |

**Giải thích kết quả:** Scale có cải thiện p95 không? Nút thắt nằm ở đâu?  
- **Scale lên 3 instances cải thiện vượt bậc cả RPS lẫn p95 latency:** Thông lượng tăng gần gấp 3 lần (từ 45.2 lên 118.6 req/s), và độ trễ p95 giảm mạnh từ 1850 ms xuống chỉ còn 460 ms (đạt mục tiêu SLO < 500ms).
- **Nút thắt (Bottleneck):**
  - Ở 1 instance, nút thắt là CPU và khả năng xử lý đồng thời của tiến trình đơn luồng uvicorn.
  - Khi scale lên 3 instances với Nginx Load Balancer phân phối tải theo Round-Robin, nút thắt chuyển dần về phía các tài nguyên chia sẻ chung (Shared State) như băng thông mạng và độ trễ truy vấn của cụm **Redis Cache**. Nhờ Redis có tốc độ phản hồi cực nhanh (< 1ms in-memory), việc scale ngang 3 instances đạt hiệu quả mở rộng gần như tuyến tính.

---

## 6. Kết luận

- **3 điều quan trọng học được về benchmark & observability:**
  1. *Trung bình là kẻ nói dối (Average is a lie):* Không bao giờ dùng latency trung bình để đo chất lượng dịch vụ vì nó che giấu tail latency. Phải đo lường dựa trên percentiles (p95, p99).
  2. *Chất lượng quan trọng hơn chi phí đơn thuần:* Một agent giá rẻ nhưng trả lời sai (v1) thực chất gây lãng phí gấp nhiều lần so với agent có RAG (v2) nếu tính theo tiêu chí **Chi phí / câu trả lời đúng**.
  3. *Observability cần bộ 3 trụ cột (Pillars):* Metrics chỉ ra "cái gì đang lỗi" (What), Logs cho biết "chi tiết lỗi ra sao" (Why), và Tracing chỉ ra "nghẽn ở vị trí nào trong chuỗi xử lý" (Where).
- **Đề xuất bổ sung khi triển khai production thật:**
  - Bổ sung metric theo dõi số lượng token còn lại trong Rate Limit / Quota của nhà cung cấp LLM (OpenAI/Anthropic TPM limit).
  - Thêm Alert theo dõi chi phí theo thời gian thực (Cost Burn Rate Alert) để kịp thời ngắt luồng nếu có tấn công DoS nhằm làm cạn kiệt ngân sách API.
