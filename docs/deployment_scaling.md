# Deployment & Scaling Guide

## Overview

CyberAgents supports multiple deployment models to accommodate different use cases, from individual developer laptops to enterprise-scale cloud deployments. This guide covers architecture, scaling strategies, and operational considerations.

## Deployment Models

### 1. Local CLI (Development/Individual Use)

**Target Users**: Individual developers, small teams, CI/CD pipelines

**Architecture**:
```
┌─────────────────┐    ┌─────────────────┐
│   Local Machine │────│   CyberAgents   │
│                 │    │     CLI         │
│  ┌────────────┐ │    │                 │
│  │ Repository │ │    │ • SQLite DB     │
│  └────────────┘ │    │ • Local files   │
└─────────────────┘    │ • JSON output   │
                       └─────────────────┘
```

**Requirements**:
- Python 3.11+
- Docker (for sandboxing)
- 8GB RAM, 50GB storage
- Network access (for OSV queries)

**Installation**:
```bash
# Install from PyPI
pip install cyberagents

# Or from source
git clone https://github.com/cyberagents/cyberagents.git
cd cyberagents
pip install -e .

# Verify installation
cyberagents --version
```

**Usage**:
```bash
# Basic scan
cyberagents scan /path/to/repo

# Advanced scan with persistence
cyberagents scan /path/to/repo \
  --profile standard \
  --session my-project \
  --output results.json

# View results
cyberagents report my-project
```

**Scaling Limits**:
- Repository size: <2GB
- Concurrent scans: 1
- Storage: Local filesystem
- Sessions: SQLite on local disk

### 2. Docker Single-Container (Isolated Execution)

**Target Users**: CI/CD pipelines, air-gapped environments

**Architecture**:
```
┌─────────────────┐    ┌─────────────────┐
│   Host System   │────│   Docker        │
│                 │    │   Container     │
│  ┌────────────┐ │    │                 │
│  │ Repository │◄┼────┤ • CyberAgents   │
│  └────────────┘ │    │ • SQLite DB     │
└─────────────────┘    │ • Sandbox        │
                       │ • JSON output   │
                       └─────────────────┘
```

**Dockerfile**:
```dockerfile
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    git \
    docker.io \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install security tools
RUN pip install semgrep gitleaks trivy

# Install CyberAgents
COPY . /app
WORKDIR /app
RUN pip install -e .

# Create non-root user
RUN useradd --create-home --shell /bin/bash cyberagents
USER cyberagents

ENTRYPOINT ["cyberagents"]
```

**Usage**:
```bash
# Build image
docker build -t cyberagents:latest .

# Run scan
docker run --rm \
  -v /path/to/repo:/repo:ro \
  -v /path/to/output:/output \
  cyberagents:latest \
  scan /repo --output /output/results.json

# With sandboxing
docker run --rm \
  --privileged \
  -v /path/to/repo:/repo:ro \
  -v /var/run/docker.sock:/var/run/docker.sock \
  cyberagents:latest \
  scan /repo --sandbox docker
```

**Scaling Limits**:
- Repository size: <5GB
- Concurrent scans: 1 per container
- Storage: Container filesystem
- Memory: Container limits

### 3. Docker Compose (Small Team/Department)

**Target Users**: Development teams, small organizations

**Architecture**:
```
┌─────────────────┐    ┌─────────────────┐
│   Team Server   │────│   CyberAgents   │
│                 │    │   (Docker)      │
│  ┌────────────┐ │    │                 │
│  │ Repository │◄┼────┤ ┌─────────────┐ │
│  └────────────┘ │    │ │ PostgreSQL  │ │
│  ┌────────────┐ │    │ └─────────────┘ │
│  │   Results   │◄┼────┤ ┌─────────────┐ │
│  └────────────┘ │    │ │ MinIO/S3    │ │
└─────────────────┘    │ └─────────────┘ │
                       └─────────────────┘
```

