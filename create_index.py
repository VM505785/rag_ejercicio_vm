from src.ingestion import create_index
from src.opensearch import get_opensearch_client

client = get_opensearch_client()
create_index(client)