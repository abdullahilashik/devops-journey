Everything so far ran on your laptop. You now know how to operate Kubernetes; it's time to run it where companies do: **in the cloud**.

But there's a catch. You could click through a cloud website to create a cluster, but then:
* Nobody knows exactly which settings you chose.
* You can't recreate it identically for staging.
* You can't review the change before it happens.

Sound familiar? It's the same problem YAML solved for applications. For **infrastructure** (clusters, networks, load balancers), the solution is **Infrastructure as Code (IaC)**: describe the infrastructure in files, keep them in Git, and let a tool create it.

This is **Step 28: A Real Cloud Cluster with Terraform**.

---

### What is Terraform?

**Terraform** (and its open-source fork **OpenTofu**, which uses the same commands with `tofu` instead of `terraform`) is the most widely used IaC tool.

| Concept | Meaning |
| :--- | :--- |
| **Provider** | A plugin that talks to one platform's API (AWS, Google Cloud, DigitalOcean...). |
| **Resource** | One piece of infrastructure (a cluster, a network, a DNS record). |
| **State** | A file (`terraform.tfstate`) where Terraform records what it created, so it knows what to change next time. |
| **Plan** | A preview: "here's what I will create, change or destroy." |
| **Apply** | Execute the plan. |

The workflow mirrors what you already know:

| Kubernetes | Terraform |
| :--- | :--- |
| `kubectl diff` / `helm template` | `terraform plan` |
| `kubectl apply` | `terraform apply` |
| `kubectl delete` | `terraform destroy` |

---

### Choosing a Cloud for Learning

| Cloud | Managed Kubernetes | Control plane cost | Lab difficulty |
| :--- | :--- | :--- | :--- |
| AWS | **EKS** | Paid per hour | Hardest (IAM, VPC setup) |
| Google Cloud | **GKE** | One free zonal cluster | Medium |
| Azure | **AKS** | Free tier available | Medium |
| DigitalOcean | **DOKS** | Free (non-HA) | Easiest |

We'll use **DigitalOcean**: the simplest setup and lowest cost, so you focus on concepts. The ideas transfer directly to EKS, GKE and AKS.

> **💰 Cost warning:** Cloud resources cost real money **every hour they exist**. Two small worker nodes for an afternoon cost well under one US dollar, but a forgotten cluster costs money every day. Check current prices on the provider's pricing page, and **always finish with Step 28.9 (destroy)**.

---

### Step 28.1: Prerequisites

1. Create a DigitalOcean account.
2. In the DigitalOcean control panel → **API** → **Generate New Token** with read and write scope. Copy it.
3. Install Terraform:
   * **Windows:** `winget install Hashicorp.Terraform`
   * **macOS:** `brew tap hashicorp/tap && brew install hashicorp/tap/terraform`
4. Verify: `terraform version`

Give Terraform the token through an **environment variable**, never in a file:

**Git Bash / macOS / Linux:**
```bash
export DIGITALOCEAN_TOKEN="<your-token>"
```

**PowerShell:**
```powershell
$env:DIGITALOCEAN_TOKEN = "<your-token>"
```

---

### Step 28.2: Create the Terraform Project

In `k8s-learning`, create a folder `terraform-doks/` with four files.

**`versions.tf`**: which providers to download:

```hcl
terraform {
  required_providers {
    digitalocean = {
      source  = "digitalocean/digitalocean"
      version = "~> 2.0"
    }
  }
}

provider "digitalocean" {}
```

* **HCL**: Terraform files use HashiCorp Configuration Language, not YAML, but the idea is the same: declarative blocks.
* **`version = "~> 2.0"`**: Any 2.x version, never 3.0 (which might have breaking changes).
* **`provider "digitalocean" {}`**: Empty, because it reads the token from `DIGITALOCEAN_TOKEN` automatically.

**`variables.tf`**: inputs, with defaults:

```hcl
variable "cluster_name" {
  type    = string
  default = "k8s-lab-cloud"
}

variable "region" {
  type    = string
  default = "sgp1" # Pick the region closest to you, e.g. nyc1, fra1, blr1, sgp1
}

variable "node_size" {
  type    = string
  default = "s-2vcpu-4gb"
}

variable "node_count" {
  type    = number
  default = 2
}
```

Variables are Terraform's equivalent of Helm's `values.yaml`.

**`main.tf`**: the actual infrastructure:

```hcl
data "digitalocean_kubernetes_versions" "current" {}

resource "digitalocean_kubernetes_cluster" "lab" {
  name    = var.cluster_name
  region  = var.region
  version = data.digitalocean_kubernetes_versions.current.latest_version

  node_pool {
    name       = "workers"
    size       = var.node_size
    node_count = var.node_count
  }
}
```

* **`data "..."`**: A **data source** *reads* information without creating anything. Here: "which Kubernetes versions are available?"
* **`resource "digitalocean_kubernetes_cluster" "lab"`**: Create a managed cluster. `lab` is Terraform's internal name for it.
* **`var.region`**: References a variable.
* **`node_pool`**: The group of worker VMs. The control plane is managed by DigitalOcean; you never see or patch it.

**`outputs.tf`**: values to print after creation:

```hcl
output "cluster_id" {
  value = digitalocean_kubernetes_cluster.lab.id
}

output "kubeconfig" {
  value     = digitalocean_kubernetes_cluster.lab.kube_config[0].raw_config
  sensitive = true
}
```

* **`sensitive = true`**: The kubeconfig contains admin credentials. Terraform hides it in normal output.

