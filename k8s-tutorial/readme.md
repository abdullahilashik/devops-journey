# Kubernetes from Zero to Confident

**A hands-on, step-by-step Kubernetes course for complete beginners — on your own laptop, with no cloud account and no cost.**

You will start by asking "what is Kubernetes?" and finish by deploying your own application with a Helm chart from a Jenkins pipeline. Every chapter is practical: you type the commands, see the real output, break things on purpose, and fix them.

---

## About this course

Kubernetes (often written **K8s** — "K", 8 letters, "s") is the system most companies use to run containers in production. It starts containers, restarts them when they crash, spreads them across machines, connects them on a network, and updates them without downtime.

Most Kubernetes tutorials either stay at "hello world" or jump straight into cloud clusters that cost money. This course walks the middle path: one concept at a time, each one tried on a real cluster running on your own Windows laptop through Docker Desktop.

## Who this course is for

- Developers and DevOps beginners who know **basic Docker** (images, containers, `docker build`, `docker run`) and want the next step.
- People following a DevOps roadmap who reached the "Kubernetes" part and feel lost.
- Anyone preparing for a junior DevOps / cloud role who needs real hands-on Kubernetes experience.

## Prerequisites

| You need | Why |
|---|---|
| Windows 10/11 laptop with **8 GB RAM or more** (16 GB recommended) | Kubernetes runs locally inside Docker Desktop |
| **Docker Desktop** installed | It provides the Kubernetes cluster (set up in Chapter 1.3) |
| Basic Docker knowledge | You should know what an image and a container are |
| **VS Code** (or any editor) | To write YAML files |
| Basic terminal use (PowerShell) | All commands are typed in PowerShell |

No cloud account, no credit card, and no prior Kubernetes knowledge are needed. The cloud section (Section 10) is reading-only.

## What you will learn

- How Kubernetes works inside: the control plane, nodes, and how a command becomes a running container.
- Running applications with **Pods**, **Deployments**, **Jobs**, **CronJobs**, **DaemonSets** and **StatefulSets**.
- Networking with **Services**, **DNS** and **Ingress** — and how to reach your apps from your browser.
- Configuring apps with **ConfigMaps** and **Secrets**, and sharing a cluster safely with **Namespaces**, **resource limits** and **RBAC**.
- Keeping apps healthy with **probes** and scaling them automatically with the **Horizontal Pod Autoscaler**.
- Keeping data with **Volumes**, **PersistentVolumes** and **StorageClasses**.
- Packaging and deploying apps with **Helm**.
- A repeatable method to **troubleshoot** the most common Kubernetes errors.
- How real teams run Kubernetes in the cloud (**EKS** and **kops**).
- A complete **capstone project**: build, package and deploy your own app with Helm from a Jenkins pipeline.

---

## Course curriculum

### Section 1 — Getting Started
1. [What is Kubernetes?](01-getting-started/01-what-is-kubernetes.md)
2. [Kubernetes architecture](01-getting-started/02-architecture.md)
3. [Lab setup: Kubernetes on Docker Desktop](01-getting-started/03-lab-setup.md)
4. [kubectl essentials](01-getting-started/04-kubectl-essentials.md)
5. [YAML manifests, labels and selectors](01-getting-started/05-yaml-manifests-labels-selectors.md)

### Section 2 — Workloads
1. [Pods](02-workloads/01-pods.md)
2. [Multi-container pods and init containers](02-workloads/02-multi-container-and-init-containers.md)
3. [ReplicaSets](02-workloads/03-replicasets.md)
4. [Deployments](02-workloads/04-deployments.md)
5. [Scaling, rolling updates and rollbacks](02-workloads/05-scaling-rolling-updates-rollbacks.md)
6. [Jobs and CronJobs](02-workloads/06-jobs-and-cronjobs.md)
7. [DaemonSets](02-workloads/07-daemonsets.md)

### Section 3 — Networking
1. [Services: ClusterIP](03-networking/01-services-clusterip.md)
2. [NodePort and LoadBalancer](03-networking/02-nodeport-and-loadbalancer.md)
3. [DNS and service discovery](03-networking/03-dns-and-service-discovery.md)
4. [Ingress](03-networking/04-ingress.md)

### Section 4 — Configuration
1. [ConfigMaps](04-configuration/01-configmaps.md)
2. [Secrets](04-configuration/02-secrets.md)
3. [Resource requests and limits](04-configuration/03-resource-requests-and-limits.md)
4. [Namespaces and resource quotas](04-configuration/04-namespaces-and-resource-quotas.md)

