-- =============================================================
-- 剧本杀门店组局与场次调度系统
-- =============================================================

IF DB_ID(N'script_kill_db') IS NULL
BEGIN
    CREATE DATABASE script_kill_db;
END
GO

USE script_kill_db;
GO

-- -------------------------------------------------------------
-- 1. 系统用户表
-- -------------------------------------------------------------
CREATE TABLE sys_user (
  user_id           BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  username          NVARCHAR(50)  NOT NULL,
  password_hash     NVARCHAR(255) NOT NULL,
  real_name         NVARCHAR(50)  NULL,
  phone             NVARCHAR(20)  NULL,
  email             NVARCHAR(100) NULL,
  gender            TINYINT       NOT NULL DEFAULT 0,
  status            TINYINT       NOT NULL DEFAULT 1,
  failed_logins     TINYINT       NOT NULL DEFAULT 0,
  last_login_at     DATETIME      NULL,
  created_at        DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at        DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uk_username UNIQUE (username),
  CONSTRAINT chk_user_gender   CHECK (gender IN (0,1,2)),
  CONSTRAINT chk_user_status   CHECK (status IN (0,1,2)),
  CONSTRAINT chk_failed_logins CHECK (failed_logins BETWEEN 0 AND 10)
);
GO

-- 手机号唯一但允许多个 NULL（SQL Server 需用筛选唯一索引）
CREATE UNIQUE INDEX uk_phone ON sys_user(phone) WHERE phone IS NOT NULL;
GO

-- -------------------------------------------------------------
-- 2. 系统角色表
-- -------------------------------------------------------------
CREATE TABLE sys_role (
  role_id     INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  role_code   NVARCHAR(30)  NOT NULL,
  role_name   NVARCHAR(50)  NOT NULL,
  description NVARCHAR(200) NULL,
  created_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uk_role_code UNIQUE (role_code)
);
GO

-- -------------------------------------------------------------
-- 3. 门店表
-- -------------------------------------------------------------
CREATE TABLE store (
  store_id       BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  store_code     NVARCHAR(30)  NOT NULL,
  store_name     NVARCHAR(100) NOT NULL,
  address        NVARCHAR(200) NULL,
  phone          NVARCHAR(20)  NULL,
  business_hours NVARCHAR(100) NULL,
  status         TINYINT       NOT NULL DEFAULT 1,
  created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uk_store_code UNIQUE (store_code),
  CONSTRAINT chk_store_status CHECK (status IN (0,1))
);
GO

-- -------------------------------------------------------------
-- 4. 用户角色关联表（store_id=0 表示全局角色）
-- -------------------------------------------------------------
CREATE TABLE sys_user_role (
  id         BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  user_id    BIGINT NOT NULL,
  role_id    INT    NOT NULL,
  store_id   BIGINT NOT NULL DEFAULT 0,
  granted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uk_user_role_store UNIQUE (user_id, role_id, store_id),
  CONSTRAINT chk_ur_store CHECK (store_id >= 0),
  CONSTRAINT fk_ur_user FOREIGN KEY (user_id) REFERENCES sys_user(user_id) ON DELETE CASCADE,
  CONSTRAINT fk_ur_role FOREIGN KEY (role_id) REFERENCES sys_role(role_id) ON DELETE NO ACTION
);
GO
CREATE INDEX idx_role ON sys_user_role(role_id);
GO

-- -------------------------------------------------------------
-- 5. 剧本表
-- -------------------------------------------------------------
CREATE TABLE script (
  script_id       BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  store_id        BIGINT NOT NULL,
  script_name     NVARCHAR(100) NOT NULL,
  script_type     NVARCHAR(30)  NOT NULL,
  min_players     TINYINT       NOT NULL,
  max_players     TINYINT       NOT NULL,
  duration_min    SMALLINT      NOT NULL,
  difficulty      TINYINT       NULL DEFAULT 3,
  price           DECIMAL(10,2) NULL,
  description     NVARCHAR(MAX) NULL,
  cover_url       NVARCHAR(255) NULL,
  status          TINYINT       NOT NULL DEFAULT 1,
  created_at      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uk_store_script UNIQUE (store_id, script_name),
  CONSTRAINT chk_script_players CHECK (min_players >= 2 AND max_players >= min_players AND max_players <= 20),
  CONSTRAINT chk_script_diff    CHECK (difficulty BETWEEN 1 AND 5),
  CONSTRAINT chk_script_dur     CHECK (duration_min BETWEEN 30 AND 600),
  CONSTRAINT chk_script_price   CHECK (price IS NULL OR price >= 0),
  CONSTRAINT chk_script_status  CHECK (status IN (0,1)),
  CONSTRAINT fk_script_store FOREIGN KEY (store_id) REFERENCES store(store_id) ON DELETE NO ACTION
);
GO
CREATE INDEX idx_script_type ON script(script_type);
GO

