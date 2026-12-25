# Đề tài B14: Bảo vệ API – Ký yêu cầu HMAC, Giới hạn tần suất & Chống phát lại

**Học phần:** Bảo mật thông tin (CMP174) – Hệ Đào tạo Từ xa – Học kỳ 1A, năm học 2026 – 2027  
**Trường:** Đại học Công nghệ TP.HCM (HUTECH) – Khoa Công nghệ Thông tin  
**Giảng viên hướng dẫn:** ThS. Đinh Phương Nam  
**Nhóm thực hiện:** Nhóm 6 (lớp `24TXTHM1`)  
**Repository:** `https://github.com/dev30-VN/bao-ve-api`

> **Lưu ý về phạm vi & tính độc lập:** Sản phẩm này là hệ thống REST/JSON API chuyển khoản mẫu tự xây dựng trên **Python (FastAPI)** kết hợp **fakeredis**, với mã nguồn, cấu trúc và lịch sử commit riêng biệt trên GitHub của Nhóm 6 (không dùng chung mã nguồn với nhóm khác).

---

## 1. Thành viên nhóm & Phân công vai trò

| STT | Họ và tên | MSSV | Lớp | Vai trò | Thư mục / Hạng mục phụ trách |
| :-: | :--- | :---: | :---: | :--- | :--- |
| 1 | Nguyễn Văn Lợi *(Nhóm trưởng)* | `2410060398` | `24TXTHM1` | **Lead Developer** | `server/`, `client/`, `README.md`, `requirements.txt`, `.gitignore` |
| 2 | Bùi Văn Hùng | `2410060419` | `24TXTHM1` | **Security QA & Benchmarking** | `tests/`, `benchmarks/` (kịch bản tấn công, đo hiệu năng, minh chứng) |
| 3 | Lê Đình Ngọc | `2410060428` | `24TXTHM1` | **Technical Writer & Editor** | `docs/` (lý thuyết, mô hình đe dọa, báo cáo, slide, dựng video) |

---

## 2. Tổng quan giải pháp & Đặc tả bảo mật

Hệ thống cung cấp song song hai endpoint chuyển khoản mẫu để đối chiếu trực tiếp trước và sau khi bảo vệ:

* **Baseline (chưa bảo vệ):** `POST /api/v1/unprotected/transfer`
* **Protected (đã bảo vệ):** `POST /api/v1/protected/transfer` — đi qua lớp kiểm tra `Depends(verify_full_security)` trong `server/security.py`.

### 2.1. Các HTTP Header bắt buộc

| Header | Ý nghĩa | Định dạng | Kiểm tra phía máy chủ |
| :--- | :--- | :--- | :--- |
| `X-API-Key` | Định danh client (công khai) | Chuỗi (vd: `client_app_01`) | Tồn tại trong `API_KEYS_DB`; dùng để tra khóa bí mật |
| `X-Timestamp` | Thời điểm tạo yêu cầu | Số nguyên Unix epoch (giây) | Kiểm tra `\|now - ts\| <= 30` giây |
| `X-Nonce` | Mã dùng một lần | UUIDv4 | Chưa tồn tại trong Redis (`fakeredis`), lưu kèm TTL 60 giây |
| `X-Signature` | Chữ ký toàn vẹn | Chuỗi hex 64 ký tự (HMAC-SHA256) | So sánh hằng thời gian bằng `hmac.compare_digest` |

### 2.2. Chuỗi chuẩn hóa (Canonical String) & Ký HMAC-SHA256

Client và Server thống nhất ghép chuỗi trực tiếp từ nội dung JSON body gọn (dùng `json.dumps(payload, separators=(",", ":"))`, không khoảng trắng thừa):

```text
canonical = METHOD + "\n" + PATH + "\n" + TIMESTAMP + "\n" + NONCE + "\n" + BODY
signature = hex( HMAC_SHA256(SECRET_KEY, canonical) )
```

### 2.3. Tham số cấu hình mặc định (`server/security.py`)

