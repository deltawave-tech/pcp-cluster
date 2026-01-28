# Distributed Training Cluster Template

This repository is a template for provisioning ephemeral multi-cloud compute clusters for distributed AI training experiments using the DiLoCo framework.

---

## Overview

- Training is **distributed and synchronous** and **always spans multiple cloud providers**.
- Supported providers: **Google Cloud, Azure, Scaleway, and DigitalOcean**.
- Machines are **ephemeral** and are provisioned and destroyed for each run.
- The framework uses **DiLoCo** with a **supervisor / worker** execution model.
- Builds and runtime environments are fully **Nix-based**, with prebuilt binaries distributed via **Cachix**.
- Training metrics and metadata are reported to **Weights & Biases (wandb.ai)**.

---

## Setup

### Prerequisites

- A fork of the [pcp](https://github.com/YOUR_ORG/pcp) repository with your training code
- A [Cachix](https://cachix.org) binary cache for distributing Nix builds
- Accounts on cloud providers you want to use (GCP, Azure, Scaleway, DigitalOcean)
- A [Weights & Biases](https://wandb.ai) account for metrics tracking

### 1. Required GitHub Secrets

Add the following secrets to your GitHub repository (`Settings > Secrets and variables > Actions`):

| Secret | Description |
|--------|-------------|
| `GCP_SERVICE_ACCOUNT_KEY` | JSON key for GCP Service Account |
| `ARM_CLIENT_ID` | Azure Service Principal Client ID |
| `ARM_CLIENT_SECRET` | Azure Service Principal Client Secret |
| `ARM_TENANT_ID` | Azure Tenant ID |
| `ARM_SUBSCRIPTION_ID` | Azure Subscription ID |
| `DIGITALOCEAN_TOKEN` | DigitalOcean API Token |
| `SCW_ACCESS_KEY` | Scaleway Access Key |
| `SCW_SECRET_KEY` | Scaleway Secret Key |
| `SCW_DEFAULT_ORGANIZATION_ID` | Scaleway Organization ID |
| `SCW_DEFAULT_PROJECT_ID` | Scaleway Project ID |
| `SSH_PRIVATE_KEY` | SSH private key for accessing nodes |
| `WANDB_API_KEY` | Weights & Biases API key (optional) |

### 2. Configuration Variables

Each run is configured via a `tfvars.json` file in the `runs/<run-name>/` directory. See `runs/example-run/tfvars.json` for a template.

Required variables:

```hcl
# Cloud Provider IDs
gcp_project_id         = "your-gcp-project-id"
azure_subscription_id  = "your-azure-subscription-id"

# Nix Binary Cache Configuration
git_repo_owner         = "your-org-or-username"
git_repo_name          = "pcp"
nix_binary_cache_url   = "https://your-cache.cachix.org"
nix_binary_cache_key   = "your-cache.cachix.org-1:YOUR_PUBLIC_KEY"
cachix_cache_name      = "your-cache"

# SSH Keys
ssh_keys = [
  "ssh-ed25519 AAAA... user@example.com"
]
```

### 3. Creating a Run

1. Copy the `runs/example-run/` directory to create a new run:
   ```bash
   cp -r runs/example-run runs/my-training-run
   ```

2. Edit `runs/my-training-run/tfvars.json` with your configuration

3. Edit `runs/my-training-run/training.json` with your training parameters

4. Update `.github/workflows/run-training.yml` to include your run in the workflow dispatch options

---

## Architecture

### Control Plane (GitHub Actions)

- Acts as the authoritative experiment orchestrator
- Manages credentials for all cloud providers
- Provisions and tears down infrastructure via OpenTofu
- Triggers and monitors training runs
- Captures logs and artifacts for auditability

### Data Plane (Ephemeral Compute Nodes)

- Machines are provisioned per run via **OpenTofu**
- Runtime environment is bootstrapped via **Nix**
- Precompiled binaries are fetched from **Cachix**
- One node runs the **supervisor**
- Multiple nodes run **workers** (possibly multiple per node)

---

## Workflow Execution Model

1. A run is triggered manually via `workflow_dispatch`
2. GitHub Actions provisions all required machines across providers
3. The supervisor and workers are started on the provisioned machines
4. Training runs synchronously using DiLoCo
5. Metrics, logs, and metadata are streamed to Weights & Biases
6. On completion or failure, all infrastructure is torn down
7. Run artifacts and logs are persisted as GitHub Actions artifacts

---

## Local Development

```bash
# Enter development shell (provides opentofu, cachix, gcloud, az CLI)
nix develop

# Initialize OpenTofu
tofu -chdir=tofu init

# Validate configuration
tofu -chdir=tofu validate

# Plan infrastructure changes
tofu -chdir=tofu plan -var-file="$(pwd)/runs/example-run/tfvars.json"

# Apply changes
tofu -chdir=tofu apply -var-file="$(pwd)/runs/example-run/tfvars.json"

# Destroy infrastructure
tofu -chdir=tofu destroy -var-file="$(pwd)/runs/example-run/tfvars.json"
```

---

## Network and Topology Considerations

- Training is **always cross-provider and WAN-synchronous**
- Network latency, jitter, and bandwidth are considered **first-class experimental variables**
- Each run explicitly records provider placement, node topology, and network measurements

---

## Reproducibility and Provenance

Each training run is fully traceable via:

- Git commit SHA
- GitHub Actions workflow definition
- Nix flake inputs and binary hashes
- OpenTofu configuration
- Weights & Biases run ID

---

## Tooling Summary

| Component | Tool |
|-----------|------|
| Orchestration / Control Plane | GitHub Actions |
| Infrastructure Provisioning | OpenTofu |
| Build & Runtime Environment | Nix |
| Binary Distribution | Cachix |
| Training Coordination | DiLoCo |
| Metrics & Experiment Tracking | Weights & Biases |
