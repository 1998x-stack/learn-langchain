"""Bounded retry of model HTTP transport only, not agent/tool execution."""
import time
from contextlib import nullcontext
from mini_langchain.models.transport import ProviderError

class RetryTransport:
    def __init__(self,transport,*,attempts=3,base_delay=.2,max_delay=2,
                 sleep=time.sleep,recorder=None):
        if type(attempts) is not int or not 1<=attempts<=5:
            raise ValueError("attempts must be between 1 and 5")
        if not 0<=base_delay<=max_delay<=30:
            raise ValueError("invalid delay bounds")
        self.transport,self.attempts,self.base_delay=transport,attempts,base_delay
        self.max_delay,self.sleep,self.recorder=max_delay,sleep,recorder

    def __call__(self,url,headers,payload,timeout):
        for index in range(self.attempts):
            try:
                with self.recorder.span("transport_attempt") if self.recorder else nullcontext():
                    return self.transport(url,headers,payload,timeout)
            except ProviderError as exc:
                if exc.status not in (429,502,503,504) or index+1==self.attempts:
                    raise
                self.sleep(min(self.max_delay,self.base_delay*2**index))