**docker-compose.yml**:
```yaml
version: '3.8'

services:
  cyberagents:
    build: .
    environment:
      - DATABASE_URL=postgresql://cyberagents:password@postgres/cyberagents
      - OBJECT_STORE_URL=s3://cyberagents-bucket
      - REDIS_URL=redis://redis:6379/0
    volumes:
      - /repos:/repos:ro
      - ./output:/output
    depends_on:
      - postgres
      - minio
      - redis
    ports:
      - "8000:8000"

  postgres:
    image: postgres:15
    environment:
      - POSTGRES_DB=cyberagents
      - POSTGRES_USER=cyberagents
      - POSTGRES_PASSWORD=password
    volumes:
      - postgres_data:/var/lib/postgresql/data

  minio:
    image: minio/minio:latest
    environment:
      - MINIO_ACCESS_KEY=cyberagents
      - MINIO_SECRET_KEY=supersecret
    volumes:
      - minio_data:/data
    command: server /data

  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data

volumes:
  postgres_data:
  minio_data:
  redis_data:
```

**Scaling Limits**:
- Concurrent scans: 5-10
- Repository size: <10GB
- Storage: 100GB+ persistent
- Users: 50-100

### 4. Kubernetes (Enterprise/Cloud)

**Target Users**: Large organizations, SaaS providers

**Architecture**:
```
┌─────────────────┐    ┌─────────────────┐
│  Kubernetes     │────│   CyberAgents   │
│   Cluster       │    │   Services      │
│                 │    │                 │
│ ┌─────────────┐ │    │ ┌─────────────┐ │
│ │ API Gateway │◄┼────┤ │ CyberAgents │ │
│ └─────────────┘ │    │ │ REST API    │ │
│ ┌─────────────┐ │    │ └─────────────┘ │
│ │ Load         │◄┼────┤ ┌─────────────┐ │
│ │ Balancer     │    │ │ Workers      │ │
│ └─────────────┘ │    │ │ (Jobs)      │ │
│                 │    │ └─────────────┘ │
│ ┌─────────────┐ │    │ ┌─────────────┐ │
│ │ PostgreSQL  │◄┼────┤ │ PostgreSQL │ │
│ │ Cluster     │    │ │ (CloudSQL)  │ │
│ └─────────────┘ │    │ └─────────────┘ │
│ ┌─────────────┐ │    │ ┌─────────────┐ │
│ │ Object      │◄┼────┤ │ Cloud       │ │
│ │ Storage     │    │ │ │ Storage     │ │
│ └─────────────┘ │    │ └─────────────┘ │
└─────────────────┘    └─────────────────┘
```

**Kubernetes Manifests**:

**cyberagents-deployment.yaml**:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cyberagents-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: cyberagents-api
  template:
    metadata:
      labels:
        app: cyberagents-api
    spec:
      containers:
      - name: cyberagents
        image: cyberagents:latest
        ports:
        - containerPort: 8000
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: cyberagents-secrets
              key: database-url
        - name: REDIS_URL
          valueFrom:
            secretKeyRef:
              name: cyberagents-secrets
              key: redis-url
        resources:
          requests:
            memory: "2Gi"
            cpu: "1000m"
          limits:
            memory: "4Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /ready
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
```

**cyberagents-worker-deployment.yaml**:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cyberagents-worker
spec:
  replicas: 5
  selector:
    matchLabels:
      app: cyberagents-worker
  template:
    metadata:
      labels:
        app: cyberagents-worker
    spec:
      containers:
      - name: worker
        image: cyberagents:latest
        command: ["celery", "worker", "-A", "cyberagents.worker", "--loglevel=info"]
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: cyberagents-secrets
              key: database-url
        resources:
          requests:
            memory: "4Gi"
            cpu: "2000m"
          limits:
            memory: "8Gi"
            cpu: "4000m"
```

**Horizontal Pod Autoscaler**:
```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: cyberagents-api-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: cyberagents-api
  minReplicas: 3
  maxReplicas: 20
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

**Scaling Limits**:
- Concurrent scans: 100-1000+
- Repository size: Unlimited (with chunking)
- Storage: Cloud-scale (TB+)
- Users: 1000-10000+

## Scaling Strategies

### 1. Horizontal Scaling (Worker Pool)

**Pattern**: Scale workers independently of API servers

```python
# Celery configuration for distributed task processing
from celery import Celery

app = Celery('cyberagents')
app.config_from_object('cyberagents.config')

@app.task(bind=True)
def scan_repository(self, repo_path: str, profile: str) -> dict:
    """Distributed scan task"""
    try:
        # Scan logic here
        result = perform_scan(repo_path, profile)
        return result
    except Exception as e:
        self.retry(countdown=60, max_retries=3)
        raise

