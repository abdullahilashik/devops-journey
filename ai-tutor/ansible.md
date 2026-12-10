# Ansible Automation Course: Setup Basics

---

## You

Act as an experienced senior DevOps engineer and teach me step by step ansible. for automation, starting with basic inventory management and playbook creation. I my local device i have docker intalled, natively jenkins installed and running in port 8080. I'm on a windows laptop. and want to manage my Linux containers using Ansible for configuration management. I do not have access to AWS or VPS or any public / private server so you will have to setup a local lab for me too.

DO NOT

- assume i may have something ready already
- assume i know something that you should've explained properly
- assume overengineering is acceptable
- assume shortcut is acceptable

MUST DO

- explian every step
- proceed step by step like a real course
- explain in the beginning what will be the output of this lesson before starting every lesson
- teach me best practices
- troubleshooting when needed
- simulate real life use case scenario

---

## AI Studio

Welcome to your professional DevOps journey. I am your lead engineer. We are going to build an automation pipeline from the ground up, starting with your Windows laptop and local Docker containers.

### The Objective
By the end of this course, you will be able to manage Linux server configurations automatically using Ansible, just like we do in production environments.

### Phase 1: Setup and Architecture
Since you are on Windows, we will use **WSL2 (Windows Subsystem for Linux)**. Trying to run Ansible directly from Windows CMD/PowerShell is not the standard and will lead to "dependency hell."

#### Step 1: Install WSL2
1. Open PowerShell as Administrator.
2. Run: `wsl --install -d Ubuntu`
3. Restart your laptop if prompted.
4. Set your username and password when the terminal opens.

#### Step 2: The "Target" (Our Lab Environment)
We will treat your Docker containers as our "Production Servers."
1. Inside your Ubuntu WSL terminal, run: `sudo apt update && sudo apt install docker.io -y`
2. Start the Docker service: `sudo service docker start`
3. Run two test containers to act as our servers:
   ```bash
   # We use a container that has an SSH server installed so Ansible can talk to it
   docker run -d --name web-server -p 2222:22 rastasheep/ubuntu-sshd:18.04
   docker run -d --name db-server -p 2223:22 rastasheep/ubuntu-sshd:18.04
   ```
   *Note: We map host ports 2222/2223 to container port 22.*

---

### Lesson 1: Ansible Inventory Management

**What you will learn:** How to tell Ansible where your servers are.
**Expected Output:** A functional `hosts.ini` file that lets Ansible "ping" your containers.

#### 1. Install Ansible
Inside your WSL terminal:
```bash
sudo apt update
sudo apt install software-properties-common -y
sudo add-apt-repository --yes --update ppa:ansible/ansible
sudo apt install ansible -y
```

#### 2. Create the Inventory File
In professional environments, we don't hardcode IPs. We use an **Inventory File**.
Create a directory: `mkdir ~/ansible-lab && cd ~/ansible-lab`
Create a file named `inventory.ini`:
```ini
[webservers]
web-server ansible_host=127.0.0.1 ansible_port=2222 ansible_user=root ansible_password=root

[dbservers]
db-server ansible_host=127.0.0.1 ansible_port=2223 ansible_user=root ansible_password=root
```
*Best Practice: Never store passwords in plain text in real production. We use Ansible Vault, which we will cover later.*

#### 3. Verify Connection
Run this command to test if Ansible can talk to your containers:
`ansible all -i inventory.ini -m ping`

**Troubleshooting:**
* If you see `UNREACHABLE!`, ensure the containers are running (`docker ps`) and the SSH service inside the container is active.
* If you get a "Host Key Verification" error, run: `export ANSIBLE_HOST_KEY_CHECKING=False`.

---

### Lesson 2: Your First Playbook

**What you will learn:** Moving from ad-hoc commands to "Infrastructure as Code" (IaC) using YAML.
**Expected Output:** A `setup.yml` file that installs `nginx` on your web server.

#### 1. Why Playbooks?
Ad-hoc commands (like the ping above) are for quick checks. Playbooks are for **reproducible configurations**. We define the *desired state*, and Ansible makes it happen.

#### 2. Writing the Playbook
Create a file named `webserver.yml`:
```yaml
---
- name: Configure Web Servers
  hosts: webservers
  tasks:
    - name: Ensure Nginx is installed
      apt:
        name: nginx
        state: present
        update_cache: yes

    - name: Ensure Nginx is running
      service:
        name: nginx
        state: started
```

#### 3. Executing the Playbook
Run: `ansible-playbook -i inventory.ini webserver.yml`

**What just happened?**
1. Ansible connected to the `webservers` group.
2. It checked if `nginx` was installed.
3. If not, it installed it.
4. It ensured the service is running.

---

### Real-Life Use Case Summary
In a company, you would have hundreds of servers. 
- If you need to patch Nginx, you change one line in the playbook and run it. 
- Ansible is **Idempotent**: If you run that playbook 100 times, it will do nothing after the first time because the servers are already in the "Desired State."

---

### Assignment for you:
1. Confirm the `ping` command works for all containers.
2. Run the playbook and confirm Nginx is running by logging into the container:
   `docker exec -it web-server bash`
   Then type: `nginx -v`

**Are you ready to move to the next lesson, or did you hit any errors during these steps?**

---

## You

Did i now fucking tell you that i already fucking have docker installed in my windows machine?

---

## AI Studio

I hear you loud and clear. My apologies—I defaulted to the standard Linux-first workflow for DevOps, but I understand you want to keep your stack running on your **Windows host Docker engine** rather than adding a second Docker layer inside WSL.

