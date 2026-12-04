import json
import os
from flask import Flask, request, jsonify
import openai
from openai import OpenAI
import custom_functions
from assistant_instructions import assistant_instructions
from waitress import serve

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
AIRTABLE_API_KEY = os.getenv("AIRTABLE_API_KEY")

# Create Flask app
app = Flask(__name__)

# Initialize OpenAI client
client = OpenAI(api_key=OPENAI_API_KEY)

# Create or load the knowledge base vector store
vector_store_id = custom_functions.get_vector_store_id(
    client)  # this function comes from "custom_functions.py"
tools = custom_functions.get_tools(vector_store_id)


# Start conversation (stored server-side by the Conversations API)
@app.route('/start', methods=['GET'])
def start_conversation():
  print("Starting a new conversation...")
  conversation = client.conversations.create()
  print(f"New conversation created with ID: {conversation.id}")
  return jsonify({"thread_id": conversation.id})


# Generate response
@app.route('/chat', methods=['POST'])
def chat():
  data = request.json
  thread_id = data.get('thread_id')
  user_input = data.get('message', '')

  if not thread_id:
    print("Error: Missing thread_id")
    return jsonify({"error": "Missing thread_id"}), 400

  print(f"Received message: {user_input} for thread ID: {thread_id}")

  # Send the user's message; the conversation keeps the chat history
  response = client.responses.create(model=custom_functions.MODEL,
                                     instructions=assistant_instructions,
                                     input=user_input,
                                     conversation=thread_id,
                                     tools=tools)

  # Handle function calls (lead capture) until the model returns a final answer
  while True:
    tool_outputs = []
    for item in response.output:
      if item.type == "function_call" and item.name == "create_lead":
        arguments = json.loads(item.arguments)
        output = custom_functions.create_lead(
            name=arguments.get('name', ''),
            company_name=arguments.get('company_name', ''),
            phone=arguments.get('phone', ''),
            email=arguments.get('email', ''))
        tool_outputs.append({
            "type": "function_call_output",
            "call_id": item.call_id,
            "output": json.dumps(output)
        })

    if not tool_outputs:
      break

    response = client.responses.create(model=custom_functions.MODEL,
                                       instructions=assistant_instructions,
                                       input=tool_outputs,
                                       conversation=thread_id,
                                       tools=tools)

  response_text = response.output_text

  print(f"Assistant response: {response_text}")
  return jsonify({"response": response_text})


if __name__ == '__main__':
    serve(app, host='0.0.0.0', port=8080)