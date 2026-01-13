from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    SECRET_KEY: str
    INVITE_CODE: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int
    
    # K8s 配置
    K8S_REGISTRY: str
    K8S_NAMESPACE: str
    # 如果在集群外运行，需要指定 kubeconfig 路径
    KUBECONFIG_PATH: str
    # 后端服务的地址，用于 Kaniko 下载代码包 (集群内可以使用 Service 名)
    BACKEND_BASE_URL: str
    
    # 域名配置
    # 用户应用将分配: {DOMAIN_PREFIX}-{deploy_id}.{DOMAIN_SUFFIX}
    DOMAIN_PREFIX: str
    DOMAIN_SUFFIX: str
    
    # 构建安全
    # 用于 Kaniko 下载代码时的临时凭证，防止外部用户遍历下载
    BUILD_SECRET: str

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

settings = Settings()