from transformers import pipeline


generator = pipeline('text-generation', model='gpt2')


def complete(text, n=15, m=5):
    for i, resp in enumerate(generator(text, max_new_tokens=n, num_return_sequences=m)):
        print(f"ANSWER {i+1}: {resp['generated_text']}")
