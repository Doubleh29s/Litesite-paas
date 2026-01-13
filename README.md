# LiteSite - 基于 K3s & Kaniko 的轻量级单点 PaaS 平台

本项目是一个开箱即用的轻量级应用托管平台。它利用 K3s 作为容器编排底座，结合 Cloudflare Tunnel 实现内网穿透，并使用 Kaniko 在集群内构建用户上传的代码，方便学习k3s。

特别针对国内网络环境进行了优化（APT/Docker 源配置），适合在单机 Linux 环境下快速搭建私有的 Serverless 风格部署平台。

---

## ✨ 核心特性

- **🇨🇳 国内环境友好**：预置了国内 APT 源和 Docker 镜像加速配置，解决部署时的网络卡顿问题。
- **🏗️ 自动化构建流水线**：
  - 用户上传代码包 (Zip/Tar)。
  - 后端触发 K8s Job，启动 **Kaniko** 容器。
  - Kaniko 在集群内构建 Docker 镜像并推送到内置私有仓库。
  - K3s 拉取新镜像并自动部署 Pod、Service 和 Ingress。
- **☁️ Cloudflare Tunnel 集成**：无需公网 IP，无需配置复杂的防火墙，通过 Cloudflare 安全地暴露服务。
- **🐳 前后端分离架构**：
  - **管控面**：由 FastAPI (后端) 和 React (前端) 组成，管理用户应用。
  - **数据面**：用户部署的应用独立运行在 K3s Pod 中。

---

## 📐 架构流程图

```mermaid
graph TD
    User[用户] -->|上传代码| Web[前端/后端平台]
    Web -->|提交任务| K8sApi[K3s API Server]
    
    subgraph K3s Cluster
        Kaniko[Kaniko Build Job]
        Registry[(本地镜像仓库)]
        UserPod[用户应用 Pod]
    end
    
    K8sApi -->|创建| Kaniko
    Kaniko -->|构建并推送| Registry
    Registry -->|拉取镜像| UserPod
    
    ExtUser[外部访问者] -->|https://app.domain.com| CF[Cloudflare Edge]
    CF -->|Tunnel| Cloudflared[Cloudflared Client]
    Cloudflared -->|Ingress| UserPod
```

---

## 🛠️ 部署指南

### 1. 环境准备
> **⚠️ 重要提示**: 本项目的所有部署脚本（如 `deploy_backend.sh`、`start.sh`）都需要 **Root 权限** 才能执行，以安装 Docker、配置 K3s 和系统网络。请使用 `sudo -i` 切换到 root 用户或使用 `sudo` 执行脚本。

- **操作系统**: Linux (推荐 Ubuntu 20.04/22.04)
- **依赖**: 
  - Docker (用于构建管控面镜像)
  - K3s (作为运行时集群)

### 2. 初始化环境
进入 项目 目录：

```bash
cd 
```

**步骤 A: 安装与配置 K3s**
运行提供的脚本初始化 K3s 环境（包含国内源配置）：
```bash
bash "init k3s/start.sh"
```

**步骤 B: 配置文件**
请先将 `backend/.env.example` 和 `frontend/.env.example` 分别复制一份并重命名为 `.env`。

1. **修改后端配置** (`backend/.env`):
   ```env
   # 你的域名后缀
   DOMAIN_SUFFIX=your-domain.com
   # Kubeconfig 路径 (通常默认即可)
   KUBECONFIG_PATH=~/.kube/config
   ```

2. **修改前端配置** (`frontend/.env`):
   ```env
   # API 地址 (Cloudflare 分配的地址或本地地址)
   VITE_API_BASE_URL=https://api.your-domain.com
   VITE_DOMAIN_SUFFIX=your-domain.com
   ```

3. **修改 Kubernetes 资源文件**:
   为了让 Ingress 正确路由，你需要手动修改 YAML 文件中的 `host` 字段以匹配你的域名,`litesite.local`改为你的域名。
   - **`backend/k8s-deploy.yaml`**:
     ```yaml
     spec:
       rules:
         - host: api.litesite.local  # <--- 修改这里
     ```
   - **`frontend/frontend-k8s.yaml`**:
     ```yaml
     spec:
       rules:
         - host: litesite.litesite.local      # <--- 修改这里
     ```

### 3. 部署管控平台
本项目使用本地 Docker 构建管控面镜像，并导入 K3s。

**部署后端:**
```bash
chmod +x deploy_backend.sh
./deploy_backend.sh
```

**部署前端:**
```bash
chmod +x deploy_frontend.sh
./deploy_frontend.sh
```

### 4. 配置外网访问 (Cloudflare Tunnel)
为了让外部能访问你的平台和部署的应用，我们需要启动 Cloudflare Tunnel。

1. 修改 `cloudflared.yaml`:
   - 填入你的 Tunnel Token。

   - **核心配置**:
     - 在 Cloudflare 控制台添加 Public Hostname:
       - **子域名**: `*` (通配符，用于匹配所有生成的应用子域) 可能dns要自己添加，使用通配符cloudflare不会自动添加dns，导致tunnel无效
       - **域名**: `your-domain.com`
       - **服务类型**: `HTTP`
       - **URL**: `traefik.kube-system.svc.cluster.local:80` (指向 K3s 默认的 Ingress 控制器)

2. 启动 Tunnel:
   > **注意**: Cloudflare Tunnel 以 Pod 形式运行在集群内部。

   ```bash
   kubectl apply -f cloudflared.yaml
   ```

---



## 🚀 使用流程



> **测试包说明**: 根目录下的 `user_app.zip` 是一个预置的todolist页面的测试代码包（包含Dockerfile），可用于首次部署测试以验证流程。



1. **访问平台**:
   - **前端访问入口**: 打开浏览器访问 `https://litesite.your-domain.com`。
   - **后端调试入口**: 访问 `https://api.your-domain.com/docs` 查看 Swagger 文档。

2. **上传应用**:
   - 准备一个包含 `Dockerfile` 的 Python/Nodejs/Go 项目压缩包。
   - 在页面上传该压缩包。
3. **等待构建**:
   - 可以在 K3s 后台看到 `build-xxx` 的 Job 正在运行。
   - Kaniko 会下载依赖并构建镜像。
4. **访问应用**:
   - 构建成功后，应用会自动启动。
   - 访问生成的子域名 (如 `https://litesite-实例id.your-domain.com`)。

---

## 🔍 域名配置分析与排错

> **关键提示**: 很多访问 404 或 502 问题都源于域名配置不一致。请检查以下几点：

1. **Ingress Host 匹配**: 
   - 检查 `backend/k8s-deploy.yaml` 中的 `host` 字段是否已修改为 `api.your-domain.com`。
   - 检查 `frontend/frontend-k8s.yaml` 中的 `host` 字段是否已修改为 `litesite.your-domain.com`。

2. **Cloudflare Tunnel 配置**:
   - 确保在 Cloudflare Dashboard 中配置了域名 `*.your-domain.com`
   - Service URL 应指向 `http://traefik.kube-system.svc.cluster.local:80`。

3. **环境变量一致性**:
   - 前端 `.env` 中的 `VITE_API_BASE_URL` 必须指向正确的后端域名 (如 `https://api.your-domain.com`)，否则前端无法登录或上传。

---

## ⚠️ 注意事项

1. **Kaniko 缓存**: 首次构建可能会较慢，因为 Kaniko 需要拉取基础镜像。
2. **镜像仓库**: 默认配置 K3s 集群内部有一个可访问的 Registry。
