# Observabilité et évaluation d'agents

Une passerelle mesure, protège et évalue les réponses d'un agent.

## Fonctionnalités

- Métriques Prometheus : requêtes, latence, tokens, coût estimé
- Tableau de bord Grafana fourni
- Garde-fous : injection de prompt et masquage des emails et téléphones
- Évaluation de non-régression exécutée dans la CI

## Lancer le projet

```bash
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt
pytest -q
docker compose up --build   # API :8000, Prometheus :9090, Grafana :3000 (admin/admin, en local uniquement)
python evaluate.py
```

## Limites

Tokens estimés (1 pour 4 caractères) ; les garde-fous par expressions régulières sont contournables.
