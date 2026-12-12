Python
import time
import uuid
import json
import hmac
import hashlib
import requests
from concurrent.futures import ThreadPoolExecutor

BASE_URL = "http://127.0.0.1:8000"
ENDPOINT = "/api/v1/protected/transfer"
URL = BASE_URL + ENDPOINT
API_KEY = "client_app_01"
SECRET_KEY = "super_secret_key_hutech_b14_2026"


def build_headers(body_str: str, ts_offset: int = 0, custom_nonce: str = None, custom_sig: str = None) -> dict:
    timestamp = str(int(time.time()) + ts_offset)
    nonce = custom_nonce if custom_nonce else str(uuid.uuid4())

    # Khớp 100% với build_canonical_string() trong server/security.py
    canonical_data = f"POST\n{ENDPOINT}\n{timestamp}\n{nonce}\n{body_str}"
    signature = custom_sig if custom_sig else hmac.new(
        SECRET_KEY.encode("utf-8"),
        canonical_data.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    return {
        "Content-Type": "application/json",
        "X-API-Key": API_KEY,
        "X-Timestamp": timestamp,
        "X-Nonce": nonce,
        "X-Signature": signature
    }


def make_payload(amount: float, note: str = "Test giao dich") -> str:
    payload = {
        "from_account": "100123456",
        "to_account": "999888777",
        "amount": amount,
        "note": note
    }
    return json.dumps(payload, separators=(",", ":"))


# KỊCH BẢN 1: Sửa đổi Payload (Tampering) -> Kỳ vọng HTTP 401
def test_payload_tampering():
    orig_body = make_payload(100000, "Chuyen tien goc")
    headers = build_headers(orig_body)

    # Kẻ tấn công sửa số tiền thành 99,999,999 VND nhưng giữ nguyên chữ ký cũ
    tampered_body = make_payload(99999999, "Chuyen tien goc")
    res = requests.post(URL, data=tampered_body, headers=headers)
    print(f"[1. Tampering Attack]   Expected: 401 | Actual: {res.status_code} | Detail: {res.json().get('detail')}")


# KỊCH BẢN 2: Phát lại gói tin trùng Nonce (Replay Attack) -> Kỳ vọng HTTP 403
def test_replay_attack():
    body = make_payload(250000, "Giao dich hop le")
    headers = build_headers(body)

    res1 = requests.post(URL, data=body, headers=headers)
    res2 = requests.post(URL, data=body, headers=headers)  # Gửi lặp lại y hệt
    print(f"[2. Replay Attack]      Lần 1: {res1.status_code} | Lần 2 (Replay): {res2.status_code} | Detail: {res2.json().get('detail')}")


# KỊCH BẢN 3: Gói tin quá hạn Timestamp (> ±30s) -> Kỳ vọng HTTP 401
def test_expired_timestamp():
    body = make_payload(300000, "Goi tin cu")
    headers = build_headers(body, ts_offset=-45)  # Lùi 45 giây (vượt ngưỡng ±30s)

    res = requests.post(URL, data=body, headers=headers)
    print(f"[3. Expired Timestamp]  Expected: 401 | Actual: {res.status_code} | Detail: {res.json().get('detail')}")


# KỊCH BẢN 4: Kiểm tra lỗi biên thiếu Header -> Kỳ vọng HTTP 401
def test_missing_headers():
    body = make_payload(100000)
    headers = build_headers(body)
    del headers["X-Nonce"]

    res = requests.post(URL, data=body, headers=headers)
    print(f"[4. Missing Header]     Expected: 401 | Actual: {res.status_code} | Detail: {res.json().get('detail')}")


# KỊCH BẢN 5: Spam tần suất cao (20 request đồng thời, ngưỡng 5 req/60s) -> Kỳ vọng HTTP 429
def test_rate_limit_flood():
    body = make_payload(50000, "Spam request")

    def send_one(_):
        h = build_headers(body)
        return requests.post(URL, data=body, headers=h).status_code

    with ThreadPoolExecutor(max_workers=10) as pool:
        codes = list(pool.map(send_one, range(20)))

    print(f"[5. Rate Limit Flood]   Tổng 20 req -> 200 OK: {codes.count(200)} | 429 Blocked: {codes.count(429)}")


if __name__ == "__main__":
    print("=== BẮT ĐẦU KIỂM THỬ BẢO MẬT API (ĐỀ TÀI B14) ===")
    test_payload_tampering()
    test_replay_attack()
    test_expired_timestamp()
    test_missing_headers()
    print("--- Chờ 61 giây để reset cửa sổ Rate Limit (5 req/60s) trước khi test Flood ---")
    time.sleep(61)
    test_rate_limit_flood()