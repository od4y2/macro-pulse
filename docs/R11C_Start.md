# 本地连接迁移指南（0.1.11）

仅适用于新建的隔离环境。现有实例由管理员核对角色、库名与认证来源。不要通过删除卷、重新初始化或重建服务修复认证失败。

1. 通过本机密钥管理工具向目标进程提供配置。不要把值写进仓库、命令行、终端记录或工单。用 SQLAlchemy URL 组件构造地址，按组件编码保留字符，避免重复转义。
2. 新 Compose 实例使用 MACROPULSE_DB_PASSWORD_FILE 指向仓库外仅本人可读的非空文件。仅运行 docker compose --env-file /dev/null config -q 核对变量，不打印展开结果。这不能验证文件内容或旧角色认证。旧卷不会跟随初始化参数改密。确认旧凭据不匹配时停止，联系管理员，保留卷和备份。
3. 服务进程使用 DATABASE_URL。NEON_DATABASE_URL 非空时优先，运行本地任务前应清除受管配置。配置变更后重新启动对应进程。导入 API 和生成 OpenAPI 无需连接。默认工厂在第一次创建会话时解析配置，首次成功后同一应用复用引擎。普通离线命令无需启动服务。
4. Alembic 在线命令仅取 DATABASE_URL。若 NEON_DATABASE_URL 同时存在且与 DATABASE_URL 不同，命令将拒绝连接。先在隔离库核对目标身份和版本，确认后再迁移。离线生成 SQL 可运行 python -m alembic upgrade head --sql，无需数据库。配置里的百分号由入口处理。
5. U16 审计不再解析个人文件。local 使用 DATABASE_URL，受管审计使用 NEON_DATABASE_URL，直连使用 NEON_DATABASE_URL_UNPOOLED。只接受明确的 psycopg 驱动。受管端要求 Neon 域名、TLS 以及直连角色不使用连接池主机。服务名和主机地址覆盖会被拒绝。受管端省略端口时，非默认 PGPORT 也会被拒绝。
6. U16 live 和 union 使用 MACROPULSE_STAGING_URL，restore-verify 使用 MACROPULSE_RESTORE_URL。优先使用进程配置，旧显式参数仅作兼容。只接受回环地址及既定的端口与库名组合（见 db/base.py）。这些限制只能验证配置，无法证明实例所有权。操作前须另核验可丢弃实例身份，禁止将历史脚本直接指向已有库。