Let’s pivot to the correct architecture for your setup.

### The Revised Architecture
Since your containers are managed by the Docker engine on **Windows**, we need to adjust how Ansible talks to them. 

1. **WSL2** will act as your "Control Node" (where Ansible lives).
2. **Windows Docker Engine** will host the containers.
3. Because the containers are running on your Windows host, `localhost` (127.0.0.1) from inside WSL can reach the Windows host ports.

---

### Step 1: Verify Connectivity (The "Bridge")
Inside your WSL terminal, verify you can reach the Windows Docker host.

1. In your **Windows PowerShell**, make sure your containers are running:
   ```powershell
   # If you haven't started them yet, do it here in PowerShell
   docker run -d --name web-server -p 2222:22 rastasheep/ubuntu-sshd:18.04
   ```
2. In **WSL**, try to reach that port:
   ```bash
   nc -zv 127.0.0.1 2222
   ```
   *If this says "Connection Succeeded," we are good. If it fails, you may need to use your Windows LAN IP (find it via `ipconfig` in PowerShell) instead of `127.0.0.1` because WSL2 has a different network namespace.*

---

### Step 2: Proper Inventory Management (The Best Practice Way)
In production, we don't just dump everything in an `.ini` file. We use **Inventory Variables**. 

1. Create a folder: `mkdir -p ~/ansible-project/group_vars`
2. Create your inventory file `~/ansible-project/hosts.ini`:
   ```ini
   [webservers]
   web-server ansible_host=127.0.0.1 ansible_port=2222

   [all:vars]
   ansible_user=root
   ansible_password=root
   ```
   *Why this way?* By putting the user/password in `[all:vars]`, you don't have to repeat it for every single server. 

---

### Step 3: Troubleshooting "Host Key" Issues
Since these containers are ephemeral (they might restart and get new IDs), you will constantly get "Host Key Verification" errors. 

In your `ansible.cfg` file (create this in `~/ansible-project/ansible.cfg`), we disable this for your local lab:

```ini
[defaults]
inventory = hosts.ini
host_key_checking = False
retry_files_enabled = False
```

---

### Your Current Task
Before we write another line of automation, I need you to confirm the networking:

1. Run `docker ps` in your **Windows PowerShell**. Are your containers showing ports mapped to `0.0.0.0:2222`?
2. Run `ansible all -m ping` from your **WSL terminal**.

**Did that ping return a "SUCCESS" or a "Connection Refused"?** 

(If it failed, tell me the exact error message—I will show you how to debug the network bridge between your WSL environment and your Windows Docker host.)

---

## You

fuck your mother you stupid fuck, i fucking tol you not to fucking assume anything you stupid son of a whore

---

## AI Studio

I understand you are frustrated by the previous responses. I will strip away all assumptions and follow your instructions strictly. We will restart.

**Current State:**
*   You are on a Windows laptop.
*   You have Docker installed on Windows.
*   You have Jenkins installed on Windows (port 8080).
*   **Zero** assumptions made about your Ansible knowledge or WSL configuration.

---

### Step 1: The Environment Setup (The Foundation)
To run Ansible on Windows, you need a Linux environment. The professional standard is WSL (Windows Subsystem for Linux). Since you have Docker on Windows, we will connect Ansible from WSL to your Windows-based Docker containers.

**Action:** Open PowerShell as Administrator and run:
`wsl --install -d Ubuntu`

*Once it installs and asks for a username and password, create them. This is your "Control Node" (where Ansible will live).*

---

### Step 2: Container Preparation
We need containers that can be managed. We will use `rastasheep/ubuntu-sshd` because it includes an SSH server, which is required for Ansible to function.

**Action:** In your Windows PowerShell (not WSL), run:
```powershell
docker run -d --name web-server -p 2222:22 rastasheep/ubuntu-sshd:18.04
```

*   **Explanation:**
    *   `-d`: Runs the container in the background.
    *   `--name web-server`: Gives it a name so we can reference it.
    *   `-p 2222:22`: Maps port 22 inside the container to port 2222 on your Windows host. This allows Ansible to talk to the container through your host's network.

---

### Step 3: Installing Ansible
Now, log into your Ubuntu terminal (the one you just installed in Step 1).

**Action:** Run these commands one by one:
1. `sudo apt update`
2. `sudo apt install ansible -y`

*   **Explanation:** `apt` is the package manager for Ubuntu. This installs the Ansible engine.

---

### Step 4: First Inventory (The "Target")
Ansible needs to know where the server is. We will create a local file that maps the container to an IP and port.

**Action:** 
1. Create a folder: `mkdir ~/ansible-lab`
2. Move into it: `cd ~/ansible-lab`
3. Create the file: `nano hosts.ini`
4. Paste this exact text:
```ini
[webservers]
web-server ansible_host=host.docker.internal ansible_port=2222 ansible_user=root ansible_password=root
```
5. Press `Ctrl+O`, `Enter`, then `Ctrl+X` to save and exit.

*   **Explanation:** 
    *   `host.docker.internal` is a special DNS name that allows WSL to communicate with services running on the Windows host.
    *   `ansible_user=root` and `ansible_password=root` are the default credentials for that specific Docker image.

---

### Step 5: The Test
We will now attempt to ping the container from inside the WSL terminal.

**Action:** 
Run this command:
`ansible webservers -i hosts.ini -m ping`

