# 🚚 搬到打卡系統：這個檔案用來連接 ApolloBackendService
from __future__ import annotations
import httpx

class BackendClient:
    def __init__(self, base_url: str, service_token: str):
        self.base_url = base_url.rstrip("/")
        self.service_token = service_token
        self.client = None

    def close(self):
        if self.client:
            self.client.close()
            self.client = None

    def connect(self):
        self.client = httpx.Client(timeout=20.0)

    def get_punch_today_list(self, date: str | None = None, period: str = "morning") -> list[dict]:
        if self.client is None:
            self.connect()
        
        headers = {"X-Service-Token": self.service_token}
        params = {"period": period}
        if date:
            params["date"] = date
        resp = self.client.get(f"{self.base_url}/service/punch-today", headers=headers, params=params)
        resp.raise_for_status()
        return resp.json()

    def should_punch_today(self, date: str | None = None) -> dict:
        if self.client is None:
            self.connect()
        
        headers = {"X-Service-Token": self.service_token}
        params = {}
        if date:
            params["date"] = date

        resp = self.client.get(f"{self.base_url}/service/should-punch-today", headers=headers, params=params)
        resp.raise_for_status()
        return resp.json()

    def report_punch_result(self, user_id: int, date: str, period: str, status: str, reason: str | None=None, message: str | None=None):
        if self.client is None:
            self.connect()
        
        headers = {"X-Service-Token": self.service_token}
        payload = {"user_id": user_id, "date": date, "period": period, "status": status, "reason": reason, "message": message}
        resp = self.client.post(f"{self.base_url}/service/punch-result", headers=headers, json=payload)
        resp.raise_for_status()

    def get_test_punch(self, user_id: int) -> dict:
        if self.client is None:
            self.connect()
        
        headers = {"X-Service-Token": self.service_token}
        params = {"user_id": user_id}
        resp = self.client.get(f"{self.base_url}/service/test-punch", headers=headers, params=params)
        resp.raise_for_status()
        return resp.json()