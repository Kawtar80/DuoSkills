from llm import call_llm

print(call_llm(
    "Tu es un guide bienveillant. Réponds en deux phrases courtes.",
    [{"role": "user", "content": "Salut, j'aide mon père à l'atelier."}],
))