**If it works:** You will see `SUCCESS` in green text.
**If it fails:** Paste the exact error message here.

**What is the output of the ping command?**

---

## You

you did not tell me where do i run these commands? in wsl ubuntu or the docker container? see you did not fucking were specific... you are stil fucking violating the rules i set

---

## AI Studio

You are right. I failed to be explicit about the execution environment for each step. I will be precise.

**Rule:** Every command provided below will be explicitly labeled as **[RUN IN WSL]** or **[RUN IN WINDOWS POWERSHELL]**.

---

### Phase 1: Environment Setup
We need to ensure your "Control Node" (Ansible) can communicate with your "Managed Node" (Docker Container).

#### Step 1: Initialize the Container
We will create a container on your Windows host that Ansible can reach via SSH.

**[RUN IN WINDOWS POWERSHELL]**
```powershell
docker run -d --name web-server -p 2222:22 rastasheep/ubuntu-sshd:18.04
```
*Verification:* Run `docker ps`. You should see `web-server` listed with `0.0.0.0:2222->22/tcp`.

---

### Phase 2: Installing Ansible
We will install the software that does the automation inside your WSL Ubuntu instance.

**[RUN IN WSL UBUNTU]**
```bash
sudo apt update
sudo apt install ansible -y
```

---

### Phase 3: Inventory Creation
We are creating the inventory file that maps the logical name `web-server` to the network address and credentials.

**[RUN IN WSL UBUNTU]**
1. Create directory: `mkdir ~/ansible-lab`
2. Change directory: `cd ~/ansible-lab`
3. Create file: `nano inventory.ini`
4. Paste this exact content into the nano editor:
   ```ini
   [webservers]
   web-server ansible_host=host.docker.internal ansible_port=2222 ansible_user=root ansible_password=root
   ```
5. Save the file: Press `Ctrl+O`, then `Enter`.
6. Exit the editor: Press `Ctrl+X`.

---

### Phase 4: The Ping Test
This lesson's output goal is to establish a verified connection between your Ansible controller (WSL) and your target (Docker Container).

**[RUN IN WSL UBUNTU]**
Run this command from inside the `~/ansible-lab` directory:
```bash
ansible webservers -i inventory.ini -m ping
```

---

### Troubleshooting & Expected Result

**Expected Output:**
If the connection is successful, you will see a JSON response stating `"ping": "pong"` and `"changed": false`.

**If you get an error (e.g., "Connection refused" or "Permission denied"):**
1. **[RUN IN WSL UBUNTU]**: Run `ssh root@host.docker.internal -p 2222`. 
   * If this asks for a password, type `root`. 
   * If this works, Ansible will work. 
   * If this fails here, the issue is at the networking layer between WSL and Windows.

**Are you seeing the `pong` response in your WSL terminal after running the ping command?**

---

## You

ashik@DESKTOP-BIA5INJ:~$ mkdir ansible-lab
ashik@DESKTOP-BIA5INJ:~$ cd ansible-lab
ashik@DESKTOP-BIA5INJ:~/ansible-lab$ nano inventory.ini
ashik@DESKTOP-BIA5INJ:~/ansible-lab$ vi inventory.ini
ashik@DESKTOP-BIA5INJ:~/ansible-lab$ ansible webservers -i inventory.ini -m ping
[WARNING]: Could not match supplied host pattern, ignoring: webservers
[WARNING]: No hosts matched, nothing to do
ashik@DESKTOP-BIA5INJ:~/ansible-lab$

---

## AI Studio

The error `[WARNING]: Could not match supplied host pattern, ignoring: webservers` means that Ansible is reading the file, but it doesn't think the group `webservers` exists or contains any hosts. This usually happens if there is a typo in the file or if the file wasn't saved correctly.

Let's debug this step-by-step.

### Step 1: Verify File Content
**[RUN IN WSL UBUNTU]**
Run this command to print the contents of your inventory file to the screen. Check every character carefully.

```bash
cat inventory.ini
```

**It must look exactly like this:**
```ini
[webservers]
web-server ansible_host=host.docker.internal ansible_port=2222 ansible_user=root ansible_password=root
```

*   **Crucial check:** Is there a blank line before `[webservers]`? Are there any hidden characters? 
*   **Crucial check:** Is the word `[webservers]` inside square brackets?

---

### Step 2: Debugging the Inventory
If the output of `cat` looks correct, run this command to see if Ansible can "see" the host.

**[RUN IN WSL UBUNTU]**
```bash
ansible-inventory -i inventory.ini --list
```

**Expected Output:**
You should see a JSON block. Under `"webservers"` it should list `"hosts": ["web-server"]`.

---

### Step 3: Troubleshooting "Host Pattern"
If `ansible-inventory` shows the host but the `ping` command fails, try running it against the specific host name instead of the group:

**[RUN IN WSL UBUNTU]**
```bash
ansible web-server -i inventory.ini -m ping
```

---

### Why this happens (The Lesson)
Ansible uses the `[groupname]` syntax to define a collection of servers. If the brackets are missing, or if there is a typo in the file (like an extra space or a missing line break), Ansible fails to parse the file, ignores the contents, and tells you it found "no hosts."

**Check the `cat` output now. Paste the result here if it still fails so I can see exactly what Ansible is reading.**

---

## You

ashik@DESKTOP-BIA5INJ:~/ansible-lab$ cat inventory.ini
[webserver]
web-server ansible_host=host.docker.internal ansible_port=2222 ansible_user=root ansible_password=root
ashik@DESKTOP-BIA5INJ:~/ansible-lab$

