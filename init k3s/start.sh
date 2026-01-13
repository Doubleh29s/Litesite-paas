#!/bin/bash

set -e

echo "===== k3s 单节点一键初始化脚本 ====="

# 0. 定义固定配置
REGISTRY_DOMAIN="registry.registry.svc.cluster.local"
REGISTRY_IP="10.43.10.10"

# 1. 开启 4GB Swap (针对内存不足优化)
echo "1. 配置 4GB Swap..."
if [ ! -f /swapfile ]; then
    echo "创建 4GB swapfile..."
    fallocate -l 4G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
    # 检查 fstab 防止重复添加
    if ! grep -q "/swapfile" /etc/fstab; then
        echo '/swapfile none swap sw 0 0' >> /etc/fstab
    fi
    echo "Swap 已创建并启用。"
else
    echo "Swap 文件已存在，确保启用..."
    swapon /swapfile 2>/dev/null || true
fi
# 打印当前内存和 Swap 状态
free -h

# 2. 提前配置 /etc/hosts (这样容器镜像拉取可以立即解析域名)
echo "2. 配置本地主机名解析..."
sed -i "/$REGISTRY_DOMAIN/d" /etc/hosts
echo "$REGISTRY_IP $REGISTRY_DOMAIN" >> /etc/hosts

# 3. 清理旧环境
echo "3. 清理旧版 k3s..."
/usr/local/bin/k3s-uninstall.sh || true
/usr/local/bin/k3s-agent-uninstall.sh || true
rm -rf /etc/rancher/k3s /var/lib/rancher/k3s ~/.kube /root/.kube

# 4. 安装 k3s（国内加速源 + 允许 Swap + 启用 ServiceLB）
echo "4. 安装 k3s..."
# 说明：
# 增加了 --kubelet-arg=fail-swap-on=false，允许 K3s 在 Swap 开启时运行
curl -sfL https://rancher-mirror.rancher.cn/k3s/k3s-install.sh | \
    INSTALL_K3S_MIRROR=cn \
    INSTALL_K3S_CHANNEL=stable \
    INSTALL_K3S_EXEC="--kubelet-arg=fail-swap-on=false" sh -

# 5. 配置 kubectl (root)
echo "5. 配置 kubectl..."
mkdir -p /root/.kube
cp /etc/rancher/k3s/k3s.yaml /root/.kube/config
chmod 600 /root/.kube/config
echo 'export KUBECONFIG=/root/.kube/config' >> /root/.bashrc
export KUBECONFIG=/root/.kube/config

# 6. 配置镜像加速源和本地 registry 信任
echo "6. 配置 registries.yaml..."
mkdir -p /etc/rancher/k3s
cat > /etc/rancher/k3s/registries.yaml <<EOF
mirrors:
  "docker.io":
    endpoint:
      - "https://docker.m.daocloud.io"
      - "https://mirror.baidubce.com"
      - "https://docker.nju.edu.cn"
      - "https://dockerproxy.com"
  "quay.io":
    endpoint:
      - "https://quay.m.daocloud.io"
      - "https://quay.mirrors.ustc.edu.cn"
  "gcr.io":
    endpoint:
      - "https://gcr.m.daocloud.io"
      - "https://gcr-io.mirror.baidubce.com"
      - "https://dockerproxy.com"
      - "https://docker.nju.edu.cn"
  "registry.k8s.io":
    endpoint:
      - "https://k8s.m.daocloud.io"
      - "https://registry.k8s.io"
  "$REGISTRY_DOMAIN:5000":
    endpoint:
      - "http://$REGISTRY_DOMAIN:5000"

configs:
  "$REGISTRY_DOMAIN:5000":
    tls:
      insecure_skip_verify: true
EOF

# 7. 重启 k3s 让加速和信任配置立即生效
echo "7. 重启 k3s 使配置生效..."
systemctl restart k3s

# 8. 部署本地私有 Registry (使用固定 ClusterIP)
echo "8. 部署本地私有 Registry..."
kubectl create namespace registry --dry-run=client -o yaml | kubectl apply -f -

cat <<EOF | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: registry
  namespace: registry
spec:
  replicas: 1
  selector:
    matchLabels:
      app: registry
  template:
    metadata:
      labels:
        app: registry
    spec:
      containers:
      - name: registry
        image: registry:2
        imagePullPolicy: IfNotPresent
        ports:
        - containerPort: 5000
        volumeMounts:
        - name: data
          mountPath: /var/lib/registry
      volumes:
      - name: data
        emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: registry
  namespace: registry
spec:
  clusterIP: $REGISTRY_IP
  type: ClusterIP
  ports:
  - port: 5000
    targetPort: 5000
  selector:
    app: registry
EOF

# 9. 释放单节点污点
echo "9. 释放控制节点污点..."
kubectl taint nodes --all node-role.kubernetes.io/control-plane- 2>/dev/null || true
kubectl taint nodes --all node-role.kubernetes.io/master- 2>/dev/null || true

# 10. 结束
echo "===== 初始化完成！ ====="
echo "状态检查："
echo "1. Swap      : 已启用 (4G)"
echo "2. Registry  : $REGISTRY_IP ($REGISTRY_DOMAIN)"
echo "3. ServiceLB : 已开启 (Traefik EXTERNAL-IP 将自动分配宿主机 IP)"
echo ""
echo "系统正在后台拉取组件镜像，这可能需要 5-10 分钟。"
echo "请稍候运行 'kubectl get svc -A' 确认 Traefik IP 是否已分配。"