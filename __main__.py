import os

import pulumi
import pulumi_kubernetes as k8s

config = pulumi.Config()
base_dir = os.path.dirname(__file__)

kubeconfig_path = os.path.abspath(
    config.get("kubeconfig")
    or os.path.join(base_dir, "..", "pulumi-kind", ".kubeconfig")
)
namespace_name = config.get("namespace") or "elastic"
service_name = config.get("serviceName") or "elastic"
image = config.get("image") or "docker.elastic.co/elasticsearch/elasticsearch:8.15.3"
heap_size = config.get("heapSize") or "512m"

if not os.path.isfile(kubeconfig_path):
    raise FileNotFoundError(
        f"Kubeconfig not found at {kubeconfig_path}. Run pulumi up in pulumi-kind first."
    )

app_labels = {"app": service_name}

k8s_provider = k8s.Provider(
    "kind",
    kubeconfig=open(kubeconfig_path, encoding="utf-8").read(),
)

k8s_opts = pulumi.ResourceOptions(provider=k8s_provider)

namespace = k8s.core.v1.Namespace(
    "elastic",
    metadata=k8s.meta.v1.ObjectMetaArgs(name=namespace_name),
    opts=k8s_opts,
)

service = k8s.core.v1.Service(
    service_name,
    metadata=k8s.meta.v1.ObjectMetaArgs(
        name=service_name,
        namespace=namespace_name,
        labels=app_labels,
    ),
    spec=k8s.core.v1.ServiceSpecArgs(
        type="ClusterIP",
        selector=app_labels,
        ports=[
            k8s.core.v1.ServicePortArgs(
                name="http",
                port=9200,
                target_port=9200,
            ),
        ],
    ),
    opts=pulumi.ResourceOptions.merge(
        k8s_opts,
        pulumi.ResourceOptions(depends_on=[namespace]),
    ),
)

statefulset = k8s.apps.v1.StatefulSet(
    service_name,
    metadata=k8s.meta.v1.ObjectMetaArgs(
        name=service_name,
        namespace=namespace_name,
        labels=app_labels,
    ),
    spec=k8s.apps.v1.StatefulSetSpecArgs(
        service_name=service_name,
        replicas=1,
        selector=k8s.meta.v1.LabelSelectorArgs(match_labels=app_labels),
        template=k8s.core.v1.PodTemplateSpecArgs(
            metadata=k8s.meta.v1.ObjectMetaArgs(labels=app_labels),
            spec=k8s.core.v1.PodSpecArgs(
                init_containers=[
                    k8s.core.v1.ContainerArgs(
                        name="sysctl",
                        image="busybox:1.36",
                        command=[
                            "sh",
                            "-c",
                            "sysctl -w vm.max_map_count=262144",
                        ],
                        security_context=k8s.core.v1.SecurityContextArgs(
                            privileged=True,
                        ),
                    ),
                ],
                containers=[
                    k8s.core.v1.ContainerArgs(
                        name="elasticsearch",
                        image=image,
                        ports=[
                            k8s.core.v1.ContainerPortArgs(container_port=9200),
                        ],
                        env=[
                            k8s.core.v1.EnvVarArgs(
                                name="discovery.type",
                                value="single-node",
                            ),
                            k8s.core.v1.EnvVarArgs(
                                name="xpack.security.enabled",
                                value="false",
                            ),
                            k8s.core.v1.EnvVarArgs(
                                name="ES_JAVA_OPTS",
                                value=f"-Xms{heap_size} -Xmx{heap_size}",
                            ),
                        ],
                        readiness_probe=k8s.core.v1.ProbeArgs(
                            http_get=k8s.core.v1.HTTPGetActionArgs(
                                path="/_cluster/health",
                                port=9200,
                            ),
                            initial_delay_seconds=30,
                            period_seconds=10,
                        ),
                        resources=k8s.core.v1.ResourceRequirementsArgs(
                            requests={
                                "cpu": "250m",
                                "memory": "1Gi",
                            },
                            limits={
                                "cpu": "1",
                                "memory": "2Gi",
                            },
                        ),
                        volume_mounts=[
                            k8s.core.v1.VolumeMountArgs(
                                name="data",
                                mount_path="/usr/share/elasticsearch/data",
                            ),
                        ],
                    ),
                ],
                volumes=[
                    k8s.core.v1.VolumeArgs(
                        name="data",
                        empty_dir=k8s.core.v1.EmptyDirVolumeSourceArgs(),
                    ),
                ],
            ),
        ),
    ),
    opts=pulumi.ResourceOptions.merge(
        k8s_opts,
        pulumi.ResourceOptions(depends_on=[namespace, service]),
    ),
)

http_host = f"{service_name}.{namespace_name}.svc.cluster.local"

pulumi.export("kubeconfig", kubeconfig_path)
pulumi.export("namespace", namespace_name)
pulumi.export("service_name", service_name)
pulumi.export("image", image)
pulumi.export("http_host", http_host)
pulumi.export("http_port", 9200)
pulumi.export(
    "http_url",
    pulumi.Output.format("http://{host}:9200", host=http_host),
)
pulumi.export(
    "verify_pods",
    pulumi.Output.format(
        "kubectl --kubeconfig={kubeconfig} get pods -n {ns}",
        kubeconfig=kubeconfig_path,
        ns=namespace_name,
    ),
)
pulumi.export(
    "port_forward",
    pulumi.Output.format(
        "kubectl --kubeconfig={kubeconfig} port-forward -n {ns} svc/{svc} 9200:9200",
        kubeconfig=kubeconfig_path,
        ns=namespace_name,
        svc=service_name,
    ),
)
pulumi.export(
    "health_check",
    pulumi.Output.format(
        "# After port-forward:\n"
        "curl -s http://127.0.0.1:9200/_cluster/health?pretty\n"
        "# In-cluster:\n"
        "curl -s http://{host}:9200/_cluster/health?pretty",
        host=http_host,
    ),
)
