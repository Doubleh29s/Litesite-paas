#!/bin/bash
set -e

WORK_DIR="frontend"
IMAGE_NAME="litesite-frontend:latest"

echo "🚀 开始部署 LiteSite 前端..."

# 1. 检查目录
if [ ! -d "$WORK_DIR" ]; then
    echo "Error: 找不到目录 $WORK_DIR"
    exit 1
fi

# 2. 进入目录
pushd $WORK_DIR > /dev/null

# 3. 读取环境变量
echo "📖 读取 .env 配置..."
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
    echo "✅ 已加载环境变量: VITE_API_BASE_URL=$VITE_API_BASE_URL"
    echo "✅ 已加载环境变量: VITE_DOMAIN_SUFFIX=$VITE_DOMAIN_SUFFIX"
else
    echo "❌ Error: .env 文件不存在！前端需要此文件进行构建。"
    exit 1
fi

# 4. 构建 Docker 镜像 (传入所有参数)
echo "🏗️  正在构建 Docker 镜像..."
docker build \
  --build-arg VITE_API_BASE_URL="$VITE_API_BASE_URL" \
  --build-arg VITE_DOMAIN_SUFFIX="$VITE_DOMAIN_SUFFIX" \
  --build-arg VITE_DOMAIN_PREFIX="$VITE_DOMAIN_PREFIX" \
  --build-arg VITE_PROTOCOL="$VITE_PROTOCOL" \
  -t $IMAGE_NAME .

popd > /dev/null

# 5. 清理旧部署
echo "🧹 清理旧部署..."
kubectl delete deployment litesite-frontend --ignore-not-found=true

# 6. 导入到 K3s
echo "📥 正在导入镜像到 K3s..."
docker save $IMAGE_NAME | sudo k3s ctr images import -

# 7. 应用 K8s 配置
echo "apply 正在应用 K8s 配置..."
kubectl apply -f $WORK_DIR/frontend-k8s.yaml

echo "✅ 前端部署完成！"