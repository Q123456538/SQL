import os
import uuid
from datetime import datetime, timedelta, date
from functools import wraps
from urllib.parse import quote_plus

from flask import Flask, request, g, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_jwt_extended import (
    JWTManager, create_access_token, get_jwt_identity,
    verify_jwt_in_request, get_jwt, jwt_required
)

# ==================== 配置 ====================
BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = "dev-secret-key"
    JWT_SECRET_KEY = "jwt-secret-key"
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=2)
    LOGIN_MAX_FAIL = 5
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ===== SQL Server 连接配置 =====
    SQLSERVER_SERVER = "localhost"
    SQLSERVER_DB = "script_kill_db"
    SQLSERVER_USER = "sa"
    SQLSERVER_PASSWORD = "123456"
    SQLSERVER_DRIVER = "ODBC Driver 17 for SQL Server"

    _params = quote_plus(
        f"DRIVER={{{SQLSERVER_DRIVER}}};"
        f"SERVER={SQLSERVER_SERVER};"
        f"DATABASE={SQLSERVER_DB};"
        f"UID={SQLSERVER_USER};"
        f"PWD={SQLSERVER_PASSWORD};"
        "TrustServerCertificate=yes;"
        "Encrypt=no;"
    )
    SQLALCHEMY_DATABASE_URI = f"mssql+pyodbc:///?odbc_connect={_params}"


# ==================== 初始化 ====================
db = SQLAlchemy()
bcrypt = Bcrypt()
jwt = JWTManager()
REVOKED_JTI = set()


# ==================== 13张表模型（完全按 .sql） ====================
class SysUser(db.Model):
    __tablename__ = "sys_user"
    user_id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    real_name = db.Column(db.String(50))
    phone = db.Column(db.String(20))
    email = db.Column(db.String(100))
    gender = db.Column(db.SmallInteger, default=0)
    status = db.Column(db.SmallInteger, default=1)
    failed_logins = db.Column(db.SmallInteger, default=0)
    last_login_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)


class SysRole(db.Model):
    __tablename__ = "sys_role"
    role_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    role_code = db.Column(db.String(30), unique=True, nullable=False)
    role_name = db.Column(db.String(50), nullable=False)
    description = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Store(db.Model):
    __tablename__ = "store"
    store_id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    store_code = db.Column(db.String(30), unique=True, nullable=False)
    store_name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(200))
    phone = db.Column(db.String(20))
    business_hours = db.Column(db.String(100))
    status = db.Column(db.SmallInteger, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)


class SysUserRole(db.Model):
    __tablename__ = "sys_user_role"
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("sys_user.user_id"), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey("sys_role.role_id"), nullable=False)
    store_id = db.Column(db.BigInteger, default=0)
    granted_at = db.Column(db.DateTime, default=datetime.utcnow)


class Script(db.Model):
    __tablename__ = "script"
    script_id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    store_id = db.Column(db.BigInteger, db.ForeignKey("store.store_id"), nullable=False)
    script_name = db.Column(db.String(100), nullable=False)
    script_type = db.Column(db.String(30), nullable=False)
    min_players = db.Column(db.SmallInteger, nullable=False)
    max_players = db.Column(db.SmallInteger, nullable=False)
    duration_min = db.Column(db.SmallInteger, nullable=False)
    difficulty = db.Column(db.SmallInteger, default=3)
    price = db.Column(db.Numeric(10, 2))
    description = db.Column(db.Text)
    cover_url = db.Column(db.String(255))
    status = db.Column(db.SmallInteger, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)


class ScriptRole(db.Model):
    __tablename__ = "script_role"
    role_id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    script_id = db.Column(db.BigInteger, db.ForeignKey("script.script_id"), nullable=False)
    role_name = db.Column(db.String(50), nullable=False)
    gender_limit = db.Column(db.SmallInteger, default=0)
    is_core = db.Column(db.SmallInteger, default=0)
    description = db.Column(db.String(500))


class Room(db.Model):
    __tablename__ = "room"
    room_id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    store_id = db.Column(db.BigInteger, db.ForeignKey("store.store_id"), nullable=False)
    room_name = db.Column(db.String(50), nullable=False)
    capacity = db.Column(db.SmallInteger, nullable=False)
    room_type = db.Column(db.String(30))
    status = db.Column(db.SmallInteger, default=1)


