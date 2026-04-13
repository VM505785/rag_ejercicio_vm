from src.chat import generate_response_streaming

query = "¿Cuánto dinero recibo al pasar por GO?"
response_stream = generate_response_streaming(
    query=query,
    use_hybrid_search=True,
    num_results=5,
    temperature=0.7,
    chat_history=[]
)

for token in response_stream:
    print(token, end="")