from kubernetes import client, config
from kubernetes.client.rest import ApiException
import os
from config import settings

# 初始化 K8s 客户端
try:
    # 尝试在集群内加载配置 (ServiceAccount)
    config.load_incluster_config()
except:
    # 否则尝试加载本地 kubeconfig
    kube_path = os.path.expanduser(settings.KUBECONFIG_PATH)
    if os.path.exists(kube_path):
        config.load_kube_config(config_file=kube_path)
    else:
        print("Warning: No Kubernetes config found.")

batch_v1 = client.BatchV1Api()
apps_v1 = client.AppsV1Api()
core_v1 = client.CoreV1Api()
networking_v1 = client.NetworkingV1Api()

def delete_app(deploy_id: str):
    """
    删除应用的所有 K8s 资源
    """
    namespace = settings.K8S_NAMESPACE
    
    # 辅助函数：忽略 404 错误
    def ignore_not_found(func, name, **kwargs):
        try:
            func(name, namespace, **kwargs)
        except ApiException as e:
            if e.status != 404:
                raise e

    # 1. 删除 Ingress
    ignore_not_found(networking_v1.delete_namespaced_ingress, f"ing-{deploy_id}")
    
    # 2. 删除 Service
    ignore_not_found(core_v1.delete_namespaced_service, f"svc-{deploy_id}")
    
    # 3. 删除 Deployment
    ignore_not_found(apps_v1.delete_namespaced_deployment, f"app-{deploy_id}")
    
    # 4. 删除构建 Job (可选，为了保持环境整洁)
    ignore_not_found(batch_v1.delete_namespaced_job, f"build-{deploy_id}", propagation_policy='Background')

    return True

def create_kaniko_job(deploy_id: str, image_name: str, context_url: str):
    """
    提交一个 Kaniko Job 来构建镜像
    使用 Init Container 下载代码，绕过 Kaniko 不支持 HTTP 的问题
    """
    full_image_path = f"{settings.K8S_REGISTRY}/{image_name}:{deploy_id}"
    
    # 定义共享卷
    volume_name = "build-context"
    workspace_path = "/workspace"
    
    job = client.V1Job(
        api_version="batch/v1",
        kind="Job",
        metadata=client.V1ObjectMeta(name=f"build-{deploy_id}"),
        spec=client.V1JobSpec(
            template=client.V1PodTemplateSpec(
                spec=client.V1PodSpec(
                    restart_policy="Never",
                    # 1. Init Container: 负责下载并解压代码
                    init_containers=[
                        client.V1Container(
                            name="downloader",
                            image="curlimages/curl:latest",
                            command=["sh", "-c"],
                            # 下载 tar.gz 并解压到共享目录
                            args=[
                                f"curl -sL '{context_url}' -o /tmp/context.tar.gz && "
                                f"tar -xzf /tmp/context.tar.gz -C {workspace_path} && "
                                f"rm /tmp/context.tar.gz"
                            ],
                            volume_mounts=[
                                client.V1VolumeMount(
                                    name=volume_name,
                                    mount_path=workspace_path
                                )
                            ]
                        )
                    ],
                    # 2. Main Container: Kaniko (构建本地文件)
                    containers=[
                        client.V1Container(
                            name="kaniko",
                            image="gcr.io/kaniko-project/executor:latest",
                            image_pull_policy="IfNotPresent",
                            args=[
                                f"--dockerfile=Dockerfile",
                                f"--context=dir://{workspace_path}", # 本地目录
                                f"--destination={full_image_path}",
                                "--insecure", 
                                # "--insecure-pull",
                                # "--skip-tls-verify",
                                # 添加镜像加速器，让 Kaniko 能拉取 Docker Hub 镜像
                                # "--registry-mirror=swr.cn-north-4.myhuaweicloud.com/ddn-k8s/docker.io"
                            ],
                            volume_mounts=[
                                client.V1VolumeMount(
                                    name=volume_name,
                                    mount_path=workspace_path
                                )
                            ]
                        )
                    ],
                    volumes=[
                        client.V1Volume(
                            name=volume_name,
                            empty_dir=client.V1EmptyDirVolumeSource()
                        )
                    ]
                )
            ),
            backoff_limit=1
        )
    )
    return batch_v1.create_namespaced_job(namespace=settings.K8S_NAMESPACE, body=job)

def deploy_app(deploy_id: str, image_name: str, port: int = 80):
    """
    部署应用到 K3s
    """
    full_image_path = f"{settings.K8S_REGISTRY}/{image_name}:{deploy_id}"
    
    # 1. Deployment
    deployment = client.V1Deployment(
        metadata=client.V1ObjectMeta(name=f"app-{deploy_id}"),
        spec=client.V1DeploymentSpec(
            replicas=1,
            selector=client.V1LabelSelector(match_labels={"app": deploy_id}),
            template=client.V1PodTemplateSpec(
                metadata=client.V1ObjectMeta(labels={"app": deploy_id}),
                spec=client.V1PodSpec(
                    containers=[
                        client.V1Container(
                            name="app",
                            image=full_image_path,
                            ports=[client.V1ContainerPort(container_port=port)]
                        )
                    ]
                )
            )
        )
    )
    apps_v1.create_namespaced_deployment(namespace=settings.K8S_NAMESPACE, body=deployment)

    # 2. Service
    service = client.V1Service(
        metadata=client.V1ObjectMeta(name=f"svc-{deploy_id}"),
        spec=client.V1ServiceSpec(
            selector={"app": deploy_id},
            ports=[client.V1ServicePort(port=80, target_port=port)]
        )
    )
    core_v1.create_namespaced_service(namespace=settings.K8S_NAMESPACE, body=service)
    
    # 3. Ingress (让外网可以通过域名访问)
    create_ingress(deploy_id)
    
    return f"app-{deploy_id}"

def create_ingress(deploy_id: str):
    """
    为部署的应用创建 Ingress 路由
    生成: {prefix}-{deploy_id}.{suffix}
    """
    host = f"{settings.DOMAIN_PREFIX}-{deploy_id}.{settings.DOMAIN_SUFFIX}"
    
    ingress = client.V1Ingress(
        metadata=client.V1ObjectMeta(
            name=f"ing-{deploy_id}",
            annotations={
                "kubernetes.io/ingress.class": "traefik" # K3s 默认使用 Traefik
            }
        ),
        spec=client.V1IngressSpec(
            rules=[
                client.V1IngressRule(
                    host=host,
                    http=client.V1HTTPIngressRuleValue(
                        paths=[
                            client.V1HTTPIngressPath(
                                path="/",
                                path_type="Prefix",
                                backend=client.V1IngressBackend(
                                    service=client.V1IngressServiceBackend(
                                        name=f"svc-{deploy_id}",
                                        port=client.V1ServiceBackendPort(number=80)
                                    )
                                )
                            )
                        ]
                    )
                )
            ]
        )
    )
    networking_v1.create_namespaced_ingress(namespace=settings.K8S_NAMESPACE, body=ingress)
    return host
