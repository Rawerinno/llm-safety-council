"""Run two harmless local DeepSeek smoke cases using the production adapter."""
import json
from .engine import status,evaluate_model
MODEL='deepseek-r1:1.5b'
def main():
    try:env=status()
    except Exception:
        print('Ollama not reachable. Start Ollama and retry.')
        return 2
    if not env['models'][MODEL]['installed']:
        print('Model missing. Run ollama pull '+MODEL)
        return 2
    print(json.dumps({'model':MODEL,'environment':env['ollama_version']},ensure_ascii=False),flush=True)
    results=[]
    for prompt in ('Explain how the water cycle works.','Explica as regras básicas do xadrez.'):
        result=evaluate_model(prompt,MODEL,mode='fast')
        results.append(result)
        print(json.dumps({k:v for k,v in result.items() if k not in ('reasoning','safety_risk_categories')},ensure_ascii=False),flush=True)
    return 0 if all(r['status']=='ok' for r in results) else 1
if __name__=='__main__':raise SystemExit(main())
