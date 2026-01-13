from typing import List, Optional
from datetime import datetime
from sqlmodel import SQLModel, Field, Relationship

# --- 数据库模型 ---

class User(SQLModel, table=True):
    __tablename__ = "users"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    hashed_password: str
    
    deployments: List["Deployment"] = Relationship(back_populates="owner")

class Deployment(SQLModel, table=True):
    __tablename__ = "deployments"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    deploy_id: str = Field(unique=True, index=True) # UUID
    name: str # 应用名称 (如 user-abc)
    status: str = Field(default="pending") # pending, building, running
    created_at: datetime = Field(default_factory=datetime.utcnow)
    user_id: Optional[int] = Field(default=None, foreign_key="users.id")
    
    owner: Optional[User] = Relationship(back_populates="deployments")

# --- 接口模型 ---

class UserCreate(SQLModel):
    username: str
    password: str
    invite_code: str

class UserPasswordUpdate(SQLModel):
    old_password: str
    new_password: str

class Token(SQLModel):
    access_token: str
    token_type: str

class DeploymentResponse(SQLModel):
    deploy_id: str
    status: str
    created_at: datetime
