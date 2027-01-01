# Mila Communicator

**One page where you talk to all your AI agents. By voice, in your language.**

Your agent already knows how to work. It lives in a terminal, in a chat, on a server. Mila Communicator gives it a face, a voice and a place on your phone.

- **Talk.** Press the microphone and speak. Interrupt whenever you like.
- **Switch.** Your agents sit in one row. Tap another and go on with her.
- **A guided start.** The first panel is a five-minute tour: your agent shows a step, you try it, and the check mark appears when it worked.
- **One menu.** Each agent brings her own panels: your day, your orders, your numbers. You choose what stays.
- **Connect any agent.** It needs HTTPS and one page of instructions, no more.
- **Keep it yours.** Run it on your own machine with your own voice key.

> **Runs on:** Linux, Python 3.9+. Mac is next.
> **Before you start:** nothing to try it on your own computer. For your phone, a domain with HTTPS. For the voice, a Gemini API key.
> **Cost:** the program is free. You pay Google for the voice on your own key, so set a spending limit there first.

English · Русский · Özbekça · Español · Deutsch · 中文

## Yours, like an open wallet
Think of an open-source wallet: you can read the code, run it yourself, and nobody holds the keys for you. Mila Communicator works the same way. Keep it on your laptop or your own server, change what you like, and send the best changes back as a pull request.

## Give this page to your agent
Press **Add agent** in the Communicator, then tell your agent:

> Connect to my Communicator. Address: `https://…`, code: `……`.
> The instructions are here: `skills/connect-agent/SKILL.md`

The agent introduces itself, you approve it on the screen, and you are talking. You can disconnect it at any time, and it stops at once.

It works with agents that can make web requests: Claude Code, Codex, bots of your own.

## Run your own
You need Linux with systemd, Python 3.9 or newer, an ordinary user (not root), and for your phone a domain with HTTPS. On an empty server start with the first step of `INSTALL.md`.

```bash
git clone https://github.com/shakhruz/mila-communicator
cd mila-communicator
bash install.sh
```

It asks no questions and starts at `http://localhost:8787`. With your own domain, put it in front, the first time or later:

```bash
COMM_DOMAIN=talk.example.com COMM_OWNER=Anna bash install.sh
```

Then, in the folder it names, `~/communicator`:

1. Add your Gemini key: `./kom key`. It is typed blind and stays in a closed file. Without a key everything works in writing.
2. Create your sign-in: `./kom signin`. Then you enter with Face ID or a fingerprint.
3. Look if everything is alive: `./kom check`. It prints `ok` or what to fix.

`INSTALL.md` has every step with a check after it. Your agent can do the installation for you.

**An update:** `git pull && bash install.sh`. If the new version does not start, the previous one comes back by itself. To go back later: `bash install.sh --rollback`.

**Several people on one machine:** `house.sh` gives each of them a separate house, with their own address, sign-in, key and conversations.

## How it works
```
you ⇄ Communicator ⇄ your agent
        │
        └── voice: Gemini Live, on your key
```
The voice model listens and speaks. Your agent thinks. A question reaches the agent as text, and the answer comes back as speech and cards.

## What leaves your machine
- Your voice goes to Google while the microphone is on. That is how speech works here.
- Questions go to the agent you are talking to and to no other.
- A picture you send goes to that agent, not to the voice model. The place where it was taken is removed first.
- Conversations are stored on your machine.
- Once a day the program looks at one file on GitHub to see if there is a newer version. Nothing is sent. Turn it off with `COMM_UPDATE_CHECK=no`.
- One agent cannot read another agent's conversation.

Google's rules for the Gemini API apply to your key: users must be 18 or older, and in the EEA, the UK and Switzerland you need the paid tier. On the free tier people at Google may read what is sent.

## What it does not do yet
Agents send cards with words, buttons and links, but no files yet. It does not control your computer. It does not make phone calls. It does not decide for you. Agents are asked to wait for your "yes" before money, messages to people and deleting, but the Communicator cannot force them: connect agents you trust.

## Make it better
Change it, translate it, build your own version. Open an issue before a large change. Found a security problem? Write to hello@milagpt.io, not in a public issue.

## License
Apache 2.0. The picture of Mila and the name are not part of it, see `NOTICE`. Made in Tashkent on the MILA GPT platform.
