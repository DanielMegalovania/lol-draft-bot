# LoL Draft Bot V4.1

V4.1 adiciona:
- Docker Compose
- logs de requisição
- retries automáticos para chamadas HTTP
- normalização de nomes de campeões e times
- pesos separados para SoloQ e competitivo

## Stack
- FastAPI
- PostgreSQL
- Redis
- Riot API
- Leaguepedia
- DeepLOL best-effort

## Subir com Docker
```bash
cp .env.example .env
# preencha RIOT_API_KEY
docker compose up --build
```

Abra:
```bash
http://127.0.0.1:8000/docs
```

## Principais endpoints
- `GET /health`
- `GET /meta/normalize`
- `POST /analyze/manual`
- `POST /analyze/auto-v4`
- `POST /riot/ingest-player`
- `GET /riot/player-champion-winrate`
- `GET /leaguepedia/team-recent-stats`

## Modos de análise
### Manual
No endpoint manual, envie:
```json
{
  "blue_team_name": "T1",
  "red_team_name": "Gen G",
  "blue_champions": ["renekton", "vi", "ahri", "xayah", "rakan"],
  "red_champions": ["ornn", "maokai", "taliyah", "jinx", "tahmkench"],
  "analysis_mode": "competitive"
}
```

### Automático
No endpoint automático, use:
- `analysis_mode="auto"` para inferir
- `analysis_mode="soloq"` para priorizar conforto e pickoffs
- `analysis_mode="competitive"` para priorizar teamfight, frontline e forma recente de time

## Observações
- A integração com DeepLOL continua opcional e best-effort.
- A normalização tenta corrigir variações comuns de nomes, mas você ainda pode expandir aliases.
- Os retries cobrem timeout, erro de rede e respostas HTTP transitórias como 429 e 5xx.


## Novo endpoint V4.2

### POST /analyze/competitive-link-v42
Recebe um link de partida/série competitiva do Leaguepedia/LoL Fandom, tenta resolver os picks e os times automaticamente, busca estatísticas recentes dos dois times e devolve a análise pronta em modo `competitive`.

Exemplo de payload:

```json
{
  "url": "https://lol.fandom.com/wiki/LCK/2026_Season/Round_1/Match_1",
  "recent_games": 8,
  "game_number": 1
}
```

Observações:
- se o link apontar para uma série, o campo `game_number` tenta escolher um jogo específico
- se o link já resolver para uma página de jogo, o bot usa essa página diretamente
- nesta V4.2, a resolução automática por link está focada em links do Leaguepedia/LoL Fandom