# API endpoint queues scan
@app.post("/scans")
async def start_scan(request: ScanRequest):
    task = scan_repository.delay(request.repo_path, request.profile)
    return {"scan_id": task.id, "status": "queued"}
```

**Benefits**:
- Independent scaling of API and workers
- Better resource utilization
- Fault isolation

### 2. Vertical Scaling (Resource Optimization)

**Pattern**: Optimize resource usage per scan

```python
class ResourceManager:
    def __init__(self):
        self.memory_per_scan = {
            "fast": "512Mi",
            "standard": "2Gi",
            "strict": "4Gi"
        }
        self.cpu_per_scan = {
            "fast": "500m",
            "standard": "1000m",
            "strict": "2000m"
        }

    def get_resource_requirements(self, profile: str) -> dict:
        return {
            "memory": self.memory_per_scan[profile],
            "cpu": self.cpu_per_scan[profile],
            "timeout": self.get_timeout(profile)
        }

# Kubernetes resource allocation based on profile
def create_scan_job(profile: str, repo_path: str) -> V1Job:
    resources = resource_manager.get_resource_requirements(profile)

    return V1Job(
        spec=V1JobSpec(
            template=V1PodTemplateSpec(
                spec=V1PodSpec(
                    containers=[V1Container(
                        name="scanner",
                        image="cyberagents:latest",
                        resources=V1ResourceRequirements(
                            requests={
                                "memory": resources["memory"],
                                "cpu": resources["cpu"]
                            },
                            limits={
                                "memory": resources["memory"],
                                "cpu": resources["cpu"]
                            }
                        ),
                        command=["cyberagents", "scan", repo_path, f"--profile={profile}"],
                        env=[V1EnvVar(name="SCAN_TIMEOUT", value=str(resources["timeout"]))]
                    )]
                )
            )
        )
    )
```

### 3. Data Partitioning (Multi-Tenant)

**Pattern**: Isolate tenant data and operations

```python
class TenantManager:
    def __init__(self, database_url: str):
        self.engine = create_async_engine(database_url)

    def get_tenant_schema(self, tenant_id: str) -> str:
        """Get schema name for tenant"""
        return f"tenant_{tenant_id}"

    async def create_tenant_schema(self, tenant_id: str):
        """Create isolated schema for tenant"""
        schema_name = self.get_tenant_schema(tenant_id)

        async with self.engine.begin() as conn:
            await conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema_name}"))
            # Create tables in tenant schema
            await conn.execute(text(f"SET search_path TO {schema_name}"))
            # Run migrations for tenant

    async def get_tenant_connection(self, tenant_id: str):
        """Get connection with tenant schema set"""
        schema_name = self.get_tenant_schema(tenant_id)

        async with self.engine.connect() as conn:
            await conn.execute(text(f"SET search_path TO {schema_name}"))
            return conn

# Middleware for tenant isolation
@app.middleware("http")
async def tenant_middleware(request: Request, call_next):
    tenant_id = extract_tenant_from_request(request)
    request.state.tenant_id = tenant_id

    # Set tenant context for the request
    async with tenant_manager.get_tenant_connection(tenant_id) as conn:
        request.state.db = conn
        response = await call_next(request)
        return response
```

### 4. Caching Strategies

**Multi-Level Caching**:

```python
from cachetools import TTLCache
from redis.asyncio import Redis

class CacheManager:
    def __init__(self):
        # L1: In-memory cache for frequent data
        self.l1_cache = TTLCache(maxsize=1000, ttl=300)

        # L2: Redis for distributed caching
        self.redis = Redis.from_url("redis://redis:6379")

        # L3: Database for persistent caching
        self.db_cache = DatabaseCache()

    async def get_or_compute(self, key: str, compute_func, ttl: int = 3600):
        """Multi-level cache lookup"""
        # Check L1 cache
        if key in self.l1_cache:
            return self.l1_cache[key]

        # Check L2 cache
        cached_value = await self.redis.get(key)
        if cached_value:
            # Populate L1 cache
            self.l1_cache[key] = cached_value
            return cached_value

        # Check L3 cache
        cached_value = await self.db_cache.get(key)
        if cached_value:
            # Populate L2 and L1 caches
            await self.redis.setex(key, ttl, cached_value)
            self.l1_cache[key] = cached_value
            return cached_value

        # Compute and cache
        value = await compute_func()
        await self.set_cache(key, value, ttl)
        return value

    async def set_cache(self, key: str, value, ttl: int):
        """Set value in all cache levels"""
        self.l1_cache[key] = value
        await self.redis.setex(key, ttl, value)
        await self.db_cache.set(key, value, ttl)