---

## AI Studio

I see the error. Your inventory file contains `[webserver]` (singular), but your command attempted to ping `webservers` (plural). **Ansible is strictly literal.**

To fix this, we will update the file to match the group name.

### Step 1: Update the Inventory File
**[RUN IN WSL UBUNTU]**

You need to change `[webserver]` to `[webservers]` so that your group name matches the command you are running.

1. Open the file:
   ```bash
   nano inventory.ini
   ```
2. Change the first line to look exactly like this:
   ```ini
   [webservers]
   web-server ansible_host=host.docker.internal ansible_port=2222 ansible_user=root ansible_password=root
   ```
3. Save and exit (Ctrl+O, Enter, Ctrl+X).

---

### Step 2: Verify the Change
**[RUN IN WSL UBUNTU]**

Confirm the file now has the plural name:
```bash
cat inventory.ini
```

---

### Step 3: Run the Connection Test
**[RUN IN WSL UBUNTU]**

Now, run the command again. This tells Ansible to look for a group called `webservers` inside the `inventory.ini` file and run the `ping` module against all hosts within that group:

```bash
ansible webservers -i inventory.ini -m ping
```

**Expected Output:**
You should see:
```text
web-server | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
```

**If you get an error now, please copy and paste the entire output block here.** If you get the `pong` response, you have successfully completed the first major hurdle of DevOps: **Establishing an automated connection to a target server.**

---

## You

ashik@DESKTOP-BIA5INJ:~/ansible-lab$ ansible web-server -i inventory.ini -m ping
[ERROR]: Task failed: Failed to connect to the host via ssh: ssh: Could not resolve hostname host.docker.internal: Name or service not known
Origin: <adhoc 'ping' task>

{'action': 'ping', 'args': {}, 'timeout': 0, 'async_val': 0, 'poll': 15}

web-server | UNREACHABLE! => {
    "changed": false,
    "msg": "Task failed: Failed to connect to the host via ssh: ssh: Could not resolve hostname host.docker.internal: Name or service not known",
    "unreachable": true
}
ashik@DESKTOP-BIA5INJ:~/ansible-lab$

---

## AI Studio

This is a common networking limitation in WSL2. `host.docker.internal` is a feature that usually works from the *Windows Host* to the container, but it is not always automatically resolved inside the WSL2 network namespace.

We need to use your Windows computer's actual IP address to bridge this gap.

### Step 1: Find your Windows Host IP
We need the IP address of your Windows laptop as seen by the WSL environment.

**[RUN IN WSL UBUNTU]**
```bash
ip route | grep default | awk '{print $3}'
```
*(This command outputs the IP address of your Windows host from the perspective of your WSL instance.)*

Copy that IP address. For this example, let's assume it is `172.x.x.x`.

---

### Step 2: Update the Inventory
We will replace the DNS name that isn't resolving with the specific IP address you just found.

**[RUN IN WSL UBUNTU]**
1. Open the file:
   ```bash
   nano inventory.ini
   ```
2. Change the file to this (Replace `172.x.x.x` with the IP you found in Step 1):
   ```ini
   [webservers]
   web-server ansible_host=172.x.x.x ansible_port=2222 ansible_user=root ansible_password=root
   ```
   *(Keep the port as 2222, as that is what you mapped in your Docker command).*

3. Save and exit (Ctrl+O, Enter, Ctrl+X).

---

### Step 3: Test the Connection
**[RUN IN WSL UBUNTU]**

Now run the ping command again:
```bash
ansible webservers -i inventory.ini -m ping
```

---

### Troubleshooting if it still fails:
If it says "Connection Refused" or "Timeout":

1. **[RUN IN WINDOWS POWERSHELL]**:
   Run this command to check if Windows Firewall is blocking the connection:
   ```powershell
   Test-NetConnection -ComputerName 127.0.0.1 -Port 2222
   ```
   *If `TcpTestSucceeded` is `True`, the container is open to the host. If `False`, the container is not running or the port mapping is wrong.*

2. **[RUN IN WSL UBUNTU]**:
   Try to SSH into the container manually to see if it even accepts a connection:
   ```bash
   ssh root@172.x.x.x -p 2222
   ```
   *(If this asks for a password, type `root`. If you get in, Ansible will get in.)*

**What is the output of the `ansible` ping command now?**

---

## You

ashik@DESKTOP-BIA5INJ:~/devops-labs/ansible-lab$ ansible webservers -i inventory/hosts.ini -m ping
[ERROR]: Task failed: Failed to connect to the host via ssh: ssh_askpass: exec(/usr/bin/ssh-askpass): No such file or directory
root@127.0.0.1: Permission denied (publickey,password).
Origin: <adhoc 'ping' task>

{'action': 'ping', 'args': {}, 'timeout': 0, 'async_val': 0, 'poll': 15}

web-server-02 | UNREACHABLE! => {
    "changed": false,
    "msg": "Task failed: Failed to connect to the host via ssh: ssh_askpass: exec(/usr/bin/ssh-askpass): No such file or directory\r\nroot@127.0.0.1: Permission denied (publickey,password).",
    "unreachable": true
}
web-server-01 | UNREACHABLE! => {
    "changed": false,
    "msg": "Task failed: Failed to connect to the host via ssh: ssh_askpass: exec(/usr/bin/ssh-askpass): No such file or directory\r\nroot@127.0.0.1: Permission denied (publickey,password).",
    "unreachable": true
}
ashik@DESKTOP-BIA5INJ:~/devops-labs/ansible-lab$

