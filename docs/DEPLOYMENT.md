# Deploying to a small cloud VM

> Status: these steps have not been run on a real VM yet. Update this line once you have tried them.

The app has **no login**. Anyone who can open it can read the documents and start an ingestion. So the containers only
listen on the VM itself, and Caddy sits in front of them with HTTPS and a password.

```
Browser --HTTPS + password--> Caddy (443) --> frontend (127.0.0.1:8080) --> API --> Qdrant, Ollama or OpenAI
```

## 1. Choose the size

| Model runs | VM | Notes |
|---|---|---|
| In the cloud (OpenAI) | 2 vCPU, 4 GB RAM | Fast answers. Questions and passages leave your server. |
| On the VM (Ollama, 3B model) | at least 4 vCPU, 8 GB RAM | Private, but expect slow answers without a GPU: on the development laptop the first word took 39 to 54 seconds. |

These sizes are estimates. Use Ubuntu 24.04, 30 GB of disk, and an EU region if data location matters.

## 2. Prepare the VM

1. Log in with an SSH key, not a password.
2. In the provider's firewall, allow only ports 22, 80 and 443.
3. Point a domain name at the VM's IP address (needed for HTTPS).
4. Install Docker with the [official instructions](https://docs.docker.com/engine/install/ubuntu/) and Caddy with
   [its instructions](https://caddyserver.com/docs/install).

## 3. Get the code and settings

```bash
git clone <your repository URL> factory-rag-assistant
cd factory-rag-assistant
cp .env.example .env
chmod 600 .env          # it may contain an API key
nano .env
python3 scripts/download_docs.py
```

**With OpenAI:** set `LLM_PROVIDER=openai`, `OPENAI_API_KEY`, `CHAT_MODEL` and `EMBED_MODEL`. Set a spending limit in your
OpenAI account. Skip step 4.

## 4. With Ollama only

Install Ollama and pull the models:

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```

By default Ollama only answers on `127.0.0.1`, which containers on Linux cannot reach. Let it listen on Docker's internal
network. Check the address first with `ip -4 addr show docker0` (usually `172.17.0.1`), then run
`sudo systemctl edit ollama` and add:

```ini
[Unit]
After=docker.service
Requires=docker.service

[Service]
Environment="OLLAMA_HOST=172.17.0.1"
```

```bash
sudo systemctl restart ollama
```

Do not use `0.0.0.0`: Ollama has no login either. If `ufw` is active, allow the containers to reach it:
`sudo ufw allow from 172.16.0.0/12 to 172.17.0.1 port 11434 proto tcp`.
On the VM itself, `ollama` commands now need `OLLAMA_HOST=172.17.0.1` in front.

## 5. Start the app and build the index

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
curl http://127.0.0.1:8000/health
curl -X POST http://127.0.0.1:8000/ingest      # about 20 minutes on a laptop CPU for the 19 example PDFs
```

## 6. HTTPS and password with Caddy

Create a password hash with `caddy hash-password`, then replace `/etc/caddy/Caddyfile`:

```
rag.example.com {
    basic_auth {
        demo <paste the hash here>
    }
    reverse_proxy 127.0.0.1:8080
}
```

```bash
sudo systemctl reload caddy
```

Caddy gets the HTTPS certificate by itself and passes streamed answers on at once.

## 7. Check it

- `https://rag.example.com` asks for the password, and an answer appears piece by piece.
- From **another computer**, `http://<VM address>:8080`, `:8000`, `:6333` and `:11434` must all fail.

## Running it

| Task | Command |
|---|---|
| Logs | `docker compose logs -f api` |
| Update | `git pull`, then the command from step 5 |
| Stop | `docker compose down` (keeps the index) |
| Remove the index too | `docker compose down -v` |

There is no backup, because the index can be rebuilt from the PDFs. Delete the VM when you no longer need the demo.

## Before real company use

Not included: user accounts and access rights per document, rate limits, monitoring, a job queue for ingestion, and a
review of what may be sent to a cloud model.
