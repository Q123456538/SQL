import requests

BASE = "http://127.0.0.1:5000"


def post(path, data=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    r = requests.post(BASE + path, json=data, headers=headers)
    print(path, r.status_code, r.text)
    return r.json()


def get(path, token=None):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    r = requests.get(BASE + path, headers=headers)
    print(path, r.status_code, r.text)
    return r.json()


def delete(path, token=None):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    r = requests.delete(BASE + path, headers=headers)
    print(path, r.status_code, r.text)
    return r.json()


if __name__ == "__main__":
    # ========== 1. 注册测试账号 ==========
    post("/api/auth/register", {"username": "owner1", "password": "123456", "role": "owner"})
    post("/api/auth/register", {"username": "dm1", "password": "123456", "role": "dm"})
    post("/api/auth/register", {"username": "player1", "password": "123456", "role": "player"})
    post("/api/auth/register", {"username": "player2", "password": "123456", "role": "player"})

    # ========== 2. 初始化演示基础数据（门店/房间/剧本/DM档案） ==========
    post("/api/init-demo")

    # ========== 3. 登录拿 Token ==========
    owner_login = post("/api/auth/login", {"username": "owner1", "password": "123456"})
    player1_login = post("/api/auth/login", {"username": "player1", "password": "123456"})
    player2_login = post("/api/auth/login", {"username": "player2", "password": "123456"})

    owner_token = owner_login["data"]["access_token"]
    player1_token = player1_login["data"]["access_token"]
    player2_token = player2_login["data"]["access_token"]

    # ========== 4. 店长创建场次 ==========
    create = post("/api/sessions", {
        "script_id": 1,
        "room_id": 1,
        "dm_id": 1,
        "start_time": "2026-12-25T19:00:00",
        "end_time": "2026-12-25T22:00:00",
        "price": 88
    }, token=owner_token)

    # 如果场次已存在（重复运行脚本），这里可能拿不到 session_id，做个兜底
    if create.get("code") == 201:
        session_id = create["data"]["session_id"]
    else:
        sessions = get("/api/sessions")
        session_id = sessions["data"][-1]["session_id"]

    # ========== 5. 两个玩家报名 ==========
    post(f"/api/bookings/{session_id}", token=player1_token)
    post(f"/api/bookings/{session_id}", token=player2_token)

    # ========== 6. 查看场次详情 ==========
    get(f"/api/sessions/{session_id}")

    # ========== 7. 店长结账（此时人数达到下限 2 人，应成功） ==========
    post(f"/api/bookings/{session_id}/checkout", token=owner_token)

    # ========== 8. 查看订单、支付、审计日志 ==========
    get("/api/orders", token=owner_token)
    get("/api/payments", token=owner_token)
    get("/api/audit-logs", token=owner_token)