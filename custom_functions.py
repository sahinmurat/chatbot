import json
import requests
import os
from openai import OpenAI
from assistant_instructions import assistant_instructions
from dotenv import load_dotenv, dotenv_values

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
AIRTABLE_API_KEY = os.getenv("AIRTABLE_API_KEY")

MODEL = "gpt-4o"
VECTOR_STORE_FILE_PATH = 'vector_store.json'

# Init OpenAI Client
client = OpenAI(api_key=OPENAI_API_KEY)

# Tools passed to the Responses API on every request
def get_tools(vector_store_id):
  return [
    {
        "type": "file_search",  # Knowledge base lookup
        "vector_store_ids": [vector_store_id]
    },
    {
        "type": "function",  # Lead capture
        "name": "create_lead",
        "description": "Capture lead details and save to Airtable.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Name of the lead."
                },
                "phone": {
                    "type": "string",
                    "description": "Phone number of the lead."
                },
                "email": {
                    "type": "string",
                    "description": "Email of the lead."
                },
                "company_name": {
                    "type": "string",
                    "description": "CompanyName of the lead."
                }
            },
            "required": ["name", "email", "company_name"]
        }
    }
]
# Add lead to Airtable
def create_lead(name="", company_name="", phone="", email=""):
  url = "https://api.airtable.com/v0/app0ffVm5IJ7hNtH0/Leads"
  headers = {
      "Authorization" : 'Bearer ' + AIRTABLE_API_KEY,
      "Content-Type": "application/json"
  }
  data = {
      "records": [{
          "fields": {
              "Name": name,
              "Phone": phone,
              "Email": email,
              "CompanyName": company_name,
          }
      }]
  }
  response = requests.post(url, headers=headers, json=data)
  if response.status_code == 200:
    print("Lead created successfully.")
    return response.json()
  else:
    print(f"Failed to create lead: {response.text}")

# Create or load the knowledge base vector store (used by file_search)
def get_vector_store_id(client):
  # If the vector store was already created, reuse it
  if os.path.exists(VECTOR_STORE_FILE_PATH):
    with open(VECTOR_STORE_FILE_PATH, 'r') as file:
      vector_store_data = json.load(file)
      vector_store_id = vector_store_data['vector_store_id']
      print("Loaded existing vector store ID.")
  else:
    # To change the knowledge document, modify the file name below to match your document
    vector_store = client.vector_stores.create(name="Knowledge Base")

    # Upload the file and wait until it is indexed
    with open("knowledge.docx", "rb") as file:
      client.vector_stores.files.upload_and_poll(
          vector_store_id=vector_store.id, file=file)

    # Save the ID so future runs reuse the same vector store
    with open(VECTOR_STORE_FILE_PATH, 'w') as file:
      json.dump({'vector_store_id': vector_store.id}, file)
      print("Created a new vector store and saved the ID.")

    vector_store_id = vector_store.id

  return vector_store_id