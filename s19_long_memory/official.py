from langgraph.store.memory import InMemoryStore

if __name__=="__main__":
    store=InMemoryStore()
    store.put(("user-a","preferences"),"style",{"text":"concise technical explanations"})
    store.put(("user-b","preferences"),"style",{"text":"detailed explanations"})
    print(store.get(("user-a","preferences"),"style").value)
    print([item.key for item in store.search(("user-a",))])
