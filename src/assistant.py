"""Ask a question:  python src/assistant.py "Quanti pazienti hanno il diabete?" """
import sys

from agent import run

if __name__ == "__main__":
    reply = run(sys.argv[1])
    if "sql" in reply:
        print(reply["sql"])
    print(reply["text"])
    print(f"[{reply['route']}] secondi: {reply['seconds']}")