class Dm(db.Model):
    __tablename__ = "dm"
    dm_id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("sys_user.user_id"), nullable=False)
    store_id = db.Column(db.BigInteger, db.ForeignKey("store.store_id"), nullable=False)
    dm_level = db.Column(db.SmallInteger, default=1)
    specialty = db.Column(db.String(100))
    status = db.Column(db.SmallInteger, default=1)
    joined_at = db.Column(db.Date)


class GameSession(db.Model):
    __tablename__ = "game_session"
    session_id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    session_no = db.Column(db.String(30), unique=True, nullable=False)
    store_id = db.Column(db.BigInteger, db.ForeignKey("store.store_id"), nullable=False)
    script_id = db.Column(db.BigInteger, db.ForeignKey("script.script_id"), nullable=False)
    room_id = db.Column(db.BigInteger, db.ForeignKey("room.room_id"), nullable=False)
    dm_id = db.Column(db.BigInteger, db.ForeignKey("dm.dm_id"))
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    min_players = db.Column(db.SmallInteger, nullable=False)
    max_players = db.Column(db.SmallInteger, nullable=False)
    current_players = db.Column(db.SmallInteger, default=0)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.SmallInteger, default=0)
    signup_deadline = db.Column(db.DateTime)
    note = db.Column(db.String(200))
    created_by = db.Column(db.BigInteger)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)


class SessionPlayer(db.Model):
    __tablename__ = "session_player"
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    session_id = db.Column(db.BigInteger, db.ForeignKey("game_session.session_id"), nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey("sys_user.user_id"), nullable=False)
    script_role_id = db.Column(db.BigInteger)
    signup_time = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.SmallInteger, default=1)
    checkin_time = db.Column(db.DateTime)


class Orders(db.Model):
    __tablename__ = "orders"
    order_id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    order_no = db.Column(db.String(40), unique=True, nullable=False)
    session_id = db.Column(db.BigInteger, db.ForeignKey("game_session.session_id"), nullable=False)
    user_id = db.Column(db.BigInteger, db.ForeignKey("sys_user.user_id"), nullable=False)
    seats = db.Column(db.SmallInteger, default=1)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    discount = db.Column(db.Numeric(10, 2), default=0)
    payable = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.SmallInteger, default=0)
    paid_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)


class Payment(db.Model):
    __tablename__ = "payment"
    payment_id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    payment_no = db.Column(db.String(40), unique=True, nullable=False)
    order_id = db.Column(db.BigInteger, db.ForeignKey("orders.order_id"), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    pay_method = db.Column(db.SmallInteger, nullable=False)
    status = db.Column(db.SmallInteger, default=0)
    paid_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class AuditLog(db.Model):
    __tablename__ = "audit_log"
    log_id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger)
    username = db.Column(db.String(50))
    action = db.Column(db.String(50), nullable=False)
    target_table = db.Column(db.String(50))
    target_id = db.Column(db.String(50))
    detail = db.Column(db.Text)
    ip_addr = db.Column(db.String(50))
    result = db.Column(db.SmallInteger, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# ==================== 工具函数 ====================
def success(data=None, msg="success", code=0, http_status=200):
    return jsonify({"code": code, "msg": msg, "data": data}), http_status


def error(msg="error", code=1, http_status=400):
    return jsonify({"code": code, "msg": msg, "data": None}), http_status


def require_fields(data, fields):
    missing = [f for f in fields if data.get(f) in (None, "")]
    if missing:
        raise ValueError("缺少字段: " + ", ".join(missing))


def parse_dt(value, name):
    try:
        return datetime.fromisoformat(value)
    except Exception:
        raise ValueError(f"{name} 格式错误，应为 ISO 格式如 2026-01-01T19:00:00")


def write_audit(action, user=None, target_table=None, target_id=None, detail=None, result=1):
    db.session.add(AuditLog(
        user_id=user.user_id if user else None,
        username=user.username if user else None,
        action=action,
        target_table=target_table,
        target_id=str(target_id) if target_id is not None else None,
        detail=detail,
        ip_addr=request.remote_addr if request else None,
        result=result,
    ))
    db.session.commit()


def get_roles(user_id):
    rows = (
        db.session.query(SysRole.role_code)
        .join(SysUserRole, SysUserRole.role_id == SysRole.role_id)
        .filter(SysUserRole.user_id == user_id).all()
    )
    return [r[0] for r in rows]


def role_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            verify_jwt_in_request()
            uid = int(get_jwt_identity())
            u = db.session.get(SysUser, uid)
            if not u:
                return error("用户不存在", 401, 401)
            codes = get_roles(u.user_id)
            if not any(c in roles for c in codes):
                return error("无权限", 403, 403)
            g.current_user = u
            g.current_roles = codes
            return fn(*a, **kw)
        return wrapper
    return deco


# ==================== Flask 初始化 ====================
app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)
bcrypt.init_app(app)
jwt.init_app(app)