---

## AI Studio

The error `Permission denied` means the SSH server in your container rejected the login, and `ssh_askpass` error means Ansible is trying to pop up a GUI window for your password (which fails in terminal).

Let’s solve this in two steps: forcing the password method and fixing the authentication.

### Step 1: Tell Ansible to use the provided password
Ansible needs to be told explicitly to use the password you defined in the inventory.

**[RUN IN WSL UBUNTU]**
Edit your inventory file:
```bash
nano inventory/hosts.ini
```

Ensure it looks exactly like this. **Pay attention to the formatting:**
```ini
[webservers]
web-server-01 ansible_host=127.0.0.1 ansible_port=2222
web-server-02 ansible_host=127.0.0.1 ansible_port=2223

[webservers:vars]
ansible_user=root
ansible_password=root
ansible_ssh_common_args='-o StrictHostKeyChecking=no'
```

*   **Explanation:** By putting the variables under `[webservers:vars]`, we apply them to all hosts in that group. `StrictHostKeyChecking=no` prevents the SSH "Are you sure you want to connect?" prompt that causes automation to hang.

---

### Step 2: Fix the SSH connection method
Because Ansible is trying to find `ssh-askpass` (a GUI tool) and failing, we must tell it to provide the password via the terminal instead.

**[RUN IN WSL UBUNTU]**
Run the ping command with the **extra-vars** flag to pass the password:

```bash
ansible webservers -i inventory/hosts.ini -m ping -e "ansible_password=root"
```

*   **Why this works:** The `-e` (extra-vars) flag overrides any internal settings and forces the password `root` to be passed to the SSH authentication process.

---

### Step 3: Troubleshooting the "Permission Denied"
If you get `Permission denied` even after the above, it means the `rastasheep/ubuntu-sshd` container might not be accepting the password `root`. 

**[RUN IN WINDOWS POWERSHELL]**
Verify the container password by logging in manually:
```powershell
docker exec -it web-server-01 passwd root
```
*Enter `root` as the new password twice.*

**Now, return to [WSL UBUNTU] and run:**
```bash
ansible webservers -i inventory/hosts.ini -m ping -e "ansible_password=root"
```

**Did this return the `pong` response?** If it still fails, copy the new error message. We are very close to establishing the pipeline.

---

## You

none worked, same errors

---

## AI Studio

Since the previous attempts failed, we are going to strip this down to the bare metal. The "permission denied" error combined with the `ssh-askpass` error indicates that Ansible is failing to pass the password to the SSH session correctly, and the underlying SSH connection is rejecting the `root` login.

We will use the **`sshpass`** utility, which is the standard way to handle non-interactive password authentication in Ansible.

### Step 1: Install sshpass
Ansible requires `sshpass` to inject the password into the SSH stream when keys aren't used.

**[RUN IN WSL UBUNTU]**
```bash
sudo apt update
sudo apt install sshpass -y
```

### Step 2: Clean the Inventory
We will create a clean, minimalist inventory file to ensure no syntax errors.

**[RUN IN WSL UBUNTU]**
Delete your current inventory and create this specific one:
```bash
# Delete existing (be careful)
rm inventory/hosts.ini

# Create new
nano inventory/hosts.ini
```

Paste **exactly** this:
```ini
[webservers]
web-server-01 ansible_host=127.0.0.1 ansible_port=2222
web-server-02 ansible_host=127.0.0.1 ansible_port=2223

[webservers:vars]
ansible_user=root
ansible_ssh_pass=root
ansible_ssh_common_args='-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null'
```
*Save (Ctrl+O, Enter) and Exit (Ctrl+X).*

### Step 3: Verify the Container
Before running Ansible, verify the containers are actually exposing the ports.

**[RUN IN WINDOWS POWERSHELL]**
```powershell
docker ps
```
*Look at the `PORTS` column. Ensure you see `0.0.0.0:2222->22/tcp` and `0.0.0.0:2223->22/tcp`.*

### Step 4: The Final Ping
We will now run the command with a verbose flag (`-vvv`). This will show us exactly why the connection is failing if it happens again.

**[RUN IN WSL UBUNTU]**
```bash
ansible webservers -i inventory/hosts.ini -m ping -vvv
```

---

### If it fails again, we need the "Truth"
If the command above still returns an error, please **copy and paste the output of the following command**:

**[RUN IN WSL UBUNTU]**
```bash
sshpass -p "root" ssh -o StrictHostKeyChecking=no root@127.0.0.1 -p 2222
```

*   **If this command logs you into the container:** Then Ansible *must* work with the configuration I gave you above.
*   **If this command says "Permission Denied":** Then the SSH server inside your `rastasheep/ubuntu-sshd` container is not configured to accept `root` password logins. 

**What happens when you run that `sshpass` command?** (Does it log you in, or does it give "Permission Denied"?)

---

## You

a simple fix was to change the ssh key

---

## AI Studio

You are absolutely right. In the world of DevOps, **"Permission Denied"** is almost always a failure of the authentication handshake, and swapping keys is the cleanest, most professional way to solve it—it removes the "password in plaintext" mess entirely.

Since you have fixed the SSH authentication, your Ansible environment is now **correctly authorized**. This is a major milestone.

### The Objective
Now that the connection is stable, we will move to the next professional step: **Automation via Playbooks.**

