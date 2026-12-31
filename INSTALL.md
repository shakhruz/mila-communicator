# Installing Mila Communicator

Every step ends with a check. An agent can do all of it except step 3: the voice key is typed by a person and never shown to an agent.

You need Linux with systemd, Python 3.9 or newer, and an ordinary user, not root.

## 0. A new server

You have just rented one and sit there as root? The minimum for a bare Ubuntu or Debian, and a user that keeps running when nobody is logged in:

```bash
apt install -y git python3-venv systemd dbus-user-session libpam-systemd
adduser --disabled-password --gecos '' comm && loginctl enable-linger comm
su - comm
```

**Check:** `whoami` says `comm`. Everything below is done as this user. Already an ordinary user? Go to step 1.

## 1. Install

```bash
git clone https://github.com/shakhruz/mila-communicator
cd mila-communicator
COMM_DOMAIN=talk.example.com COMM_OWNER=Anna bash install.sh
```

- No domain yet? Leave `COMM_DOMAIN` out: it starts at `http://localhost:8787`, for trying on this computer only.
- The program goes to `~/communicator`. Another folder: `bash install.sh /path/to/folder`.
- The domain came later? Run the same command again with `COMM_DOMAIN=…` in front: it changes that line and nothing else, and names what it changed. A passkey belongs to its address, so make a new sign-in after that.
- All settings are in `~/communicator/.env`, each with an explanation. After a change by hand: `systemctl --user restart communicator`.

**Check:** the last lines say `ok   the service communicator answers`. A line that starts with `FIX` or `STOP` says what to do.

## 2. HTTPS

The program listens on `127.0.0.1` only. Your web server looks outside. With Caddy:

```
talk.example.com {
    reverse_proxy 127.0.0.1:8787
}
```

With nginx, pass WebSocket through and keep the host name:

```
location / {
    proxy_pass http://127.0.0.1:8787;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 120s;
}
```

and in the `http` block:

```
map $http_upgrade $connection_upgrade { default upgrade; '' ''; }
```

**Check:** `https://talk.example.com` shows a page with one button, **Sign in**.

## 3. The voice key

Create a key at [aistudio.google.com](https://aistudio.google.com/apikey) and set a spending limit there. Then:

```bash
cd ~/communicator && ./kom key
```

The key is not shown while you paste it. No key: skip this step, everything works in writing.

**Check:** `./kom check` says the key works and names the model. If your key has other models, it lists them: put one into `COMM_MODEL`.

## 4. Your sign-in

```bash
./kom signin
```

Open the link on your own phone within 15 minutes, in Safari or Chrome, not inside a messenger: passkeys do not work in the window of Telegram or Instagram. Press **Remember me**, the phone knows you by face or fingerprint, then **Sign in**. The link works once; opening it does not use it up. For another device, make another link. `./kom signin --hours 24` gives you longer.

**Check:** you see "Your agents will be here".

## 5. Your first agent

Press **Add agent** and send the text it shows to your agent. The agent names a sign of four characters: approve only if you see the same one.

**Check:** the agent appears in the row with a green dot and answers "Hello".

## An agent on this machine

An agent can do without the network if it runs under the same user. Put its name into `COMM_LOCAL_AGENT` and restart the service. The agent waits for questions with `python3 ~/communicator/wait.py` and answers with `say.py`; every question says how. Check: `./kom test`.

Everything that runs under the same user can read these files. Agents you do not fully trust are better connected with a code.

## Several people on one machine

```bash
bash house.sh new anna anna.example.com COMM_OWNER=Anna
bash house.sh agent anna "Mira"
bash house.sh link anna
```

Each house has its own folder in `~/houses`, port, service, sign-in, key and conversations. `bash house.sh` lists the rest: `check`, `update`, `rollback`, `close`, `list`. Houses share one system user, so whoever runs the machine can read all of them.

## Update, go back, remove

```bash
git pull && bash install.sh      # agents, conversations and the sign-in stay
bash install.sh --rollback       # the previous version
bash install.sh --remove         # stop; the folder stays, erase it yourself
```

From version 1.3: `COMM_FROM_13=yes bash install.sh ~/kommunikator`. The sign-in, the voice key and the settings stay. The video diary, meetings and files from the agent are not in this version; `--rollback` brings 1.3 back.

## Something is wrong

| You see | Do |
|---|---|
| `STOP settings: …` | It names the line of `.env` and what it should look like |
| The page does not open from outside | `./kom check`, then your web server and the domain name |
| "the microphone is blocked" | Allow it for this page in the browser. Without HTTPS a browser gives no microphone, except on localhost |
| The voice breaks at once | The key: `./kom check`. A limit of the key ends the talk too |
| An agent is grey | It has stopped asking for questions. The question waits for a day |
| You lost the phone | `./kom revoke`, then `./kom signin` |

The log: `journalctl --user -u communicator`. It holds no words of your conversations and no keys.