### Section 5 — Health and Autoscaling
1. [Liveness, readiness and startup probes](05-health-and-autoscaling/01-liveness-readiness-startup-probes.md)
2. [metrics-server](05-health-and-autoscaling/02-metrics-server.md)
3. [Horizontal Pod Autoscaler](05-health-and-autoscaling/03-horizontal-pod-autoscaler.md)

### Section 6 — Storage
1. [Volumes: emptyDir and hostPath](06-storage/01-volumes-emptydir-hostpath.md)
2. [PersistentVolumes and PersistentVolumeClaims](06-storage/02-persistent-volumes-and-claims.md)
3. [StorageClasses and dynamic provisioning](06-storage/03-storageclasses.md)
4. [StatefulSets](06-storage/04-statefulsets.md)

### Section 7 — Security
1. [ServiceAccounts and RBAC](07-security/01-serviceaccounts-and-rbac.md)
2. [Security context](07-security/02-security-context.md)

### Section 8 — Helm
1. [What is Helm?](08-helm/01-what-is-helm.md)
2. [Using public charts](08-helm/02-using-public-charts.md)
3. [Create your own chart](08-helm/03-create-your-own-chart.md)
4. [Values and templates](08-helm/04-values-and-templates.md)

### Section 9 — Troubleshooting
1. [Debugging pods](09-troubleshooting/01-debugging-pods.md)
2. [Debugging services and networking](09-troubleshooting/02-debugging-services-and-networking.md)

### Section 10 — Kubernetes in the Cloud (reading only)
1. [Managed Kubernetes with Amazon EKS](10-cloud-kubernetes/01-managed-kubernetes-eks.md)
2. [Self-managed clusters with kops](10-cloud-kubernetes/02-self-managed-with-kops.md)

### Section 11 — Capstone Project
1. [Containerize the app](11-capstone-project/01-containerize-the-app.md)
2. [A Helm chart for the app](11-capstone-project/02-helm-chart-for-the-app.md)
3. [Deploy with Jenkins](11-capstone-project/03-deploy-with-jenkins.md)

---

## How each chapter works

Every chapter file has two parts.

**Part 1 — The lesson** (for learning)

| Block | What it gives you |
|---|---|
| What you'll build | The outcome, stated before you start |
| Key terms | Every new word explained in plain English |
| Concepts | The idea behind the feature, with simple diagrams |
| Hands-on | Step-by-step commands with the real output you should see |
| How it works | What happened inside the cluster |
| Common errors and fixes | What usually goes wrong and how to fix it |
| Cleanup | How to remove everything the chapter created |
| Recap and Practice | A summary and exercises, with answers |

**Part 2 — 🎬 Recording script** (for teaching)

A scene-by-scene script for filming the chapter as a video lesson: what to show on screen, what to say (full narration you can read aloud), what to type, rough timestamps, a "before you record" checklist and editing notes.

## How to use this course

**As a learner**
1. Go in order. Each chapter builds on the previous one.
2. Type every command yourself — do not copy-paste blindly. Compare your output with the expected output.
3. Do the Practice exercises before opening the answers.
4. Always run the Cleanup step before moving on, so each chapter starts from a clean cluster.

**As an instructor (recording your own course)**
1. Only record a chapter once you can teach it without reading the lesson part.
2. Run the chapter's hands-on once as a rehearsal, then run Cleanup so the recording starts from a clean state.
3. Go through the "Before you record" checklist.
4. Record scene by scene. Short scenes are easier to re-take and edit.
5. Use the editing notes to cut waiting time (for example, image downloads) and add callouts.

## Lab environment used in this course

The course was written and tested on:

- Windows 11, PowerShell 5.1
- Docker Desktop with Kubernetes enabled (single-node cluster, Kubernetes v1.36)
- kubectl v1.36

Three facts about this setup that you will meet again and again (all explained in Chapter 1.3):

1. **LoadBalancer services open at `http://localhost:<port>`** — Docker Desktop provides the load balancer.
2. **NodePort services cannot be opened from Windows directly** — the cluster's node runs inside a container, so we use `kubectl port-forward` to reach them.
3. **Images you build locally are not automatically visible to the cluster** — you load them into the cluster with one command before using them.

Each chapter states whether its commands were tested on this setup. Chapters that need tools or accounts not available in the lab are marked as untested.

---

## Repository layout

```
k8s-tutorial/
├── readme.md                     ← you are here
├── 01-getting-started/           ← one folder per section
│   ├── 01-what-is-kubernetes.md  ← one file per chapter (lesson + recording script)
│   └── ...
├── 02-workloads/
└── ...
```