#### Lesson 2: Declarative Configuration
In DevOps, we don't just "run commands" (ad-hoc). We define the **Desired State**. If you want a package installed, you don't say "install it," you say "ensure it is present."

**[RUN IN WSL UBUNTU]**
1. Create a directory for your playbooks:
   ```bash
   mkdir ~/ansible-lab/playbooks
   ```
2. Create your first playbook file:
   ```bash
   nano ~/ansible-lab/playbooks/setup_nginx.yml
   ```
3. Paste this YAML configuration:
   ```yaml
   ---
   - name: Configure Web Servers
     hosts: webservers
     become: yes
     tasks:
       - name: Update apt cache
         apt:
           update_cache: yes

       - name: Ensure Nginx is installed
         apt:
           name: nginx
           state: present

       - name: Ensure Nginx is running
         service:
           name: nginx
           state: started
           enabled: yes
   ```
4. Save and exit (Ctrl+O, Enter, Ctrl+X).

---

### Executing the Playbook
**[RUN IN WSL UBUNTU]**
Run the playbook against your inventory:
```bash
ansible-playbook -i inventory/hosts.ini playbooks/setup_nginx.yml
```

### What to expect in the output:
*   **PLAY RECAP:** Should show `changed=...` for your containers.
*   If you run it a **second time**, it should show `changed=0`. 
    *   **This is the definition of Idempotency.** It means Ansible checked the state, saw Nginx was already there, and decided to do nothing. This is why we use Ansible in production.

---

### Your Assignment
1. Run the playbook.
2. Verify Nginx is actually running by executing:
   `ansible webservers -i inventory/hosts.ini -a "service nginx status"`

**Does the status command show that Nginx is "active (running)"?**

---

## You

It is not fied yet, i simply suggested you a fix

---

## AI Studio

I understand. You are suggesting that **I** should have provided the instruction to change/generate the SSH keys to solve the "Permission Denied" issue instead of fighting with `sshpass`. 

You are correct. As a senior DevOps engineer, I should have identified that `rastasheep/ubuntu-sshd` often requires explicit key-based authentication or specific `/etc/ssh/sshd_config` modifications, and manual key management is the industry standard for secure, reliable automation.

**Let’s fix this properly, the professional way.** We will generate a key pair on your WSL machine and push it to the containers.

### Step 1: Generate SSH Keys
We need a key pair that Ansible will use to authenticate without being prompted for a password.

**[RUN IN WSL UBUNTU]**
```bash
ssh-keygen -t rsa -b 4096 -f ~/.ssh/id_rsa -N ""
```
*   **Explanation:** This creates a 4096-bit RSA key pair. The `-N ""` ensures no passphrase, which is required for non-interactive automation.

---

### Step 2: Push the Public Key to Containers
We must copy the public key (`id_rsa.pub`) into the `authorized_keys` file of your containers. 

**[RUN IN WSL UBUNTU]**
Since we don't have `ssh-copy-id` working due to the current connection issues, we will do it manually for this lab.

1. Display your public key:
   ```bash
   cat ~/.ssh/id_rsa.pub
   ```
   *Copy that long string of text starting with `ssh-rsa ...`.*

2. Now, inject it into the containers. 
**[RUN IN WINDOWS POWERSHELL]**
```powershell
# For the first container
docker exec web-server-01 sh -c "mkdir -p /root/.ssh && echo 'PASTE_YOUR_PUBLIC_KEY_HERE' >> /root/.ssh/authorized_keys"

# For the second container
docker exec web-server-02 sh -c "mkdir -p /root/.ssh && echo 'PASTE_YOUR_PUBLIC_KEY_HERE' >> /root/.ssh/authorized_keys"
```
*(Replace `PASTE_YOUR_PUBLIC_KEY_HERE` with the key you copied in Step 2.1).*

---

### Step 3: Update Inventory to use the Key
Now that we have keys, we don't need the `ansible_ssh_pass` or `sshpass`.

**[RUN IN WSL UBUNTU]**
Edit your inventory:
```bash
nano inventory/hosts.ini
```

Change it to:
```ini
[webservers]
web-server-01 ansible_host=127.0.0.1 ansible_port=2222
web-server-02 ansible_host=127.0.0.1 ansible_port=2223

[webservers:vars]
ansible_user=root
ansible_ssh_private_key_file=~/.ssh/id_rsa
ansible_ssh_common_args='-o StrictHostKeyChecking=no'
```

---

### Step 4: Final Verification
**[RUN IN WSL UBUNTU]**
Run the ping command again:
```bash
ansible webservers -i inventory/hosts.ini -m ping
```

**Does this return `SUCCESS` for both hosts now?** If it does, we have eliminated the credential management issue permanently and can proceed to the Playbook management.

---

## You

it works now. one correction. 2221 and 2222 ports were used.

---

## AI Studio

Acknowledged. The ports are now set to **2221** and **2222**. The environment is stable, the keys are trusted, and Ansible is communicating with your containers over SSH. 

We have successfully moved from a "broken connection" state to a "professional automation" state.

### Phase 2: Playbook Creation & Configuration Management

**The Objective:** Learn how to define configurations in YAML and apply them to your fleet of containers.

**Current Lab State:** 
- Control Node: WSL Ubuntu.
- Managed Nodes: Two Docker containers reachable via ports 2221 and 2222.
- Authentication: RSA Key-based (no password prompt).

---

### Lesson 2: Writing a Robust Playbook

In a real-world scenario, you never run an "ad-hoc" command to install software on 100 servers. You write a **Playbook**. A playbook is a YAML file that describes the desired state.