| Tham số | Giá trị | Ý nghĩa |
| :--- | :--- | :--- |
| `RATE_LIMIT_MAX_REQUESTS` | `5` yêu cầu | Số yêu cầu tối đa cho mỗi `X-API-Key` trong 1 cửa sổ |
| `RATE_LIMIT_WINDOW_SEC` | `60` giây | Cửa sổ Fixed Window (`INCR` + `EXPIRE` trên Redis/`fakeredis`) |
| `TIMESTAMP_TOLERANCE_SEC` | `30` giây (`±30s`) | Độ lệch thời gian tối đa cho phép so với đồng hồ server |
| `NONCE_TTL_SEC` | `60` giây (`>= 2W`) | Thời gian sống của khóa `nonce:{api_key}:{nonce}` |

### 2.4. Mã trạng thái HTTP trả về

* **`200 OK`**: Yêu cầu hợp lệ, vượt qua các lớp bảo vệ và còn hạn mức.
* **`401 Unauthorized`**: Thiếu 1 trong 4 header bắt buộc, sai `X-API-Key`, `X-Timestamp` không hợp lệ / lệch quá `±30s`, hoặc sai chữ ký HMAC.
* **`403 Forbidden`**: Phát hiện tấn công phát lại (trùng `X-Nonce` đã lưu trong cửa sổ TTL 60 giây).
* **`429 Too Many Requests`**: Vượt ngưỡng `5` yêu cầu / `60` giây (trả kèm header `Retry-After`).

---

## 3. Cấu trúc thư mục repository

```text
bao-ve-api/
├── server/
│   ├── main.py                  # FastAPI app với 2 endpoint Baseline & Protected
│   └── security.py              # Lớp bảo vệ: Rate Limit, Timestamp, Nonce, HMAC-SHA256
├── client/
│   └── valid_client.py          # Client mẫu tự động sinh header, ký HMAC và gửi 6 request
├── tests/
│   └── security_attack_suite.py # Script kiểm thử bảo mật tự động (giả mạo, phát lại, spam)
├── benchmarks/
│   └── benchmark_perf.py        # Script đo hiệu năng Latency/RPS (Baseline vs Protected)
├── docs/                        # Tài liệu, sơ đồ kiến trúc, báo cáo (DOCX/PDF) & slide
├── requirements.txt             # Danh sách thư viện Python cần thiết
├── .gitignore                   # Bỏ qua .env, venv/, __pycache__/
└── README.md                    # Tài liệu hướng dẫn cài đặt, chạy và quy trình nhóm
```

---

## 4. Hướng dẫn cài đặt & Khởi chạy cục bộ

### 4.1. Yêu cầu môi trường

* **Python 3.10+**
* **Git**
* **Không bắt buộc cài Docker Desktop:** Dự án sử dụng `fakeredis` (giả lập Redis in-memory tương thích API Redis chuẩn) giúp cài đặt nhẹ và dễ tái lập trên môi trường thực nghiệm cục bộ.

### 4.2. Các bước cài đặt

1. **Clone repository về máy:**

   ```bash
   git clone [https://github.com/dev30-VN/bao-ve-api.git](https://github.com/dev30-VN/bao-ve-api.git)
   cd bao-ve-api
   ```

2. **Tạo và kích hoạt môi trường ảo (`venv`):**

   * **Trên Windows (PowerShell):**  
     *(Nếu gặp lỗi `UnauthorizedAccess`, chạy lệnh mở khóa quyền thực thi script 1 lần duy nhất trên máy)*

     ```powershell
     Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```

     *Kiểm tra thành công:* Đầu dòng lệnh xuất hiện tiền tố `(venv)`.

   * **Trên macOS / Linux:**

     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. **Cài đặt thư viện:**

   ```bash
   pip install -r requirements.txt
   ```

   *(Các thư viện chính: `fastapi`, `uvicorn`, `fakeredis`, `requests`.)*

### 4.3. Khởi chạy API Server

Tại thư mục gốc dự án (khi đã kích hoạt `(venv)`):

```bash
uvicorn server.main:app --reload
```

* Địa chỉ máy chủ mặc định: `http://127.0.0.1:8000`
* Tài liệu API tương tác (Swagger UI): `http://127.0.0.1:8000/docs`

### 4.4. Tài khoản / Khóa demo & Chính sách bảo mật khóa

