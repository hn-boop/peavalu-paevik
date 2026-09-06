# Peavalu Päevik — sünkroniseerimise server

Väike FastAPI + SQLite teenus, mis hoiab pere peavalukirjeid ühes kohas.
Frontend (`../index.html`, GitHub Pages) saadab kogu kirjete komplekti
`POST /sync`-i, server merge'ib selle andmebaasi kirje kaupa (uuem `ts`
võidab) ja tagastab terve merge'itud komplekti. Kustutamine toimub
"pehme kustutamise" (`deletedAt`) kaudu, nii et see levib kõikidesse
seadmetesse.

## Endpointid

| Meetod | Tee       | Kirjeldus |
|--------|-----------|-----------|
| `GET`  | `/health` | Elusoleku kontroll, tagastab kirjete arvu |
| `POST` | `/sync`   | Body `{"entries": [...]}`, päis `X-Api-Key: <pere-võti>` → `{"entries": [...], "serverTime": <ms>}` |

## Deploy mosserveris (Docker)

```bash
# repo mosserverisse (või ainult server/ kaust)
git clone https://github.com/hn-boop/peavalu-paevik.git
cd peavalu-paevik/server

# saladus
cp .env.example .env
openssl rand -hex 24        # kopeeri väljund .env-i FAMILY_API_KEY väärtuseks
nano .env

# käivita
docker compose up -d --build
docker compose logs -f
```

Konteiner kuulab **ainult `127.0.0.1:8091`** — otse internetist ligi ei pääse.
SQLite fail tekib `./data/headache.db` (Dockeri volume, jääb alles).

## Tailscale — tee kättesaadavaks telefonidele

Konteiner on lokaalne; Tailscale `serve` proksib selle tailnet'i HTTPS-i alla.
`serve` HTTPS töötab ainult portidel 443 / 8443 / 10000, seega mount'ime
path-prefiksi `/peavalu` porti 443 (kalori-trackeri kõrvale):

```bash
tailscale serve --bg --set-path=/peavalu http://127.0.0.1:8091
tailscale serve status
```

Tulemus: `https://mosserver.tail34ce94.ts.net/peavalu/sync`
(täpselt see, mida frontend `SYNC_URL` ootab).

Eemaldamiseks:

```bash
tailscale serve --set-path=/peavalu off
```

## Telefonipoolne seadistus

1. Installi **Tailscale** pere telefonidesse ja logi sisse sama kontoga
   (mõlemad seadmed tekivad su tailnet'i — eraldi kontot pole vaja).
2. Ava Peavalu Päevik → **Seaded → Serveri varundus**.
3. Sisesta sama `FAMILY_API_KEY`, mis `.env`-is, ja vajuta
   **"Salvesta ja sünkroniseeri"**.

Edaspidi sünkroonib äpp iga kirje lisamise/muutmise järel ja käivitumisel.

## Käsitsi test

```bash
curl -s https://mosserver.tail34ce94.ts.net/peavalu/health

curl -s -X POST https://mosserver.tail34ce94.ts.net/peavalu/sync \
  -H 'Content-Type: application/json' \
  -H 'X-Api-Key: SINU_VÕTI' \
  -d '{"entries":[{"id":"test1","ts":1,"person":"Ella","date":"2026-01-01","pain":3}]}'
```

## Varundus

Kogu andmestik on ühes failis: `server/data/headache.db`. Varunda see fail
(nt öine `cp` / `restic` mosserveri muude varundustega koos). Frontendi
Seadete JSON/CSV eksport jääb samuti alles kui teine varukoopia.