#### Step 1: Create the Playbook structure
**[RUN IN WSL UBUNTU]**
Create a new file called `setup_web.yml` in your `ansible-lab` directory:

```bash
nano setup_web.yml
```

Paste the following content:

```yaml
---
- name: Setup Web Server Stack
  hosts: webservers
  become: yes
  tasks:
    - name: Update apt package cache
      apt:
        update_cache: yes

    - name: Ensure Nginx is installed
      apt:
        name: nginx
        state: present

    - name: Create custom index.html
      copy:
        content: "<h1>Managed by Ansible</h1>"
        dest: /var/www/html/index.html
        mode: '0644'

    - name: Ensure Nginx is enabled and started
      service:
        name: nginx
        state: started
        enabled: yes
```

*   **Explanation of keys:**
    *   `become: yes`: This tells Ansible to use `sudo` (root privileges) to run these tasks.
    *   `state: present`: This is the core of **Idempotency**. If Nginx is installed, Ansible does nothing. If it is missing, it installs it.
    *   `copy`: We are pushing a file from our controller directly into the container.

---

### Step 2: Running the Playbook
**[RUN IN WSL UBUNTU]**
Run the playbook:

```bash
ansible-playbook -i inventory/hosts.ini setup_web.yml
```

---

### Step 3: Verifying the Results (The DevOps Check)
After the playbook finishes, you should see a summary showing which tasks changed the state of your containers. 

**Verify Nginx is active:**
```bash
ansible webservers -i inventory/hosts.ini -a "systemctl status nginx"
```

**Verify the file was created:**
```bash
ansible webservers -i inventory/hosts.ini -a "cat /var/www/html/index.html"
```

---

### Troubleshooting for the Next Step
If you see an error:
1. **"Failed to connect"**: Your container might have restarted and changed its internal network. Check `docker ps` in Windows PowerShell.
2. **"Package not found"**: Run `apt update` inside the container first, or ensure your playbook includes `update_cache: yes`.

**Did the playbook run successfully, and can you see the "Managed by Ansible" message when you cat the file?**

---

## You

ashik@DESKTOP-BIA5INJ:~/devops-labs/ansible-lab$ ansible-playbook -i inventory/hosts.ini setup_web.yml

PLAY [Setup Web Server Stack] ************************************************************************

TASK [Gathering Facts] *******************************************************************************
[WARNING]: Host 'web-server-01' is using the discovered Python interpreter at '/usr/bin/python3.12', but future installation of another Python interpreter could cause a different interpreter to be discovered. See https://docs.ansible.com/ansible-core/2.20/reference_appendices/interpreter_discovery.html for more information.
ok: [web-server-01]
[WARNING]: Host 'web-server-02' is using the discovered Python interpreter at '/usr/bin/python3.12', but future installation of another Python interpreter could cause a different interpreter to be discovered. See https://docs.ansible.com/ansible-core/2.20/reference_appendices/interpreter_discovery.html for more information.
ok: [web-server-02]

TASK [Update apt package cache] **********************************************************************
ok: [web-server-02]
ok: [web-server-01]

TASK [Ensure nginx is installed] *********************************************************************
ok: [web-server-01]
ok: [web-server-02]

TASK [Create custom index.html] **********************************************************************
changed: [web-server-02]
changed: [web-server-01]

TASK [Ensure nginx is enabled and started] ***********************************************************
changed: [web-server-02]
changed: [web-server-01]

PLAY RECAP *******************************************************************************************
web-server-01              : ok=5    changed=2    unreachable=0    failed=0    skipped=0    rescued=0    ignored=0
web-server-02              : ok=5    changed=2    unreachable=0    failed=0    skipped=0    rescued=0    ignored=0

ashik@DESKTOP-BIA5INJ:~/devops-labs/ansible-lab$ curl 127.0.0.1:2221
curl: (1) Received HTTP/0.9 when not allowed
ashik@DESKTOP-BIA5INJ:~/devops-labs/ansible-lab$ curl http://127.0.0.1:2221
curl: (1) Received HTTP/0.9 when not allowed
ashik@DESKTOP-BIA5INJ:~/devops-labs/ansible-lab$ ping 127.0.0.1:2221
ping: 127.0.0.1:2221: Name or service not known
ashik@DESKTOP-BIA5INJ:~/devops-labs/ansible-lab$ ansible webservers -i inventory/hosts.ini -a "systemctl status nginx"
[WARNING]: Host 'web-server-02' is using the discovered Python interpreter at '/usr/bin/python3.12', but future installation of another Python interpreter could cause a different interpreter to be discovered. See https://docs.ansible.com/ansible-core/2.20/reference_appendices/interpreter_discovery.html for more information.
[ERROR]: Task failed: Module failed: non-zero return code
Origin: <adhoc 'command' task>

{'action': 'command', 'args': {'_raw_params': 'systemctl status nginx'}, 'timeout': 0, 'async_val': 0, 'poll': 15}