# ==================== 首页根路由 ====================
@app.get("/")
def index():
    return success({
        "service": "script_kill_backend",
        "status": "running",
        "apis": [
            "POST   /api/auth/register",
            "POST   /api/auth/login",
            "POST   /api/auth/logout",
            "POST   /api/sessions",
            "GET    /api/sessions",
            "GET    /api/sessions/<session_id>",
            "POST   /api/bookings/<session_id>",
            "DELETE /api/bookings/<session_id>",
            "POST   /api/bookings/<session_id>/checkout",
            "GET    /api/my/bookings",
            "GET    /api/stores",
            "GET    /api/rooms",
            "GET    /api/scripts",
            "GET    /api/scripts/<script_id>/roles",
            "GET    /api/dms",
            "GET    /api/orders",
            "GET    /api/payments",
            "GET    /api/audit-logs",
            "POST   /api/init-demo",
        ]
    }, "服务运行中")


# ==================== 认证接口 ====================
@app.post("/api/auth/register")
def register():
    try:
        data = request.get_json() or {}
        require_fields(data, ["username", "password"])
        if SysUser.query.filter_by(username=data["username"]).first():
            return error("用户名已存在", 409, 409)

        u = SysUser(
            username=data["username"],
            password_hash=bcrypt.generate_password_hash(data["password"]).decode(),
            real_name=data.get("real_name"),
            phone=data.get("phone"),
        )
        db.session.add(u)
        db.session.flush()

        role_code = data.get("role", "player")
        r = SysRole.query.filter_by(role_code=role_code).first()
        if not r:
            r = SysRole(role_code=role_code, role_name=role_code)
            db.session.add(r)
            db.session.flush()
        db.session.add(SysUserRole(user_id=u.user_id, role_id=r.role_id, store_id=0))
        db.session.commit()
        write_audit("register", u, "sys_user", u.user_id)
        return success({"user_id": u.user_id}, "注册成功", 201)
    except ValueError as e:
        db.session.rollback()
        return error(str(e), 400, 400)


@app.post("/api/auth/login")
def login():
    try:
        data = request.get_json() or {}
        require_fields(data, ["username", "password"])
        u = SysUser.query.filter_by(username=data["username"]).first()
        if not u:
            return error("用户名或密码错误", 401, 401)

        if (u.failed_logins or 0) >= app.config["LOGIN_MAX_FAIL"]:
            return error("连续失败过多，账号已锁定，请联系管理员", 423, 423)

        if not bcrypt.check_password_hash(u.password_hash, data["password"]):
            u.failed_logins = (u.failed_logins or 0) + 1
            db.session.commit()
            return error("用户名或密码错误", 401, 401)

        u.failed_logins = 0
        u.last_login_at = datetime.utcnow()
        db.session.commit()

        codes = get_roles(u.user_id)
        role_code = codes[0] if codes else "player"
        token = create_access_token(identity=str(u.user_id), additional_claims={"role": role_code})
        write_audit("login", u, "sys_user", u.user_id)
        return success({"access_token": token, "role": role_code, "user_id": u.user_id})
    except ValueError as e:
        return error(str(e), 400, 400)


@app.post("/api/auth/logout")
@jwt_required()
def logout():
    jti = get_jwt().get("jti")
    if jti:
        REVOKED_JTI.add(jti)
    return success(msg="退出成功")


# ==================== 辅助查询接口 ====================
@app.get("/api/stores")
def list_stores():
    rows = Store.query.order_by(Store.store_id).all()
    return success([{
        "store_id": s.store_id,
        "store_code": s.store_code,
        "store_name": s.store_name,
        "address": s.address,
        "phone": s.phone,
        "business_hours": s.business_hours,
        "status": s.status,
    } for s in rows])


@app.get("/api/rooms")
def list_rooms():
    rows = Room.query.order_by(Room.room_id).all()
    return success([{
        "room_id": r.room_id,
        "store_id": r.store_id,
        "room_name": r.room_name,
        "capacity": r.capacity,
        "room_type": r.room_type,
        "status": r.status,
    } for r in rows])