-- -------------------------------------------------------------
-- 6. 剧本角色表
-- -------------------------------------------------------------
CREATE TABLE script_role (
  role_id      BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  script_id    BIGINT NOT NULL,
  role_name    NVARCHAR(50)  NOT NULL,
  gender_limit TINYINT       NULL DEFAULT 0,
  is_core      TINYINT       NULL DEFAULT 0,
  description  NVARCHAR(500) NULL,
  CONSTRAINT uk_script_role UNIQUE (script_id, role_name),
  CONSTRAINT chk_role_gender CHECK (gender_limit IN (0,1,2)),
  CONSTRAINT chk_role_core   CHECK (is_core IN (0,1)),
  CONSTRAINT fk_sr_script FOREIGN KEY (script_id) REFERENCES script(script_id) ON DELETE CASCADE
);
GO

-- -------------------------------------------------------------
-- 7. 房间表
-- -------------------------------------------------------------
CREATE TABLE room (
  room_id    BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  store_id   BIGINT NOT NULL,
  room_name  NVARCHAR(50) NOT NULL,
  capacity   TINYINT      NOT NULL,
  room_type  NVARCHAR(30) NULL,
  status     TINYINT      NOT NULL DEFAULT 1,
  CONSTRAINT uk_store_room UNIQUE (store_id, room_name),
  CONSTRAINT chk_room_capacity CHECK (capacity BETWEEN 2 AND 30),
  CONSTRAINT chk_room_status   CHECK (status IN (0,1)),
  CONSTRAINT fk_room_store FOREIGN KEY (store_id) REFERENCES store(store_id) ON DELETE NO ACTION
);
GO

-- -------------------------------------------------------------
-- 8. DM 主持人档案表
-- -------------------------------------------------------------
CREATE TABLE dm (
  dm_id      BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  user_id    BIGINT NOT NULL,
  store_id   BIGINT NOT NULL,
  dm_level   TINYINT       NULL DEFAULT 1,
  specialty  NVARCHAR(100) NULL,
  status     TINYINT       NOT NULL DEFAULT 1,
  joined_at  DATE          NULL,
  CONSTRAINT uk_dm_user UNIQUE (user_id),
  CONSTRAINT chk_dm_level  CHECK (dm_level BETWEEN 1 AND 5),
  CONSTRAINT chk_dm_status CHECK (status IN (0,1)),
  CONSTRAINT fk_dm_user  FOREIGN KEY (user_id)  REFERENCES sys_user(user_id) ON DELETE NO ACTION,
  CONSTRAINT fk_dm_store FOREIGN KEY (store_id) REFERENCES store(store_id)   ON DELETE NO ACTION
);
GO
CREATE INDEX idx_dm_store ON dm(store_id);
GO

-- -------------------------------------------------------------
-- 9. 场次表（核心调度表）
-- -------------------------------------------------------------
CREATE TABLE game_session (
  session_id      BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  session_no      NVARCHAR(30) NOT NULL,
  store_id        BIGINT NOT NULL,
  script_id       BIGINT NOT NULL,
  room_id         BIGINT NOT NULL,
  dm_id           BIGINT NULL,
  start_time      DATETIME NOT NULL,
  end_time        DATETIME NOT NULL,
  min_players     TINYINT  NOT NULL,
  max_players     TINYINT  NOT NULL,
  current_players TINYINT  NOT NULL DEFAULT 0,
  price           DECIMAL(10,2) NOT NULL,
  status          TINYINT  NOT NULL DEFAULT 0,
  signup_deadline DATETIME NULL,
  note            NVARCHAR(200) NULL,
  created_by      BIGINT NULL,
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uk_session_no UNIQUE (session_no),
  CONSTRAINT chk_session_players CHECK (current_players >= 0 AND min_players >= 2 AND max_players >= min_players AND current_players <= max_players),
  CONSTRAINT chk_session_time    CHECK (end_time > start_time),
  CONSTRAINT chk_session_status  CHECK (status IN (0,1,2,3)),
  CONSTRAINT chk_session_price   CHECK (price >= 0),
  CONSTRAINT fk_gs_store   FOREIGN KEY (store_id)   REFERENCES store(store_id)    ON DELETE NO ACTION,
  CONSTRAINT fk_gs_script  FOREIGN KEY (script_id)  REFERENCES script(script_id)  ON DELETE NO ACTION,
  CONSTRAINT fk_gs_room    FOREIGN KEY (room_id)    REFERENCES room(room_id)      ON DELETE NO ACTION,
  CONSTRAINT fk_gs_dm      FOREIGN KEY (dm_id)      REFERENCES dm(dm_id)          ON DELETE NO ACTION,
  CONSTRAINT fk_gs_creator FOREIGN KEY (created_by) REFERENCES sys_user(user_id)  ON DELETE SET NULL
);
GO
CREATE INDEX idx_store_time ON game_session(store_id, start_time);
CREATE INDEX idx_gs_room_time ON game_session(room_id, start_time, end_time);
CREATE INDEX idx_gs_dm_time ON game_session(dm_id, start_time, end_time);
CREATE INDEX idx_session_status ON game_session(status);
CREATE INDEX idx_session_script ON game_session(script_id);
GO