---

### Step 28.3: Protect Secrets from Git

Create `terraform-doks/.gitignore` **before** anything else:

```text
.terraform/
*.tfstate
*.tfstate.backup
kubeconfig-cloud.yaml
```

> **Critical:** The state file stores **everything** about your resources, including credentials, in plain text. Never commit it. In teams, state is kept in a **remote backend** (an S3 bucket, Terraform Cloud, DigitalOcean Spaces) with locking, so two people can't change infrastructure at the same time.

---

### Step 28.4: Init, Plan, Apply

```bash
cd terraform-doks
terraform init
```

`init` downloads the provider plugin into `.terraform/`.

```bash
terraform plan
```

Read the plan carefully:

```text
  # digitalocean_kubernetes_cluster.lab will be created
  + resource "digitalocean_kubernetes_cluster" "lab" {
      + name    = "k8s-lab-cloud"
      + region  = "sgp1"
      ...
Plan: 1 to add, 0 to change, 0 to destroy.
```

`+` means create, `~` means change, `-` means destroy. **Always read the plan before applying**; a stray `-` on a production database is how outages happen.

```bash
terraform apply
```

Type `yes` to confirm. Creating a cluster takes about 5–10 minutes.

---

### Step 28.5: Connect kubectl to the Cloud Cluster

Save the kubeconfig to a file and point `kubectl` at it (Git Bash / macOS / Linux):

```bash
terraform output -raw kubeconfig > kubeconfig-cloud.yaml
export KUBECONFIG=$PWD/kubeconfig-cloud.yaml
kubectl get nodes
```

```text
NAME            STATUS   ROLES    AGE   VERSION
workers-abc12   Ready    <none>   2m    v1.3x.x
workers-abc1x   Ready    <none>   2m    v1.3x.x
```

* **`KUBECONFIG`**: An environment variable that tells `kubectl` which config file to use. It only affects this terminal, so your local contexts stay untouched in other terminals.

Two real VMs in a data centre. Notice there's no control-plane node listed: it's **managed** (hidden and operated by the provider).

---

### Step 28.6: Deploy Your Helm Chart to the Cloud

Reuse your chart from Step 14, this time with a real cloud load balancer:

```bash
helm install demo ../my-web-chart --set service.type=LoadBalancer --set message="Hello from the cloud!"
kubectl get svc demo-web -w
```

After 1–3 minutes:

```text
NAME       TYPE           CLUSTER-IP     EXTERNAL-IP     PORT(S)
demo-web   LoadBalancer   10.245.12.34   203.0.113.25    80:31234/TCP
```

Open `http://<EXTERNAL-IP>` from **any** device, even your phone on mobile data. Your app is on the public internet.

Remember Step 4, where `LoadBalancer` on Docker Desktop just meant `localhost`? Here it created a **real, billed cloud load balancer**. That's why Step 12 taught you to use one Ingress controller instead of one load balancer per service.

---

### Step 28.7: How Kubernetes Talks to the Cloud

Two built-in integrations did the work:

| Component | What it does | What you saw |
| :--- | :--- | :--- |
| **Cloud Controller Manager (CCM)** | Watches for `type: LoadBalancer` Services and creates real cloud load balancers. | The `EXTERNAL-IP` appeared. |
| **CSI driver** (Container Storage Interface) | Watches PVCs and creates real cloud disks. | Run `kubectl get storageclass`: you'll see `do-block-storage`. A PVC (Step 11) would create a real network disk. |

On AWS, a third integration matters a lot: **IAM Roles for Service Accounts (IRSA)** or **EKS Pod Identity**, which let a Pod's ServiceAccount (Step 13) receive temporary AWS permissions without storing access keys. Google Cloud's equivalent is **Workload Identity**.

---

### Step 28.8: Change Infrastructure Through Code

Scale the node pool to 3 nodes. In `variables.tf`, change `node_count` default to `3`, then:

```bash
terraform plan
```

```text
  ~ node_pool {
      ~ node_count = 2 -> 3
    }
Plan: 0 to add, 1 to change, 0 to destroy.
```

`~` = change in place. Apply it, and `kubectl get nodes` shows a third node within a few minutes. Infrastructure changes now go through the same review-and-apply flow as your app changes.

---

### Step 28.9: Destroy Everything (Do Not Skip)

**Order matters.** The load balancer was created by Kubernetes (the CCM), not by Terraform, so Terraform doesn't know about it. Delete it through Kubernetes first:

```bash
helm uninstall demo
kubectl get svc
```

Wait until `demo-web` is gone. Then destroy the cluster:

```bash
terraform destroy
```

Type `yes`. Finally, **log in to the DigitalOcean control panel** and confirm there are no leftover **Load Balancers** or **Volumes**. Orphaned resources keep billing.

Reset your terminal back to local clusters:

**Git Bash / macOS / Linux:** `unset KUBECONFIG`
**PowerShell:** `Remove-Item Env:KUBECONFIG`

---

### Your Turn
1. Create the token, install Terraform, and write the four `.tf` files plus `.gitignore`.
2. Run `terraform init`, read `terraform plan`, then `terraform apply`.
3. Connect with `KUBECONFIG` and see your managed nodes.
4. Install your Helm chart with `type=LoadBalancer` and open it from your phone.
5. Scale the node pool through code.
6. **Destroy everything** in the right order and check the control panel.

Once your cloud bill is back to zero, we will finish with **Step 29: The Capstone Project — Putting It All Together**.
