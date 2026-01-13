from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlmodel import Session, select
from auth import get_current_user
from database import get_db
from models import User, Deployment, DeploymentResponse
from typing import List
import os
import uuid
import k8s
from config import settings
import tarfile
import zipfile
import io

router = APIRouter(prefix="/deploy", tags=["deployment"])

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.get("/list", response_model=List[DeploymentResponse])
async def list_deployments(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    列出当前用户的所有部署，并自动同步构建状态
    """
    deployments = db.exec(select(Deployment).where(Deployment.user_id == current_user.id)).all()
    
    # 检查并同步状态
    data_changed = False
    for deploy in deployments:
        if deploy.status == "building":
            try:
                job_name = f"build-{deploy.deploy_id}"
                job = k8s.batch_v1.read_namespaced_job_status(job_name, settings.K8S_NAMESPACE)
                
                new_status = None
                if job.status.succeeded:
                    new_status = "success"
                elif job.status.failed:
                    new_status = "failed"
                
                if new_status:
                    deploy.status = new_status
                    db.add(deploy)
                    data_changed = True
            except Exception as e:
                # Job 可能被清理了，或者 K8s 连接失败，暂时保持 building 或标记 error
                print(f"Error checking job status for {deploy.deploy_id}: {e}")
                pass
    
    if data_changed:
        db.commit()
        db.refresh(deploy) # 刷新数据

    return deployments

@router.delete("/{deploy_id}")
async def delete_deployment(deploy_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    删除指定的部署 (同时清理 K8s 资源和数据库记录)
    """
    deployment = db.exec(select(Deployment).where(Deployment.deploy_id == deploy_id, Deployment.user_id == current_user.id)).first()
    if not deployment:
        raise HTTPException(status_code=404, detail="Deployment not found")
    
    # 1. 清理 K8s 资源
    try:
        k8s.delete_app(deploy_id)
    except Exception as e:
        print(f"Error deleting k8s resources: {e}")
        # 继续执行数据库删除，防止数据不同步

    # 2. 删除数据库记录
    db.delete(deployment)
    db.commit()
    
    return {"msg": f"Deployment {deploy_id} deleted successfully"}

@router.get("/status/{deploy_id}")
async def get_deploy_status(deploy_id: str, current_user: User = Depends(get_current_user)):
    """
    查询部署/构建进度
    """
    try:
        job = k8s.batch_v1.read_namespaced_job_status(f"build-{deploy_id}", settings.K8S_NAMESPACE)
        if job.status.succeeded:
            return {"status": "success", "msg": "镜像构建完成"}
        if job.status.failed:
            return {"status": "failed", "msg": "构建失败，请检查 Dockerfile"}
        return {"status": "running", "msg": "正在构建中..."}
    except Exception as e:
        return {"status": "unknown", "error": str(e)}

@router.get("/download/{filename}")
async def download_file(filename: str, token: str):
    """
    供 Kaniko 下载代码包的接口 (需携带构建 Token)
    """
    if token != settings.BUILD_SECRET:
        raise HTTPException(status_code=403, detail="Invalid build token")
        
    file_path = os.path.join(UPLOAD_DIR, filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(file_path)

@router.post("/upload")
async def upload_code(file: UploadFile = File(...), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # 0. 限制：每个用户只能有一个部署
    existing_deploy = db.exec(select(Deployment).where(Deployment.user_id == current_user.id)).first()
    if existing_deploy:
        raise HTTPException(
            status_code=400, 
            detail=f"您已经有一个部署 ({existing_deploy.deploy_id})。请先删除它再上传新代码。"
        )

    if not file.filename.endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip files are allowed")
    
    deploy_id = str(uuid.uuid4())[:8]
    tar_filename = f"{deploy_id}.tar.gz"
    tar_location = os.path.join(UPLOAD_DIR, tar_filename)
    
    # 1. 将上传的 ZIP 内存读取并转换为 .tar.gz (Kaniko 友好格式)
    zip_data = await file.read()
    with zipfile.ZipFile(io.BytesIO(zip_data)) as zf:
        with tarfile.open(tar_location, "w:gz") as tar:
            for member in zf.infolist():
                data = zf.read(member)
                tarinfo = tarfile.TarInfo(name=member.filename)
                tarinfo.size = len(data)
                tar.addfile(tarinfo, io.BytesIO(data))
    
    # 2. 构建镜像名称
    image_name = f"user-{current_user.username}"
    
    # 3. 构造下载地址 (带上安全 Token)
    context_url = f"{settings.BACKEND_BASE_URL}/deploy/download/{tar_filename}?token={settings.BUILD_SECRET}"
    
    try:
        # 4. 提交构建任务
        k8s.create_kaniko_job(deploy_id, image_name, context_url)
        
        # 5. 记录到数据库
        new_deployment = Deployment(
            deploy_id=deploy_id,
            name=file.filename,
            user_id=current_user.id,
            status="building"
        )
        db.add(new_deployment)
        db.commit()
        
        # 6. --- 立即创建 K8s 部署 (Deployment + Ingress) ---
        # 此时镜像还没构建好，Pod 会暂时 ImagePullBackOff，等 Kaniko 跑完就会自动变绿
        k8s.deploy_app(deploy_id, image_name)
        
        return {
            "msg": "代码已接收，构建任务已提交，应用部署初始化中...", 
            "deploy_id": deploy_id,
            "status": "building",
            "app_url": f"https://{settings.DOMAIN_PREFIX}-{deploy_id}.{settings.DOMAIN_SUFFIX}"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"K8s 构建提交失败: {str(e)}")


