from mini_langchain.observability import TraceRecorder,RetryTransport
from mini_langchain.models.transport import ProviderError

def experiment():
    recorder=TraceRecorder()
    calls=[]
    def transport(url,headers,payload,timeout):
        calls.append(1)
        if len(calls)<3:
            raise ProviderError("fixture transient",503)
        return {"ok":True}
    delays=[]
    retry=RetryTransport(transport,sleep=delays.append,recorder=recorder)
    with recorder.span("model"):
        result=retry("fixture",{}, {},1)
    return {"result":result,"attempts":len(calls),"requested_delays":delays,"trace":recorder.summary()}

if __name__=="__main__":
    import json
    print(json.dumps(experiment()))
