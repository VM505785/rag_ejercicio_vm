from src.embeddings import get_embedding_model
from src.opensearch import hybrid_search

model = get_embedding_model()

query = "¿Cuánto dinero recibo al pasar por GO?"

embedding = model.encode(query).tolist()

results = hybrid_search(query, embedding, top_k=3)

for i, r in enumerate(results):
    print(f"\n--- RESULT {i} ---")
    print(r["_source"]["text"])