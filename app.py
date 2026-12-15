"""Servidor do gerador de "Aspecto Organizacional" (Gemini).

Recebe 3 PDFs (Regulamento Geral, Organograma, Cadeia de Valor), monta o prompt,
chama o Gemini e devolve o JSON. A chave da API vem do formulário (cada pessoa
usa a sua) ou, se vazia, da variável de ambiente GEMINI_API_KEY.
"""
import io
import json
import os
import re

from flask import Flask, jsonify, request, send_from_directory
from google import genai
from google.genai import types
from pypdf import PdfReader

app = Flask(__name__, static_folder="static", static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024

FONTES = [  # (campo do formulário, nome exibido)
    ("regulamento", "Regulamento Geral"),
    ("organograma", "Organograma"),
    ("cadeia", "Cadeia de Valor"),
]


def erro(msg, status=400, **extra):
    return jsonify({"erro": msg, **extra}), status


def extrair_texto_pdf(conteudo: bytes):
    leitor = PdfReader(io.BytesIO(conteudo))
    if leitor.is_encrypted:
        leitor.decrypt("")
    partes = [p.extract_text() for p in leitor.pages]
    return "\n".join(t for t in partes if t), len(leitor.pages)


def numero(valor, padrao, tipo=float):
    try:
        return tipo(valor)
    except (TypeError, ValueError):
        return padrao


def limpar_json(texto: str) -> str:
    return re.sub(r"^```(?:json)?\s*|\s*```$", "", texto.strip()).strip()


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/config")
def config():
    return jsonify({"chave_no_servidor": bool(os.getenv("GEMINI_API_KEY"))})


@app.post("/api/gerar")
def gerar():
    f = request.form
    api_key = (f.get("api_key") or "").strip() or os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        return erro("Informe a chave da API do Gemini em 'Configurações avançadas'.")

    textos, resumo = {}, []
    for campo, nome in FONTES:
        arq = request.files.get(campo)
        if not arq or not arq.filename:
            return erro(f"Anexe o PDF de: {nome}.")
        try:
            texto, paginas = extrair_texto_pdf(arq.read())
        except Exception as e:
            return erro(f"Não foi possível ler o PDF de {nome}: {e}")
        if not texto.strip():
            return erro(f"O PDF de {nome} não tem texto extraível (parece escaneado).")
        textos[campo] = texto
        resumo.append({"fonte": nome, "nome": arq.filename, "paginas": paginas})

    contexto = (f.get("contexto") or "").strip() or "(não informado)"
    prompt = (
        (f.get("prompt_usuario") or "")
        .replace("{texto_regulamento}", textos["regulamento"])
        .replace("{texto_organograma}", textos["organograma"])
        .replace("{texto_cadeia_valor}", textos["cadeia"])
        .replace("{objeto}", f.get("objeto", ""))
        .replace("{objetivo}", f.get("objetivo", ""))
        .replace("{contexto}", contexto)
        .replace("{proad}", f.get("proad", ""))
    )
    if not prompt.strip():
        return erro("O prompt do usuário está vazio.")

    modelo = (f.get("modelo") or "gemini-2.5-flash").strip()
    cfg = types.GenerateContentConfig(
        system_instruction=f.get("prompt_sistema") or None,
        response_mime_type="application/json",
        temperature=numero(f.get("temperature"), 0.0),
        top_p=numero(f.get("top_p"), 0.8),
        top_k=numero(f.get("top_k"), 20, int),
        max_output_tokens=numero(f.get("max_output_tokens"), 16384, int),
    )
    try:
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model=modelo, contents=prompt, config=cfg
        )
    except Exception as e:
        return erro(f"Falha na chamada ao Gemini: {e}", 502)

    bruto = resp.text
    if not isinstance(bruto, str) or not bruto.strip():
        return erro("O modelo retornou resposta vazia.", 502)
    try:
        dados = json.loads(limpar_json(bruto))
    except json.JSONDecodeError as e:
        return erro(
            f"A resposta não é um JSON válido ({e}). Pode ter sido cortada: "
            "aumente max_output_tokens em 'Configurações avançadas'.",
            422, bruto=bruto,
        )
    return jsonify({"dados": dados, "arquivos": resumo, "modelo": modelo})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
