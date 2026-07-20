from ingest import setup_settings
from retriever import get_query_engine


def main():
    setup_settings()
    query_engine = get_query_engine()
   

    print("RAG系统已就绪，输入 'quit' 退出")
    while True:
        question = input("\n请输入问题: ").strip()
        if question.lower() == "quit":
            break
        if not question:
            continue
        response = query_engine.query(question)
        print(f"\n回答: {response}")


if __name__ == "__main__":
    main()