@app.get("/api/scripts")
def list_scripts():
    rows = Script.query.order_by(Script.script_id).all()
    return success([{
        "script_id": s.script_id,
        "store_id": s.store_id,
        "script_name": s.script_name,
        "script_type": s.script_type,
        "min_players": s.min_players,
        "max_players": s.max_players,
        "duration_min": s.duration_min,
        "difficulty": s.difficulty,
        "price": float(s.price) if s.price is not None else None,
        "status": s.status,
    } for s in rows])


@app.get("/api/scripts/<int:script_id>/roles")
def list_script_roles(script_id):
    rows = ScriptRole.query.filter_by(script_id=script_id).order_by(ScriptRole.role_id).all()
    return success([{
        "role_id": r.role_id,
        "script_id": r.script_id,
        "role_name": r.role_name,
        "gender_limit": r.gender_limit,
        "is_core": r.is_core,
        "description": r.description,
    } for r in rows])


@app.get("/api/dms")
def list_dms():
    rows = Dm.query.order_by(Dm.dm_id).all()
    return success([{
        "dm_id": d.dm_id,
        "user_id": d.user_id,
        "store_id": d.store_id,
        "dm_level": d.dm_level,
        "specialty": d.specialty,
        "status": d.status,
    } for d in rows])


# ==================== 场次接口 ====================
@app.post("/api/sessions")
@role_required("owner", "dm")
def create_session():
    try:
        data = request.get_json() or {}
        require_fields(data, ["script_id", "room_id", "start_time", "end_time", "price"])
        st = parse_dt(data["start_time"], "start_time")
        et = parse_dt(data["end_time"], "end_time")
        if et <= st:
            return error("结束时间必须晚于开始时间", 400, 400)

        room = db.session.get(Room, data["room_id"])
        if not room:
            return error("房间不存在", 404, 404)
        script = db.session.get(Script, data["script_id"])
        if not script:
            return error("剧本不存在", 404, 404)

        dm_id = data.get("dm_id")
        # 房间或 DM 时间冲突校验
        q = GameSession.query.filter(
            GameSession.status != 3,
            GameSession.start_time < et,
            GameSession.end_time > st,
            db.or_(GameSession.room_id == data["room_id"], GameSession.dm_id == dm_id)
        )
        conflict = q.first()
        if conflict:
            return error(f"时间冲突，场次ID={conflict.session_id}", 409, 409)

        session_no = f"S{datetime.utcnow().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:4].upper()}"
        s = GameSession(
            session_no=session_no,
            store_id=room.store_id,
            script_id=script.script_id,
            room_id=room.room_id,
            dm_id=dm_id,
            start_time=st,
            end_time=et,
            min_players=data.get("min_players", script.min_players),
            max_players=min(data.get("max_players", script.max_players), room.capacity),
            current_players=0,
            price=data["price"],
            status=0,
            created_by=g.current_user.user_id,
        )
        db.session.add(s)
        db.session.commit()
        write_audit("create_session", g.current_user, "game_session", s.session_id)
        return success({"session_id": s.session_id, "session_no": s.session_no}, "创建成功", 201)
    except ValueError as e:
        db.session.rollback()
        return error(str(e), 400, 400)


@app.get("/api/sessions")
def list_sessions():
    rows = GameSession.query.order_by(GameSession.start_time).all()
    return success([{
        "session_id": s.session_id,
        "session_no": s.session_no,
        "status": s.status,
        "current_players": s.current_players,
        "min_players": s.min_players,
        "max_players": s.max_players,
        "start_time": s.start_time.isoformat(),
        "end_time": s.end_time.isoformat(),
        "price": float(s.price) if s.price is not None else 0,
    } for s in rows])


@app.get("/api/sessions/<int:session_id>")
def get_session_detail(session_id):
    s = db.session.get(GameSession, session_id)
    if not s:
        return error("场次不存在", 404, 404)
    players = (
        db.session.query(SessionPlayer, SysUser)
        .join(SysUser, SysUser.user_id == SessionPlayer.user_id)
        .filter(SessionPlayer.session_id == session_id)
        .all()
    )
    return success({
        "session_id": s.session_id,
        "session_no": s.session_no,
        "store_id": s.store_id,
        "script_id": s.script_id,
        "room_id": s.room_id,
        "dm_id": s.dm_id,
        "start_time": s.start_time.isoformat(),
        "end_time": s.end_time.isoformat(),
        "min_players": s.min_players,
        "max_players": s.max_players,
        "current_players": s.current_players,
        "price": float(s.price) if s.price is not None else 0,
        "status": s.status,
        "players": [{
            "user_id": u.user_id,
            "username": u.username,
            "real_name": u.real_name,
            "status": sp.status,
            "signup_time": sp.signup_time.isoformat() if sp.signup_time else None,
        } for sp, u in players]
    })


