import requests

GW = "https://ca-sandbox-gateway-llm-eastus.proudtree-e258edc9.eastus.azurecontainerapps.io"

KEY = "tu_key"

headers = {

    "X-Gateway-API-Key": KEY,

    "Content-Type": "application/json"

}


# Obtener modelos

resp = requests.get(f"{GW}/v1/models", headers=headers)

models = resp.json()

print("Modelos disponibles:")

print(models["data"])


# Chat (modelo 1)

body = {

    "model": "gpt-4.1-mini",

    "messages": [

        {

            "role": "user",

            "content": "Hola, cual es la capital de Alemania?"

        }

    ]

}


resp = requests.post(f"{GW}/v1/chat/completions", headers=headers, json=body)

chat1 = resp.json()

print("\nRespuesta modelo 1:")

print(chat1["choices"][0]["message"]["content"])


# Chat (modelo 2)

body = {

    "model": "deepseek3-2",

    "messages": [

        {

            "role": "user",

            "content": "Hola, cual es la capital de Rusia?"

        }

    ]

}


resp = requests.post(f"{GW}/v1/chat/completions", headers=headers, json=body)

chat2 = resp.json()

print("\nRespuesta modelo 2:")

print(chat2["choices"][0]["message"]["content"])



# Embeddings

body = {

    "model": "text-embedding-3-large",

    "input": "Texto de prueba",

    "dimensions": 512

}


resp = requests.post(f"{GW}/v1/embeddings", headers=headers, json=body)

emb = resp.json()


print("\nDimensión del embedding:")

print(len(emb["data"][0]["embedding"])) # debe ser 512

