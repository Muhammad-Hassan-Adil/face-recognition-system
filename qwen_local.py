import os 
from openai import OpenAI 


client =OpenAI (
base_url ="http://localhost:11434/v1",
api_key ="ollama"
)

MODEL_NAME ="qwen-35b-custom"

def ask_qwen (prompt :str ,system_prompt :str ="You are a helpful assistant.")->str :
    """
    Sends a prompt to the local Qwen model and returns the response.
    """
    try :
        response =client .chat .completions .create (
        model =MODEL_NAME ,
        messages =[
        {"role":"system","content":system_prompt },
        {"role":"user","content":prompt }
        ],
        temperature =0.7 
        )
        return response .choices [0 ].message .content 
    except Exception as e :
        return f"Error communicating with local Qwen model: {e }"

if __name__ =="__main__":

    print ("Testing connection to local Qwen model...")
    test_response =ask_qwen ("Say 'Hello, I am connected!' if you receive this.")
    print (f"Response: {test_response }")
