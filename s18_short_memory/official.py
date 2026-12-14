from langchain_core.messages import HumanMessage,AIMessage,trim_messages

if __name__=="__main__":
    messages=[HumanMessage(content="first"),AIMessage(content="reply"),HumanMessage(content="second"),AIMessage(content="reply2")]
    print(trim_messages(messages,max_tokens=2,token_counter=len,strategy="last",start_on="human"))