@app.get("/api/my/bookings")
@jwt_required()
def my_bookings():
    uid = int(get_jwt_identity())
    rows = (
        db.session.query(SessionPlayer, GameSession)
        .join(GameSession, GameSession.session_id == SessionPlayer.session_id)
        .filter(SessionPlayer.user_id == uid)
        .order_by(GameSession.start_time.desc())
        .all()
    )
    return success([{
        "session_id": s.session_id,
        "session_no": s.session_no,
        "start_time": s.start_time.isoformat(),
        "end_time": s.end_time.isoformat(),
        "session_status": s.status,
        "player_status": sp.status,
        "price": float(s.price) if s.price is not None else 0,
    } for sp, s in rows])


# ==================== 报名/取消/结账 ====================
@app.post("/api/bookings/<int:session_id>")
@jwt_required()
def book(session_id):
    uid = int(get_jwt_identity())
    s = db.session.get(GameSession, session_id)
    if not s:
        return error("场次不存在", 404, 404)
    if s.status in (2, 3):
        return error("场次已开本或取消", 400, 400)

    ex = SessionPlayer.query.filter_by(session_id=session_id, user_id=uid).first()
    if ex and ex.status == 1:
        return error("已报名", 400, 400)

    if (s.current_players or 0) >= s.max_players:
        return error("已满员", 400, 400)

    if ex:
        ex.status = 1
    else:
        db.session.add(SessionPlayer(session_id=session_id, user_id=uid, status=1))

    s.current_players = (s.current_players or 0) + 1
    if s.current_players >= s.max_players:
        s.status = 1
    db.session.commit()
    return success({"current_players": s.current_players, "status": s.status}, "报名成功")


@app.delete("/api/bookings/<int:session_id>")
@jwt_required()
def cancel(session_id):
    uid = int(get_jwt_identity())
    b = SessionPlayer.query.filter_by(session_id=session_id, user_id=uid, status=1).first()
    if not b:
        return error("未找到报名", 400, 400)
    b.status = 0
    s = db.session.get(GameSession, session_id)
    s.current_players = max(0, (s.current_players or 0) - 1)
    if s.status == 1 and s.current_players < s.max_players:
        s.status = 0
    db.session.commit()
    return success({"current_players": s.current_players, "below_min": s.current_players < s.min_players}, "取消成功")


@app.post("/api/bookings/<int:session_id>/checkout")
@role_required("owner", "dm")
def checkout(session_id):
    s = db.session.get(GameSession, session_id)
    if not s:
        return error("场次不存在", 404, 404)
    if s.status == 3:
        return error("场次已取消", 400, 400)
    if (s.current_players or 0) < s.min_players:
        return error("人数不足下限，无法结账", 400, 400)

    players = SessionPlayer.query.filter_by(session_id=session_id, status=1).all()
    total = 0
    for p in players:
        p.status = 2  # 已确认/已结账
        order = Orders(
            order_no=f"O{datetime.utcnow().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:4].upper()}",
            session_id=session_id,
            user_id=p.user_id,
            seats=1,
            amount=s.price,
            discount=0,
            payable=s.price,
            status=1,
            paid_at=datetime.utcnow(),
        )
        db.session.add(order)
        db.session.flush()

        db.session.add(Payment(
            payment_no=f"P{datetime.utcnow().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:4].upper()}",
            order_id=order.order_id,
            amount=s.price,
            pay_method=1,
            status=1,
            paid_at=datetime.utcnow(),
        ))
        total += float(s.price or 0)

    s.status = 3  # 结束
    db.session.commit()
    return success({"total": total, "count": len(players)}, "结账成功")


# ==================== 订单/支付/审计查询（管理端） ====================
@app.get("/api/orders")
@role_required("owner", "dm")
def list_orders():
    rows = Orders.query.order_by(Orders.order_id.desc()).all()
    return success([{
        "order_id": o.order_id,
        "order_no": o.order_no,
        "session_id": o.session_id,
        "user_id": o.user_id,
        "seats": o.seats,
        "amount": float(o.amount) if o.amount is not None else 0,
        "discount": float(o.discount) if o.discount is not None else 0,
        "payable": float(o.payable) if o.payable is not None else 0,
        "status": o.status,
        "paid_at": o.paid_at.isoformat() if o.paid_at else None,
    } for o in rows])


