# --- 第一阶段：构建 (Build Stage) ---
FROM node:20-alpine as build

WORKDIR /app

# 接收构建参数
ARG VITE_API_BASE_URL
ARG VITE_DOMAIN_SUFFIX
ARG VITE_DOMAIN_PREFIX
ARG VITE_PROTOCOL

# 将参数转为环境变量供 Vite 构建
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
ENV VITE_DOMAIN_SUFFIX=$VITE_DOMAIN_SUFFIX
ENV VITE_DOMAIN_PREFIX=$VITE_DOMAIN_PREFIX
ENV VITE_PROTOCOL=$VITE_PROTOCOL

# 使用国内镜像源加速
RUN npm config set registry https://registry.npmmirror.com

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

# --- 第二阶段：生产环境 (Production Stage) ---
FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
