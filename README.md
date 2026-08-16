# pulumi-elastic

Minimal [Elasticsearch](https://www.elastic.co/elasticsearch) deployment on the local Kind cluster from [pulumi-kind](../pulumi-kind/).

## What it provides

- Single-node Elasticsearch (official Elastic image)
- Security disabled for local dev
- Ephemeral `emptyDir` storage (data lost on pod restart)
- Privileged sysctl init container for `vm.max_map_count` on Kind nodes
- ClusterIP access on port 9200 (port-forward for local clients)

## Prerequisites

- Kind cluster running (`pulumi-kind`)
- [uv](https://docs.astral.sh/uv/), [Pulumi CLI](https://www.pulumi.com/docs/install/)

## Deploy

```bash
export PULUMI_CONFIG_PASSPHRASE=""
uv sync
pulumi stack select local    # or: pulumi stack init local
pulumi up
```

## Connect

From your laptop:

```bash
kubectl --kubeconfig=../pulumi-kind/.kubeconfig port-forward -n elastic svc/elastic 9200:9200
curl -s http://127.0.0.1:9200/_cluster/health?pretty
```

From a pod inside the cluster:

```bash
curl -s http://elastic.elastic.svc.cluster.local:9200/_cluster/health?pretty
```

## Verify

```bash
kubectl --kubeconfig=../pulumi-kind/.kubeconfig get pods -n elastic
```

Expected: `elastic-0` in `Running` state with `1/1` ready.

## Configuration

| Key | Default | Description |
|-----|---------|-------------|
| `kubeconfig` | `../pulumi-kind/.kubeconfig` | Path to Kind kubeconfig |
| `namespace` | `elastic` | Kubernetes namespace |
| `serviceName` | `elastic` | Service and StatefulSet name |
| `image` | `docker.elastic.co/elasticsearch/elasticsearch:8.15.3` | Elasticsearch container image |
| `heapSize` | `512m` | JVM heap (`ES_JAVA_OPTS`) |

## Cleanup

```bash
pulumi destroy
```