# Usage for OSV queries
cache_manager = CacheManager()

@function_tool
async def cached_osv_query(ctx, packages: List[str]) -> OSVResults:
    cache_key = f"osv_{hash(tuple(sorted(packages)))}"

    return await cache_manager.get_or_compute(
        cache_key,
        lambda: osv_api.batch_query(packages),
        ttl=86400  # 24 hours
    )
```

## Performance Optimization

### 1. Scan Parallelization

**Strategy**: Parallelize independent scanning operations

```python
import asyncio
from concurrent.futures import ThreadPoolExecutor

class ParallelScanner:
    def __init__(self, max_workers: int = 4):
        self.executor = ThreadPoolExecutor(max_workers=max_workers)

    async def scan_all(self, repo_path: str, scanners: List[str]) -> ScanResults:
        """Run multiple scanners in parallel"""
        loop = asyncio.get_event_loop()

        # Prepare scan tasks
        tasks = []
        for scanner_name in scanners:
            scanner = self.get_scanner(scanner_name)
            task = loop.run_in_executor(
                self.executor,
                scanner.scan,
                repo_path
            )
            tasks.append(task)

        # Execute in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Process results
        combined_results = ScanResults()
        for scanner_name, result in zip(scanners, results):
            if isinstance(result, Exception):
                combined_results.errors[scanner_name] = str(result)
            else:
                combined_results.merge(scanner_name, result)

        return combined_results
```

### 2. Incremental Scanning

**Strategy**: Only scan changed files

```python
class IncrementalScanner:
    def __init__(self, repo_path: str):
        self.repo_path = repo_path
        self.last_scan_commit = None

    async def should_scan_incremental(self) -> bool:
        """Check if incremental scan is possible"""
        current_commit = await get_current_commit(self.repo_path)

        if self.last_scan_commit and current_commit:
            # Check if only some files changed
            changed_files = await get_changed_files(
                self.repo_path,
                self.last_scan_commit,
                current_commit
            )
            return len(changed_files) < 100  # Arbitrary threshold

        return False

    async def scan_incremental(self) -> ScanResults:
        """Perform incremental scan of changed files only"""
        current_commit = await get_current_commit(self.repo_path)
        changed_files = await get_changed_files(
            self.repo_path,
            self.last_scan_commit,
            current_commit
        )

        # Scan only changed files
        results = await self.scan_files(changed_files)

        # Update last scan commit
        self.last_scan_commit = current_commit

        return results

    async def scan_full(self) -> ScanResults:
        """Perform full scan"""
        results = await self.scan_all_files()

        # Update last scan commit
        self.last_scan_commit = await get_current_commit(self.repo_path)

        return results
```

## Monitoring & Observability

### 1. Metrics Collection

```python
from prometheus_client import Counter, Histogram, Gauge
import time

# Scan metrics
SCAN_DURATION = Histogram(
    'cyberagents_scan_duration_seconds',
    'Time spent scanning repositories',
    ['profile', 'repo_size']
)

SCAN_COUNT = Counter(
    'cyberagents_scans_total',
    'Total number of scans performed',
    ['profile', 'status']
)

ACTIVE_SCANS = Gauge(
    'cyberagents_active_scans',
    'Number of currently active scans'
)

# Resource metrics
MEMORY_USAGE = Gauge(
    'cyberagents_memory_usage_bytes',
    'Current memory usage'
)

CPU_USAGE = Gauge(
    'cyberagents_cpu_usage_percent',
    'Current CPU usage percentage'
)