-- -------------------------------------------------------------
-- 10. 场次报名/组局成员表
-- -------------------------------------------------------------
CREATE TABLE session_player (
  id             BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  session_id     BIGINT NOT NULL,
  user_id        BIGINT NOT NULL,
  script_role_id BIGINT NULL,
  signup_time    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  status         TINYINT  NOT NULL DEFAULT 1,
  checkin_time   DATETIME NULL,
  CONSTRAINT uk_session_user UNIQUE (session_id, user_id),
  CONSTRAINT chk_sp_status CHECK (status IN (0,1,2,3)),
  CONSTRAINT fk_sp_session FOREIGN KEY (session_id)     REFERENCES game_session(session_id) ON DELETE CASCADE,
  CONSTRAINT fk_sp_user    FOREIGN KEY (user_id)        REFERENCES sys_user(user_id)        ON DELETE NO ACTION,
  CONSTRAINT fk_sp_role    FOREIGN KEY (script_role_id) REFERENCES script_role(role_id)     ON DELETE SET NULL
);
GO
-- 同一场次同一剧本角色只能分给一人；NULL 可重复（SQL Server 用筛选唯一索引）
CREATE UNIQUE INDEX uk_session_script_role
  ON session_player(session_id, script_role_id)
  WHERE script_role_id IS NOT NULL;
CREATE INDEX idx_sp_user ON session_player(user_id);
GO

-- -------------------------------------------------------------
-- 11. 订单表
-- -------------------------------------------------------------
CREATE TABLE orders (
  order_id   BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  order_no   NVARCHAR(40) NOT NULL,
  session_id BIGINT NOT NULL,
  user_id    BIGINT NOT NULL,
  seats      TINYINT NOT NULL DEFAULT 1,
  amount     DECIMAL(10,2) NOT NULL,
  discount   DECIMAL(10,2) NOT NULL DEFAULT 0,
  payable    DECIMAL(10,2) NOT NULL,
  status     TINYINT NOT NULL DEFAULT 0,
  paid_at    DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uk_order_no UNIQUE (order_no),
  CONSTRAINT chk_order_seats  CHECK (seats BETWEEN 1 AND 20),
  CONSTRAINT chk_order_amount CHECK (amount >= 0 AND discount >= 0 AND payable >= 0 AND payable <= amount),
  CONSTRAINT chk_order_status CHECK (status IN (0,1,2,3)),
  CONSTRAINT fk_order_session FOREIGN KEY (session_id) REFERENCES game_session(session_id) ON DELETE NO ACTION,
  CONSTRAINT fk_order_user    FOREIGN KEY (user_id)    REFERENCES sys_user(user_id)        ON DELETE NO ACTION
);
GO
CREATE INDEX idx_order_user ON orders(user_id, created_at);
CREATE INDEX idx_order_session ON orders(session_id);
GO

-- -------------------------------------------------------------
-- 12. 支付记录表
-- -------------------------------------------------------------
CREATE TABLE payment (
  payment_id  BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  payment_no  NVARCHAR(40) NOT NULL,
  order_id    BIGINT NOT NULL,
  amount      DECIMAL(10,2) NOT NULL,
  pay_method  TINYINT NOT NULL,
  status      TINYINT NOT NULL DEFAULT 0,
  paid_at     DATETIME NULL,
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uk_payment_no UNIQUE (payment_no),
  CONSTRAINT chk_pay_amount  CHECK (amount > 0),
  CONSTRAINT chk_pay_method  CHECK (pay_method IN (1,2,3,4)),
  CONSTRAINT chk_pay_status  CHECK (status IN (0,1,2,3)),
  CONSTRAINT fk_pay_order FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE NO ACTION
);
GO
CREATE INDEX idx_pay_order ON payment(order_id);
GO

-- -------------------------------------------------------------
-- 13. 操作审计表（不设外键，冗余快照，防篡改）
-- -------------------------------------------------------------
CREATE TABLE audit_log (
  log_id       BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
  user_id      BIGINT NULL,
  username     NVARCHAR(50) NULL,
  action       NVARCHAR(50) NOT NULL,
  target_table NVARCHAR(50) NULL,
  target_id    NVARCHAR(50) NULL,
  detail       NVARCHAR(MAX) NULL,
  ip_addr      NVARCHAR(50) NULL,
  result       TINYINT NOT NULL DEFAULT 1,
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT chk_log_result CHECK (result IN (0,1))
);
GO
CREATE INDEX idx_log_user_time ON audit_log(user_id, created_at);
CREATE INDEX idx_log_action ON audit_log(action);
CREATE INDEX idx_log_time ON audit_log(created_at);
GO

-- =============================================================
-- 执行完成检查
-- =============================================================
SELECT name FROM sys.tables ORDER BY name;