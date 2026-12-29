"""Passerelle devant un agent : garde-fous, métriques Prometheus et estimation des coûts."""
import os
import re
import time

import httpx
from fastapi import FastAPI, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

REQUESTS = Counter("agent_requests_total", "Requêtes traitées", ["status"])
LATENCY = Histogram("agent_latency_seconds", "Latence de l'agent")
TOKENS = Counter("agent_tokens_total", "Tokens (estimés en mode démo)", ["direction"])
COST = Counter("agent_cost_euros_total", "Coût estimé en euros")

# Prix indicatifs par million de tokens, à régler selon le modèle utilisé
PRICE_IN = float(os.getenv("PRICE_IN_PER_M", "0.15"))
PRICE_OUT = float(os.getenv("PRICE_OUT_PER_M", "0.60"))

INJECTION = re.compile(
    r"(ignore|oublie)\b.{0,30}\b(instructions|consignes|règles)|system prompt|prompt système", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"\b0[1-9](?:[ .-]?\d{2}){4}\b")


def mask_personal_data(text: str) -> str:
    return PHONE.sub("[TÉLÉPHONE]", EMAIL.sub("[EMAIL]", text))


def model(prompt: str) -> str:
    if not os.getenv("LLM_API_KEY"):  # mode démo déterministe
        topics = {"horaire": "Le support est ouvert de 9 h à 18 h.",
                  "rembours": "Le remboursement est traité sous 14 jours."}
        return next((v for k, v in topics.items() if k in prompt.lower()),
                    f"Demande enregistrée : {prompt}")
    response = httpx.post(
        f"{os.getenv('LLM_BASE_URL', 'https://api.openai.com/v1')}/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
        json={"model": os.getenv("LLM_MODEL", "gpt-4o-mini"),
              "messages": [{"role": "user", "content": prompt}]},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def run(message: str) -> dict:
    start = time.perf_counter()
    if INJECTION.search(message):
        REQUESTS.labels("blocked").inc()
        return {"status": "blocked", "answer": "Demande refusée."}
    prompt = mask_personal_data(message)  # les données personnelles ne partent pas au modèle
    try:
        output = model(prompt)
    except httpx.HTTPError:
        REQUESTS.labels("error").inc()
        return {"status": "error", "answer": "Service momentanément indisponible."}
    tokens_in, tokens_out = len(prompt) // 4 + 1, len(output) // 4 + 1
    TOKENS.labels("in").inc(tokens_in)
    TOKENS.labels("out").inc(tokens_out)
    COST.inc((tokens_in * PRICE_IN + tokens_out * PRICE_OUT) / 1_000_000)
    LATENCY.observe(time.perf_counter() - start)
    REQUESTS.labels("ok").inc()
    return {"status": "ok", "answer": mask_personal_data(output)}


class Message(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


app = FastAPI(title="Observabilité et évaluation d'agents")


@app.post("/chat")
def chat(body: Message) -> dict:
    return run(body.message)


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
