import os
from transformers import pipeline


MODEL = os.environ.get('MODEL', 'gpt2')
if MODEL == 'llama':
    model = 'huggyllama/llama-7b'
else:
    model = MODEL

generator = pipeline('text-generation', model=model)

def complete(text, n=15, m=5):
    for i, resp in enumerate(generator(text, max_new_tokens=n, num_return_sequences=m)):
        print(f"ANSWER {i+1}: {resp['generated_text']}")
