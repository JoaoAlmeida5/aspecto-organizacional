# Aspecto Organizacional – gerador com Gemini

## Rodar no computador
```
pip install -r requirements.txt
python app.py
```
Abra http://localhost:5000, preencha objeto e objetivo, anexe os 3 PDFs
(Regulamento Geral, Organograma, Cadeia de Valor), cole a chave do Gemini em
"Configurações avançadas" e clique em Gerar.

## Publicar para outras pessoas (ex.: Render)
1. Suba esta pasta para um repositório no GitHub.
2. Render > New > Web Service > escolha o repositório.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app --timeout 180 --bind 0.0.0.0:$PORT`
5. (Opcional) Defina a variável `GEMINI_API_KEY`: quem usar não precisa digitar
   a chave (o campo some), mas as chamadas gastam a sua cota.
