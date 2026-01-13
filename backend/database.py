from sqlmodel import create_engine, Session
import os

# 1. 数据库地址
# 如果在 K8s 容器内 (/app/data 存在)，则使用持久化路径，否则使用当前目录
if os.path.exists("/app/data"):
    DB_PATH = "/app/data/litesite.db"
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DB_PATH = os.path.join(BASE_DIR, "litesite.db")

SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

# 2. 创建引擎
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})

# 3. 依赖项：获取数据库会话
def get_db():
    with Session(engine) as session:
        yield session