* **Định danh demo (`X-API-Key`):** `client_app_01`
* **Khóa bí mật mẫu (`Secret Key`):** Chỉ phục vụ kiểm thử cục bộ — xem trực tiếp trong biến `API_KEYS_DB` của tệp `server/security.py` (và biến tương ứng trong `client/valid_client.py`).
* **Cảnh báo bảo mật:** **TUYỆT ĐỐI KHÔNG** sử dụng khóa demo cho môi trường production và **KHÔNG** commit tệp `.env`, mật khẩu thật hay khóa bí mật thật lên GitHub.
* **Mẫu cấu hình `.env.example` khuyến nghị khi triển khai thực tế:**

  ```env
  API_KEY=your_demo_api_key_here
  SECRET_KEY=replace_with_256bit_random_secret_key
  RATE_LIMIT_MAX_REQUESTS=5
  RATE_LIMIT_WINDOW_SEC=60
  TIMESTAMP_TOLERANCE_SEC=30
  NONCE_TTL_SEC=60
  ```

  *(Lưu ý: Mã nguồn thực nghiệm hiện đọc trực tiếp cấu hình từ `server/security.py`. Khi triển khai thực tế, cần tách toàn bộ khóa sang biến môi trường / Vault / KMS và cấu hình kết nối máy chủ Redis thật.)*

---

## 5. Hướng dẫn chạy Client mẫu, Kiểm thử & Đo hiệu năng

Mở **Terminal thứ 2** (giữ nguyên Terminal 1 đang chạy `uvicorn`), kích hoạt `(venv)` rồi thực hiện:

### 5.1. Chạy Client hợp lệ

```bash
python client/valid_client.py
```

* **Kết quả mong đợi:** Script gửi liên tiếp 6 yêu cầu hợp lệ có chữ ký HMAC-SHA256. 5 yêu cầu đầu trả về `200 OK` (hạn mức `remaining_quota_in_minute` giảm dần từ `4` về `0`); yêu cầu thứ 6 vượt ngưỡng `5 req/60s` nên bị chặn với mã `429 Too Many Requests` kèm header `Retry-After`.

### 5.2. Chạy bộ kiểm thử bảo mật tự động

```bash
python tests/security_attack_suite.py
```

* Kiểm tra các kịch bản chính: yêu cầu hợp lệ (`200 OK`), thiếu header (`401`), sửa đổi nội dung JSON (`401`), lệch timestamp quá `±30s` (`401`), phát lại trùng `X-Nonce` (`403`), và gửi dồn vượt ngưỡng tần suất (`429`).

### 5.3. Chạy đo lường hiệu năng (Benchmark)

```bash
python benchmarks/benchmark_perf.py
```

* So sánh song song độ trễ (Mean, P95, P99) và thông lượng (RPS) giữa endpoint Baseline (`/api/v1/unprotected/transfer`) và bản bảo vệ (`/api/v1/protected/transfer`).

---

## 6. Tóm tắt kết quả thực nghiệm

* **Kiểm thử bảo mật (KT01–KT06):**
  * Yêu cầu hợp lệ: trả về `200 OK`.
  * Thiếu header, sửa JSON body, hoặc timestamp lệch quá `±30s`: chặn với mã `401 Unauthorized`.
  * Phát lại gói tin trùng nonce trong cửa sổ TTL: chặn với mã `403 Forbidden`.
  * Gửi dồn `20` yêu cầu / `60` giây: cho phép `5` yêu cầu trong hạn mức (`200 OK`), chặn toàn bộ `15/15` yêu cầu vượt ngưỡng (`429 Too Many Requests`).
* **Đo hiệu năng (`300` yêu cầu, `20` luồng đồng thời):**
  * Độ trễ trung bình (Mean): `21.92 ms` (Baseline) → `26.32 ms` (Protected, `+20.07%` / `+4.40 ms`).
  * Độ trễ P95: `29.29 ms` → `40.50 ms` (`+38.27%`).
  * Độ trễ P99: `32.09 ms` → `61.06 ms` (`+90.28%`).
  * Thông lượng (Throughput): `822.35 req/s` → `704.89 req/s` (`-14.28%`).
  * Trong bài stress `300` yêu cầu trên 1 API Key: `5/300` yêu cầu đi qua đầy đủ các lớp kiểm tra (`200 OK`), `295/300` yêu cầu vượt ngưỡng bị chặn sớm tại Rate Limit (`429`).

*(Chi tiết bảng số liệu, ảnh chụp minh chứng Terminal và biểu đồ so sánh nằm trong báo cáo đồ án ở thư mục `docs/`.)*

---

## 7. Hạn chế & Hướng phát triển