@app.get("/api/payments")
@role_required("owner", "dm")
def list_payments():
    rows = Payment.query.order_by(Payment.payment_id.desc()).all()
    return success([{
        "payment_id": p.payment_id,
        "payment_no": p.payment_no,
        "order_id": p.order_id,
        "amount": float(p.amount) if p.amount is not None else 0,
        "pay_method": p.pay_method,
        "status": p.status,
        "paid_at": p.paid_at.isoformat() if p.paid_at else None,
    } for p in rows])


@app.get("/api/audit-logs")
@role_required("owner")
def list_audit_logs():
    rows = AuditLog.query.order_by(AuditLog.log_id.desc()).limit(200).all()
    return success([{
        "log_id": a.log_id,
        "user_id": a.user_id,
        "username": a.username,
        "action": a.action,
        "target_table": a.target_table,
        "target_id": a.target_id,
        "detail": a.detail,
        "ip_addr": a.ip_addr,
        "result": a.result,
        "created_at": a.created_at.isoformat() if a.created_at else None,
    } for a in rows])


# ==================== 初始化演示基础数据 ====================
@app.post("/api/init-demo")
def init_demo():
    try:
        # 角色
        for code, name in [("owner", "店长"), ("dm", "主持人"), ("player", "玩家")]:
            if not SysRole.query.filter_by(role_code=code).first():
                db.session.add(SysRole(role_code=code, role_name=name))
        db.session.commit()

        # 门店
        store = Store.query.filter_by(store_code="S001").first()
        if not store:
            store = Store(
                store_code="S001",
                store_name="示例剧本杀门店",
                address="测试路1号",
                phone="13800000000",
                business_hours="10:00-24:00",
                status=1
            )
            db.session.add(store)
            db.session.commit()

        # 房间
        room = Room.query.filter_by(store_id=store.store_id, room_name="房间A").first()
        if not room:
            room = Room(store_id=store.store_id, room_name="房间A", capacity=6, room_type="标准房", status=1)
            db.session.add(room)
            db.session.commit()

        # 剧本
        script = Script.query.filter_by(store_id=store.store_id, script_name="测试剧本").first()
        if not script:
            script = Script(
                store_id=store.store_id,
                script_name="测试剧本",
                script_type="推理",
                min_players=2,
                max_players=4,
                duration_min=180,
                difficulty=3,
                price=88.00,
                description="用于课程设计演示",
                status=1
            )
            db.session.add(script)
            db.session.commit()

        # 剧本角色
        if not ScriptRole.query.filter_by(script_id=script.script_id).first():
            db.session.add_all([
                ScriptRole(script_id=script.script_id, role_name="角色1", is_core=1, description="核心角色"),
                ScriptRole(script_id=script.script_id, role_name="角色2", is_core=0, description="普通角色"),
            ])
            db.session.commit()

        # DM 档案（若 dm1 已注册）
        dm_user = SysUser.query.filter_by(username="dm1").first()
        if dm_user and not Dm.query.filter_by(user_id=dm_user.user_id).first():
            db.session.add(Dm(
                user_id=dm_user.user_id,
                store_id=store.store_id,
                dm_level=3,
                specialty="推理本",
                status=1,
                joined_at=date.today()
            ))
            db.session.commit()

        return success({
            "store_id": store.store_id,
            "room_id": room.room_id,
            "script_id": script.script_id
        }, "演示数据初始化完成")
    except Exception as e:
        db.session.rollback()
        return error(str(e), 500, 500)


# ==================== JWT 失效 ====================
@jwt.token_in_blocklist_loader
def token_revoked(jwt_header, jwt_payload):
    return jwt_payload.get("jti") in REVOKED_JTI


# ==================== 入口 ====================
if __name__ == "__main__":
    with app.app_context():
        # 启动时自动检查并初始化基础数据
        try:
            store = Store.query.filter_by(store_code="S001").first()
            if not store:
                store = Store(store_code="S001", store_name="示例剧本杀门店", status=1)
                db.session.add(store)
                db.session.commit()
            room = Room.query.filter_by(room_name="房间A").first()
            if not room:
                db.session.add(Room(store_id=store.store_id, room_name="房间A", capacity=6, status=1))
            script = Script.query.filter_by(script_name="测试剧本").first()
            if not script:
                db.session.add(Script(
                    store_id=store.store_id, script_name="测试剧本", script_type="推理",
                    min_players=2, max_players=4, duration_min=180, difficulty=3, price=88, status=1
                ))
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            print("初始化演示数据失败:", e)

    app.run(debug=True, host="127.0.0.1", port=5000)