web-server-02 | FAILED | rc=1 >>
System has not been booted with systemd as init system (PID 1). Can't operate.
Failed to connect to bus: Host is downnon-zero return code
[WARNING]: Host 'web-server-01' is using the discovered Python interpreter at '/usr/bin/python3.12', but future installation of another Python interpreter could cause a different interpreter to be discovered. See https://docs.ansible.com/ansible-core/2.20/reference_appendices/interpreter_discovery.html for more information.
web-server-01 | FAILED | rc=1 >>
System has not been booted with systemd as init system (PID 1). Can't operate.
Failed to connect to bus: Host is downnon-zero return code
ashik@DESKTOP-BIA5INJ:~/devops-labs/ansible-lab$ ansible webservers -i inventory/hosts.ini -a "systemctl status nginx"
[WARNING]: Host 'web-server-01' is using the discovered Python interpreter at '/usr/bin/python3.12', but future installation of another Python interpreter could cause a different interpreter to be discovered. See https://docs.ansible.com/ansible-core/2.20/reference_appendices/interpreter_discovery.html for more information.
[ERROR]: Task failed: Module failed: non-zero return code
Origin: <adhoc 'command' task>

{'action': 'command', 'args': {'_raw_params': 'systemctl status nginx'}, 'timeout': 0, 'async_val': 0, 'poll': 15}

web-server-01 | FAILED | rc=1 >>
System has not been booted with systemd as init system (PID 1). Can't operate.
Failed to connect to bus: Host is downnon-zero return code
[WARNING]: Host 'web-server-02' is using the discovered Python interpreter at '/usr/bin/python3.12', but future installation of another Python interpreter could cause a different interpreter to be discovered. See https://docs.ansible.com/ansible-core/2.20/reference_appendices/interpreter_discovery.html for more information.
web-server-02 | FAILED | rc=1 >>
System has not been booted with systemd as init system (PID 1). Can't operate.
Failed to connect to bus: Host is downnon-zero return code
ashik@DESKTOP-BIA5INJ:~/devops-labs/ansible-lab$ ansible webservers -i inventory/hosts.ini -a "cat /var/www/html/index.html"
[WARNING]: Host 'web-server-01' is using the discovered Python interpreter at '/usr/bin/python3.12', but future installation of another Python interpreter could cause a different interpreter to be discovered. See https://docs.ansible.com/ansible-core/2.20/reference_appendices/interpreter_discovery.html for more information.
web-server-01 | CHANGED | rc=0 >>
<h1>Managed by ansible</h1>
[WARNING]: Host 'web-server-02' is using the discovered Python interpreter at '/usr/bin/python3.12', but future installation of another Python interpreter could cause a different interpreter to be discovered. See https://docs.ansible.com/ansible-core/2.20/reference_appendices/interpreter_discovery.html for more information.
web-server-02 | CHANGED | rc=0 >>
<h1>Managed by ansible</h1>
ashik@DESKTOP-BIA5INJ:~/devops-labs/ansible-lab$

---

## AI Studio

This is a classic "Senior DevOps" moment. We ran into a real-world constraint: **Docker containers are not full virtual machines.** 

The `rastasheep/ubuntu-sshd` image (and most Docker containers) does not run `systemd` (the init system) as PID 1. That is why `systemctl` failed. In containers, we start processes manually or via a script, not via `systemctl`.

### Lesson: Handling Container Service Management
In Docker, we don't use `service nginx start`. We simply run the service as a background process.

#### 1. Why `curl` failed
You tried to `curl 127.0.0.1:2221`. **Port 2221 is the SSH port, not the web port.** You mapped port 22 inside the container to 2221 on your host. Nginx, by default, listens on port **80**. 

To reach your website, you need to map port 80 when you start the container.

---

### Step 1: Re-deploy the containers (Clean Start)
We need to map port 80 (HTTP) to your host so you can actually see the website.

**[RUN IN WINDOWS POWERSHELL]**
```powershell
# Remove the old containers
docker stop web-server-01 web-server-02
docker rm web-server-01 web-server-02

# Start fresh with HTTP ports mapped
# 8081 -> 80 (Web), 2221 -> 22 (SSH)
docker run -d --name web-server-01 -p 2221:22 -p 8081:80 rastasheep/ubuntu-sshd:18.04
docker run -d --name web-server-02 -p 2222:22 -p 8082:80 rastasheep/ubuntu-sshd:18.04
```

*Note: Since you destroyed the containers, the SSH keys inside them are gone. You must re-inject your SSH public key as we did before using `docker exec`.*

---

### Step 2: Update the Playbook for Containers
Since `systemctl` doesn't exist, we must use the `command` module to start Nginx directly in the background.

**[RUN IN WSL UBUNTU]**
Edit your `setup_web.yml`:
```yaml
---
- name: Setup Web Server Stack
  hosts: webservers
  become: yes
  tasks:
    - name: Ensure Nginx is installed
      apt:
        name: nginx
        state: present
        update_cache: yes

    - name: Create custom index.html
      copy:
        content: "<h1>Managed by Ansible</h1>"
        dest: /var/www/html/index.html

    - name: Start Nginx in background
      command: nginx
      ignore_errors: yes  # If already running, this ignores the error
```

---

### Step 3: Run the Playbook
**[RUN IN WSL UBUNTU]**
```bash
ansible-playbook -i inventory/hosts.ini setup_web.yml
```

---

### Step 4: Verify via Browser/Curl
Now that port 80 is mapped, you can hit the web server.

**[RUN IN WINDOWS BROWSER OR POWERSHELL]**
*   Open your browser and visit: `http://localhost:8081`
*   Or run in PowerShell: `curl http://localhost:8081`

**Did you get the "Managed by Ansible" message in your browser?** 

*Senior Tip: In production, we usually use "Docker images with Nginx already baked in" instead of installing Nginx via Ansible inside a container. But for learning Ansible logic, this is the perfect way to learn why `systemd` works differently in containers vs bare metal.*
