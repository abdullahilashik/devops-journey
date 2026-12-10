Everything we've built lives inside the PM2 daemon. If the server reboots (a kernel update, a power cut, a cloud provider moving your VM), the daemon doesn't start again, and neither do your apps. Your site is down until someone logs in and notices.

This is **Step 7: Surviving Server Reboots with `pm2 startup` and `pm2 save`**.

---

### The Two Pieces

| Command | What it does |
| :--- | :--- |
| `pm2 startup` | Registers PM2 with the operating system's **init system** (the program that starts services at boot, usually **systemd** on Linux), so the PM2 daemon starts on boot. |
| `pm2 save` | Writes the current process list to a **dump file** (`~/.pm2/dump.pm2`). On boot, PM2 reads this file and starts those apps again. This is called **resurrecting** them. |

You need **both**: `startup` brings PM2 back, and `save` tells it what to bring back.

> `pm2 startup` supports Linux and macOS, not Windows. On Windows, use the Ubuntu container below, or a Linux VM.

---

### Step 7.1: A Linux Machine to Practise On

systemd needs a full Linux machine. A VM is the realistic option; with Multipass (a tool that creates Ubuntu VMs with one command):

```bash
multipass launch --name pm2-vm
multipass shell pm2-vm
```

Inside the VM, install Node.js and PM2:

```bash
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt-get install -y nodejs
sudo npm install -g pm2
```

Copy your `pm2-lab` folder into the VM (for example with `multipass transfer`, or recreate the files), run `npm install`, and start the app:

```bash
cd pm2-lab
pm2 start ecosystem.config.js
```

---

### Step 7.2: Register PM2 for Boot

```bash
pm2 startup
```

PM2 detects systemd and **prints a command** that starts with `sudo env PATH=...`. It doesn't run that command itself, because it needs administrator rights. **Copy the printed command and run it.**

This creates a systemd service named `pm2-<your-username>`. Check it:

```bash
systemctl status pm2-$USER
```

---

### Step 7.3: Save the Process List

```bash
pm2 save
```

---

### Step 7.4: Prove It

```bash
sudo reboot
```

Wait a moment, reconnect (`multipass shell pm2-vm`), and run:

```bash
pm2 list
```

Your `web` app is back, with no manual step.

---

### Step 7.5: The Rule to Remember

`pm2 save` is a **snapshot**. If you later add, remove or rename apps, the dump file is out of date until you run `pm2 save` again. Make it a habit: **change the process list, then `pm2 save`.**

To undo the boot registration: `pm2 unstartup`.

---

### Your Turn
1. Set up the VM, start the app, and run `pm2 startup` (including the printed `sudo` command) and `pm2 save`.
2. Reboot and confirm the app comes back by itself.
3. Delete the VM when you're done (`multipass delete pm2-vm`, then `multipass purge`). Then we move to **Step 8: Running PM2 Inside Docker**.