class MetricsCollector:
    def __init__(self):
        self.scan_timer = None

    def start_scan(self, profile: str, repo_size: int):
        self.scan_timer = SCAN_DURATION.labels(
            profile=profile,
            repo_size=self.categorize_repo_size(repo_size)
        ).time()
        ACTIVE_SCANS.inc()

    def end_scan(self, status: str):
        if self.scan_timer:
            self.scan_timer = None
        ACTIVE_SCANS.dec()
        SCAN_COUNT.labels(status=status).inc()

    def categorize_repo_size(self, size_bytes: int) -> str:
        """Categorize repository size for metrics"""
        if size_bytes < 10**6:  # < 1MB
            return "small"
        elif size_bytes < 10**8:  # < 100MB
            return "medium"
        elif size_bytes < 10**9:  # < 1GB
            return "large"
        else:
            return "xlarge"

# Usage in scan pipeline
metrics = MetricsCollector()

async def perform_scan(repo_path: str, profile: str) -> ScanResults:
    repo_size = await get_repo_size(repo_path)
    metrics.start_scan(profile, repo_size)

    try:
        results = await scan_pipeline(repo_path, profile)
        metrics.end_scan("success")
        return results
    except Exception as e:
        metrics.end_scan("error")
        raise
```

### 2. Health Checks

```python
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()

@router.get("/health")
async def health_check():
    """Basic health check"""
    return {"status": "healthy", "timestamp": time.time()}

@router.get("/ready")
async def readiness_check(
    db: AsyncSession = Depends(get_db)
):
    """Readiness check with dependencies"""
    # Check database connectivity
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="Database not ready")

    # Check external services
    if not await check_osv_service():
        raise HTTPException(status_code=503, detail="OSV service not available")

    return {"status": "ready", "timestamp": time.time()}

@router.get("/metrics")
async def metrics_endpoint():
    """Prometheus metrics endpoint"""
    from prometheus_client import generate_latest
    return Response(
        generate_latest(),
        media_type="text/plain; charset=utf-8"
    )
```

## Cost Optimization

### 1. Resource Right-Sizing

**Strategy**: Match resource allocation to workload requirements

```python
class ResourceOptimizer:
    def __init__(self):
        self.scan_profiles = {
            "fast": {
                "memory_mb": 512,
                "cpu_cores": 0.5,
                "timeout_minutes": 5,
                "cost_per_scan": 0.01
            },
            "standard": {
                "memory_mb": 2048,
                "cpu_cores": 1.0,
                "timeout_minutes": 15,
                "cost_per_scan": 0.05
            },
            "strict": {
                "memory_mb": 4096,
                "cpu_cores": 2.0,
                "timeout_minutes": 30,
                "cost_per_scan": 0.15
            }
        }

    def estimate_cost(self, profile: str, repo_size_mb: int) -> float:
        """Estimate cost for a scan"""
        base_cost = self.scan_profiles[profile]["cost_per_scan"]

        # Size multiplier
        size_multiplier = max(1.0, repo_size_mb / 100.0)  # 2x cost for repos > 100MB

        return base_cost * size_multiplier

    def get_optimal_profile(self, requirements: dict) -> str:
        """Recommend optimal profile based on requirements"""
        if requirements.get("fast_results", False):
            return "fast"
        elif requirements.get("comprehensive", False):
            return "strict"
        else:
            return "standard"

# Usage in API
optimizer = ResourceOptimizer()

@app.post("/scans/estimate")
async def estimate_scan_cost(request: ScanEstimateRequest):
    profile = optimizer.get_optimal_profile(request.requirements)
    cost = optimizer.estimate_cost(profile, request.repo_size_mb)

    return {
        "recommended_profile": profile,
        "estimated_cost": cost,
        "resource_requirements": optimizer.scan_profiles[profile]
    }
```

### 2. Auto-Scaling Policies

**Kubernetes HPA Configuration**:
```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: cyberagents-api-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: cyberagents-api
  minReplicas: 3
  maxReplicas: 50
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
      - type: Percent
        value: 50
        periodSeconds: 60
    scaleUp:
      stabilizationWindowSeconds: 60
      policies:
      - type: Percent
        value: 100
        periodSeconds: 60
      - type: Pods
        value: 5
        periodSeconds: 60
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
  - type: External
    external:
      metric:
        name: cyberagents_queue_depth
      target:
        type: Value
        value: 10
```

This deployment and scaling guide provides comprehensive strategies for running CyberAgents from development laptops to enterprise-scale cloud deployments, with specific configurations, scaling patterns, and operational best practices.
