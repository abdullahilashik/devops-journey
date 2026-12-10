# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A personal DevOps learning journal. It is mostly Markdown notes plus a few small hands-on labs that run in Docker on a Windows host. There is no application build, lint or test suite: `lab/express-web/package.json` has only a placeholder `test` script that exits with an error.

- `devops-60-days/`: notes that follow the "60 Days DevOps" YouTube course (@devopssteps). There is one file per day, grouped into `module-N_<topic>/` folders. `README.md` holds the day-by-day syllabus.
- `Kubernetes/`: separate chapter notes (`chapter-N.md`, `introduction.md`).
- `ai-tutor/`: saved AI tutoring conversations (for example `ansible.md`).
- `docker/`, `lab/`, `ansible-lab/`: runnable labs, described below.

## Labs and how they connect

The three labs make up one local CI/CD chain (CI/CD: continuous integration and continuous delivery, meaning code is built, packaged and deployed automatically):

1. **Jenkins in Docker** (`docker/`): a `jenkins/jenkins:lts` image with the static Docker CLI added, so pipeline jobs can run `docker build` and `docker push`. The compose file mounts the **Windows Docker named pipe** (`//./pipe/docker_engine`) rather than `/var/run/docker.sock`. The socket lines are commented out for Linux hosts.
   - `cd docker && docker compose up -d --build` starts Jenkins at http://localhost:8080.
2. **App + pipeline** (`lab/express-web/`): a single-file Express app (`index.js`, port 3000), its `Dockerfile` (based on `node:22`) and a `Jenkinsfile` that builds the image and pushes it to Docker Hub as `ashikarefin/express-web:latest`.
   - Run it locally: `cd lab/express-web && npm install && node index.js`
3. **Ansible lab** (`ansible-lab/`): one controller container and two SSH "server" containers (`node1`, `node2`), all built from Ubuntu 22.04. Ansible is an agentless configuration-management tool that connects to the servers over SSH and applies playbooks (YAML task lists). The node containers mount the host Docker socket, so `deploy.yml` can pull and run an app image on them and publish it on port 80 (node1 → http://localhost:8081, node2 → http://localhost:8082).
   - `cd ansible-lab && docker compose up -d --build`
   - `docker exec -it ansible-controller bash`, then inside `/workspace` (the lab folder, mounted):
     - `ansible all -m ping`
     - `ansible-playbook web-setup.yml` (installs Nginx)
     - `ansible-playbook deploy.yml` (deploys the app container to node1)
   - `ANSIBLE_CONFIG=/workspace/ansible.cfg` is set in compose. Host key checking is disabled in `ansible.cfg` (see also the root `readme.md`).

## Things to know before changing the labs

- Inventory groups: `node1` is in `[servers]`, but `node2` is in `[host]`. Playbooks that target `servers` therefore reach node1 only, even though a comment in `web-setup.yml` says "both".
- The image names do not match: the Jenkinsfile pushes `ashikarefin/express-web:latest`, while `deploy.yml` pulls `ashikarefin/jenkins-web:latest`.
- The Jenkinsfile `Commit` stage clones `github.com/abdullahilashik/nestjs-queue`, not this app.
- Lab credentials (`root`/`root` over SSH) are hard-coded on purpose, for local practice only.
- `.gitignore` excludes `node_modules` and `jenkins_home`.
