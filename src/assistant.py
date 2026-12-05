"""Ask a question:  python src/assistant.py "Quanti pazienti hanno il diabete?" """
import sys

from router import can_answer
from text_to_sql import answer, connect

if __name__ == "__main__":
    question = sys.argv[1]
    if not can_answer(question):
        print("Non posso rispondere: i dati non contengono questa informazione.")
        sys.exit()
    sql, result, error = answer(connect(), question)
    print(sql)
    if error:
        print("Non posso eseguire questa richiesta:", error)
    else:
        rows, hidden = result
        print(rows)
        if hidden:
            print(f"{hidden} gruppi nascosti (meno di 10 pazienti).")
