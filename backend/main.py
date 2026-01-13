from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, SQLModel, select
from models import User, UserCreate, UserPasswordUpdate, Token
from datetime import timedelta

# 引入我们拆分好的模块
import auth
from database import engine, get_db
from config import settings
import deployment

# 1. 自动创建表结构
SQLModel.metadata.create_all(engine)

app = FastAPI(title="LiteSite API")

# --- 配置 CORS (允许所有来源，方便开发) ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(deployment.router)


# --- 核心 API 接口 ---

@app.post("/register", status_code=status.HTTP_201_CREATED)
def register(user: UserCreate, db: Session = Depends(get_db)):
    # 验证邀请码
    if user.invite_code != settings.INVITE_CODE:
        raise HTTPException(status_code=400, detail="无效的邀请码")
    
    # 检查用户
    db_user = db.exec(select(User).where(User.username == user.username)).first()
    if db_user:
        raise HTTPException(status_code=400, detail="用户名已存在")
    
    # 使用 auth 模块加密
    hashed_password = auth.get_password_hash(user.password)
    new_user = User(username=user.username, hashed_password=hashed_password)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"msg": "注册成功", "username": new_user.username}

@app.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.exec(select(User).where(User.username == form_data.username)).first()
    
    # 使用 auth 模块验证
    if not user or not auth.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # 使用 auth 模块生成 token
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/users/me")
def read_users_me(current_user: User = Depends(auth.get_current_user)):
    return {"username": current_user.username, "id": current_user.id, "status": "你是尊贵的登录用户"}

@app.put("/users/me/password")
def change_password(
    password_update: UserPasswordUpdate, 
    current_user: User = Depends(auth.get_current_user), 
    db: Session = Depends(get_db)
):
    # 1. 验证旧密码
    if not auth.verify_password(password_update.old_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="旧密码错误")
    
    # 2. 验证新密码强度 (可选，这里简单判断长度)
    if len(password_update.new_password) < 6:
        raise HTTPException(status_code=400, detail="新密码长度不能少于6位")
        
    # 3. 更新密码
    current_user.hashed_password = auth.get_password_hash(password_update.new_password)
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    
    return {"msg": "密码修改成功"}