* **Hạn chế hiện tại:**
  * Dùng khóa đối xứng (`Secret Key`) nên không có tính chống chối bỏ và máy chủ phải lưu khóa của mọi client.
  * Thực nghiệm cục bộ chạy qua HTTP (chưa bật TLS) và dùng `fakeredis` in-memory trong một tiến trình duy nhất, chưa kiểm thử đồng bộ nonce/rate limit đa tiến trình (multi-worker).
  * Chưa có cơ chế xoay khóa (key rotation) và giới hạn tần suất theo địa chỉ IP.
* **Hướng phát triển:**
  * Đóng gói hệ thống bằng Docker / Docker Compose kết hợp Redis thật (hoặc Redis Cluster/Sentinel) và bật TLS/HTTPS bắt buộc.
  * Bổ sung quản lý/xoay khóa qua kho bí mật chuyên dụng (HashiCorp Vault, AWS KMS) và cân nhắc chữ ký bất đối xứng theo RFC 9421 hoặc mTLS.
  * Triển khai Rate Limiting phân tầng (theo IP, API Key, endpoint), giám sát cảnh báo bất thường mã `401`/`429` và trả thông báo lỗi chung chung trên môi trường production.

---

## 8. Quy trình làm việc nhóm trên GitHub (GitHub Flow)

1. **Cấu hình tài khoản cá nhân (làm 1 lần):**

   ```bash
   git config --global user.name "Ten_Tai_Khoan_GitHub"
   git config --global user.email "email_github_cua_ban@gmail.com"
   ```

2. **Quy tắc nhánh & bảo mật:**
   * Không push trực tiếp lên nhánh `main`; luôn tạo nhánh riêng (`feat/...`, `test/...`, `docs/...`), mở **Pull Request** và gắn Reviewer là thành viên khác trước khi **Merge**.
   * Không đẩy file `.env`, khóa bí mật thật, thư mục `venv/` hoặc `__pycache__/` lên repository.

3. **Các bước cập nhật mỗi ngày:**

   ```bash
   git checkout main
   git pull origin main
   git checkout -b ten-nhanh-cua-ban
   git add .
   git commit -m "mo ta ngan gon thay doi"
   git push -u origin ten-nhanh-cua-ban
   ```

---

## 9. Khai báo sử dụng AI & Sản phẩm nộp

* **Khai báo sử dụng AI:** Nhóm có sử dụng **Gemini** để gợi ý bố cục báo cáo, tổng hợp cơ sở lý thuyết / mô hình đe dọa, dựng sơ đồ minh họa, soạn khung slide và hỗ trợ giải thích đoạn mã nguồn. Mọi nội dung và mã nguồn đều được nhóm tự chạy thử, đối chiếu với tiêu chuẩn gốc (RFC, FIPS, OWASP), chỉnh sửa và chịu trách nhiệm hoàn toàn.
* **Liên kết sản phẩm nộp:**
  * **Báo cáo (DOCX + PDF):** `[Cập nhật đường dẫn / tên file trong docs/]`
  * **Slide thuyết trình (PPTX):** `[Cập nhật đường dẫn / tên file trong docs/]`
  * **Video thuyết trình – demo (15–20 phút, không công khai):** `[Dán link YouTube khi hoàn tất]`

---

## 10. Tài liệu tham khảo chính

* **[1]** H. Krawczyk, M. Bellare, and R. Canetti, *"HMAC: Keyed-Hashing for Message Authentication,"* IETF, RFC 2104, Feb. 1997.
* **[2]** NIST, *"The Keyed-Hash Message Authentication Code (HMAC),"* FIPS PUB 198-1, Jul. 2008.
* **[3]** NIST, *"Secure Hash Standard (SHS),"* FIPS PUB 180-4, Aug. 2015.
* **[4]** M. Nottingham and R. Fielding, *"Additional HTTP Status Codes,"* IETF, RFC 6585, Apr. 2012.
* **[5]** R. Fielding, M. Nottingham, and J. Reschke, *"HTTP Semantics,"* IETF, RFC 9110, Jun. 2022.
* **[6]** OWASP Foundation, *"OWASP API Security Top 10 – 2023."*
* **[7]** A. Backman, J. Richer, and M. Sporny, *"HTTP Message Signatures,"* IETF, RFC 9421, Feb. 2024.
