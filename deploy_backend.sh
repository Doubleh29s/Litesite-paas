#!/bin/bash
set -e

# --- 配置区域 ---
WORK_DIR="backend"
IMAGE_NAME="litesite-backend:latest"
# ----------------

echo "===== LiteSite 后端部署 (Docker + K3s 模式) ====="

# 1. 安装并配置 Docker (如果不存在)
if ! command -v docker &> /dev/null; then
    echo "[1/4] 正在安装 Docker..."

    echo "配置 APT 国内源 (Aliyun)..."
    if [ -f /etc/apt/sources.list ]; then
        cp /etc/apt/sources.list /etc/apt/sources.list.bak || true
        sed -i 's/http:\/\/archive.ubuntu.com/http:\/\/mirrors.aliyun.com/g' /etc/apt/sources.list
        sed -i 's/http:\/\/security.ubuntu.com/http:\/\/mirrors.aliyun.com/g' /etc/apt/sources.list
        sed -i 's/http:\/\/ports.ubuntu.com/http:\/\/mirrors.aliyun.com/g' /etc/apt/sources.list
    fi

    apt-get update && apt-get install -y docker.io
    
    echo "配置 Docker 加速源..."
    mkdir -p /etc/docker
    cat > /etc/docker/daemon.json <<EOF
{
  "registry-mirrors": [
    "https://docker.m.daocloud.io",
    "https://mirror.baidubce.com",
    "https://docker.nju.edu.cn"
  ]
}
EOF
    systemctl restart docker
fi

# 2. 检查目录是否存在
if [ ! -d "$WORK_DIR" ]; then
    echo "Error: 找不到目录 $WORK_DIR (请在项目根目录下运行此脚本)"
    exit 1
fi

# 临时切换进入 backend 目录进行构建和应用配置
pushd $WORK_DIR > /dev/null

# 2.1 创建/更新 Config Secret
echo "同步环境变量配置到 K8s Secret..."
# 如果 .env 不存在，发出警告
if [ ! -f .env ]; then
    echo "Warning: .env file not found in $WORK_DIR! Application may fail to start."
else
    # 删除旧的 secret (如果存在) 并创建新的
    kubectl delete secret litesite-config --ignore-not-found
    kubectl create secret generic litesite-config --from-env-file=.env
fi

# 3. 构建镜像
echo "[2/4] 构建 Docker 镜像: $IMAGE_NAME"
docker build -t $IMAGE_NAME .

# 4. 将镜像导入 K3s
# 因为 K3s 和 Docker 镜像仓库不通，所以需要手动“搬运”
echo "[3/4] 正在将镜像导入 K3s (containerd)..."
docker save $IMAGE_NAME | k3s ctr images import -

# 5. 更新 K8s 部署
echo "[4/4] 更新 Kubernetes 部署..."

# 确保 YAML 使用本地镜像，不带域名，且拉取策略为 IfNotPresent
sed -i "s|image: .*litesite-backend:latest|image: $IMAGE_NAME|g" k8s-deploy.yaml
sed -i 's|imagePullPolicy: .*|imagePullPolicy: IfNotPresent|g' k8s-deploy.yaml

kubectl apply -f k8s-deploy.yaml

# 重启 Pod 以触发更新
kubectl rollout restart deployment/litesite-backend

echo "===== 部署完成！ ====="